# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
import os

from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status as http_status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from plane.app.permissions import ProjectEntityPermission, issue_hidden_from_guest
from plane.authentication.session import BaseSessionAuthentication
from plane.db.models import Issue
from plane.license.utils.instance_value import get_configuration_value
from plane.prismatica_integrations.handlers import alerts, github, gitlab, sentry, teams
from plane.prismatica_integrations.parser import (
    verify_bearer_token,
    verify_github_signature,
    verify_gitlab_token,
    verify_sentry_signature,
    verify_teams_hmac,
)
from plane.prismatica_integrations.storage import serialize_dev_links


def _cfg(*keys: tuple[str, str]) -> dict[str, str]:
    pairs = [{"key": k, "default": os.environ.get(k, d)} for k, d in keys]
    values = get_configuration_value(pairs)
    return {k: (v or "") for (k, _), v in zip(keys, values)}


def _parse_json_body(request):
    try:
        return json.loads((request.body or b"{}").decode("utf-8")), None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, JsonResponse({"error": "invalid JSON payload"}, status=400)


@method_decorator(csrf_exempt, name="dispatch")
class GitLabWebhookEndpoint(View):
    def post(self, request):
        cfg = _cfg(
            ("IS_GITLAB_SYNC_ENABLED", "0"),
            ("GITLAB_WEBHOOK_SECRET", ""),
            ("GITLAB_AUTO_COMPLETE_ON_MERGE", "1"),
        )
        if cfg["IS_GITLAB_SYNC_ENABLED"] != "1":
            return JsonResponse({"error": "gitlab sync disabled"}, status=404)
        if not verify_gitlab_token(request.META.get("HTTP_X_GITLAB_TOKEN"), cfg["GITLAB_WEBHOOK_SECRET"]):
            return JsonResponse({"error": "invalid webhook token"}, status=403)

        payload, err = _parse_json_body(request)
        if err:
            return err

        event = (request.META.get("HTTP_X_GITLAB_EVENT") or payload.get("object_kind") or "").strip()
        auto_complete = cfg["GITLAB_AUTO_COMPLETE_ON_MERGE"] == "1"
        default_project = request.GET.get("project")

        if event in {"Merge Request Hook", "merge_request"}:
            updated = gitlab.handle_merge_request(payload, auto_complete=auto_complete)
        elif event in {"Push Hook", "push"}:
            updated = gitlab.handle_push(payload)
        elif event in {"Pipeline Hook", "pipeline"}:
            updated = gitlab.handle_pipeline(payload)
        elif event in {"Issue Hook", "issue"}:
            updated = gitlab.handle_issue(payload, default_project=default_project)
        else:
            return JsonResponse({"status": "ignored", "event": event, "updated_issues": []})

        return JsonResponse({"status": "ok", "event": event, "updated_issues": updated})


@method_decorator(csrf_exempt, name="dispatch")
class GitHubWebhookEndpoint(View):
    def post(self, request):
        cfg = _cfg(
            ("IS_GITHUB_SYNC_ENABLED", "0"),
            ("GITHUB_WEBHOOK_SECRET", ""),
            ("GITHUB_AUTO_COMPLETE_ON_MERGE", "1"),
        )
        if cfg["IS_GITHUB_SYNC_ENABLED"] != "1":
            return JsonResponse({"error": "github sync disabled"}, status=404)
        if not verify_github_signature(
            request.body or b"",
            request.META.get("HTTP_X_HUB_SIGNATURE_256"),
            cfg["GITHUB_WEBHOOK_SECRET"],
        ):
            return JsonResponse({"error": "invalid signature"}, status=403)

        payload, err = _parse_json_body(request)
        if err:
            return err

        event = (request.META.get("HTTP_X_GITHUB_EVENT") or "").strip()
        auto_complete = cfg["GITHUB_AUTO_COMPLETE_ON_MERGE"] == "1"
        default_project = request.GET.get("project")

        if event == "pull_request":
            updated = github.handle_pull_request(payload, auto_complete=auto_complete)
        elif event == "push":
            updated = github.handle_push(payload)
        elif event == "check_run":
            updated = github.handle_check_run(payload)
        elif event == "issues":
            updated = github.handle_issues(payload, default_project=default_project)
        elif event == "ping":
            return JsonResponse({"status": "ok", "event": "ping", "updated_issues": []})
        else:
            return JsonResponse({"status": "ignored", "event": event, "updated_issues": []})

        return JsonResponse({"status": "ok", "event": event, "updated_issues": updated})


@method_decorator(csrf_exempt, name="dispatch")
class SentryWebhookEndpoint(View):
    def post(self, request):
        cfg = _cfg(
            ("IS_SENTRY_SYNC_ENABLED", "0"),
            ("SENTRY_WEBHOOK_SECRET", ""),
            ("SENTRY_DEFAULT_PROJECT", ""),
        )
        if cfg["IS_SENTRY_SYNC_ENABLED"] != "1":
            return JsonResponse({"error": "sentry sync disabled"}, status=404)
        if not verify_sentry_signature(
            request.body or b"",
            request.META.get("HTTP_SENTRY_HOOK_SIGNATURE"),
            cfg["SENTRY_WEBHOOK_SECRET"],
        ):
            return JsonResponse({"error": "invalid sentry signature"}, status=403)

        payload, err = _parse_json_body(request)
        if err:
            return err

        resource = (request.META.get("HTTP_SENTRY_HOOK_RESOURCE") or "issue").strip()
        default_project = request.GET.get("project") or cfg["SENTRY_DEFAULT_PROJECT"] or None
        updated = sentry.handle_sentry_event(payload, resource=resource, default_project=default_project)
        return JsonResponse({"status": "ok", "resource": resource, "updated_issues": updated})


@method_decorator(csrf_exempt, name="dispatch")
class AlertmanagerWebhookEndpoint(View):
    def post(self, request):
        cfg = _cfg(
            ("IS_ALERTS_SYNC_ENABLED", "0"),
            ("ALERTS_WEBHOOK_TOKEN", ""),
            ("ALERTS_DEFAULT_PROJECT", ""),
        )
        if cfg["IS_ALERTS_SYNC_ENABLED"] != "1":
            return JsonResponse({"error": "alertmanager sync disabled"}, status=404)
        if not verify_bearer_token(request.META.get("HTTP_AUTHORIZATION"), cfg["ALERTS_WEBHOOK_TOKEN"]):
            return JsonResponse({"error": "invalid bearer token"}, status=403)

        payload, err = _parse_json_body(request)
        if err:
            return err

        default_project = request.GET.get("project") or cfg["ALERTS_DEFAULT_PROJECT"] or None
        updated = alerts.handle_alertmanager(payload, default_project=default_project)
        return JsonResponse({"status": "ok", "updated_issues": updated})


@method_decorator(csrf_exempt, name="dispatch")
class TeamsWebhookEndpoint(View):
    def post(self, request):
        cfg = _cfg(
            ("IS_TEAMS_SYNC_ENABLED", "0"),
            ("TEAMS_OUTGOING_WEBHOOK_SECRET", ""),
            ("TEAMS_DEFAULT_PROJECT", ""),
        )
        if cfg["IS_TEAMS_SYNC_ENABLED"] != "1":
            return JsonResponse({"error": "teams sync disabled"}, status=404)
        if not verify_teams_hmac(
            request.body or b"",
            request.META.get("HTTP_AUTHORIZATION"),
            cfg["TEAMS_OUTGOING_WEBHOOK_SECRET"],
        ):
            return JsonResponse({"error": "invalid teams signature"}, status=403)

        payload, err = _parse_json_body(request)
        if err:
            return err

        default_project = request.GET.get("project") or cfg["TEAMS_DEFAULT_PROJECT"] or None
        card = teams.handle_teams_command(payload, default_project=default_project)
        return JsonResponse(card)


class IntegrationsStatusEndpoint(View):
    def get(self, request):
        cfg = _cfg(
            ("IS_GITLAB_SYNC_ENABLED", "0"),
            ("GITLAB_SYNC_URL", ""),
            ("GITLAB_AUTO_COMPLETE_ON_MERGE", "1"),
            ("IS_GITHUB_SYNC_ENABLED", "0"),
            ("IS_SENTRY_SYNC_ENABLED", "0"),
            ("IS_ALERTS_SYNC_ENABLED", "0"),
            ("IS_TEAMS_SYNC_ENABLED", "0"),
        )
        return JsonResponse(
            {
                "gitlab": {
                    "enabled": cfg["IS_GITLAB_SYNC_ENABLED"] == "1",
                    "url": cfg["GITLAB_SYNC_URL"],
                    "auto_complete_on_merge": cfg["GITLAB_AUTO_COMPLETE_ON_MERGE"] == "1",
                },
                "github": {"enabled": cfg["IS_GITHUB_SYNC_ENABLED"] == "1"},
                "sentry": {"enabled": cfg["IS_SENTRY_SYNC_ENABLED"] == "1"},
                "alertmanager": {"enabled": cfg["IS_ALERTS_SYNC_ENABLED"] == "1"},
                "teams": {"enabled": cfg["IS_TEAMS_SYNC_ENABLED"] == "1"},
                "figma": {"enabled": True},
            }
        )


class IssueDevLinksEndpoint(APIView):
    authentication_classes = [BaseSessionAuthentication]
    permission_classes = [ProjectEntityPermission]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if issue_hidden_from_guest(request, kwargs["slug"], kwargs["project_id"], kwargs["issue_id"]):
            raise PermissionDenied("You are not allowed to view this issue")

    def get(self, request, slug, project_id, issue_id):
        issue = (
            Issue.objects.select_related("project", "workspace", "state")
            .filter(id=issue_id, project_id=project_id, workspace__slug=slug)
            .first()
        )
        if issue is None:
            return Response({"error": "issue not found"}, status=http_status.HTTP_404_NOT_FOUND)
        return Response(serialize_dev_links(issue), status=http_status.HTTP_200_OK)
