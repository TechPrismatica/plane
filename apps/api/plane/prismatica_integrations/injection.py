# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Idempotent startup wiring into Plane core registries and signals."""

import os

from django.db.models.signals import post_save

from plane.license.utils.instance_value import get_configuration_value

_placed_config_keys = set()
_placed_url_prefixes = set()


def inject_config_variables():
    from plane.prismatica_integrations.config import INTEGRATION_CONFIG_VARIABLES
    from plane.utils.instance_config_variables import instance_config_variables

    existing = {var["key"] for var in instance_config_variables}
    for variable in INTEGRATION_CONFIG_VARIABLES:
        key = variable["key"]
        if key in _placed_config_keys:
            continue
        if key not in existing:
            instance_config_variables.append(variable)
            existing.add(key)
        _placed_config_keys.add(key)


def inject_urls():
    from django.urls import include, path
    from plane.app import urls as app_urls

    prefix = "integrations/"
    if prefix in _placed_url_prefixes:
        return
    if any(getattr(p, "pattern", None) and str(p.pattern) == prefix for p in app_urls.urlpatterns):
        _placed_url_prefixes.add(prefix)
        return
    app_urls.urlpatterns.append(path(prefix, include("plane.prismatica_integrations.urls")))
    _placed_url_prefixes.add(prefix)


def _on_issue_saved(sender, instance, created, **kwargs):
    if not created and not (instance.completed_at and instance.state and instance.state.group == "completed"):
        return
    try:
        (teams_enabled, webhook_url) = get_configuration_value(
            [
                {"key": "IS_TEAMS_SYNC_ENABLED", "default": os.environ.get("IS_TEAMS_SYNC_ENABLED", "0")},
                {"key": "TEAMS_INCOMING_WEBHOOK_URL", "default": os.environ.get("TEAMS_INCOMING_WEBHOOK_URL", "")},
            ]
        )
        if teams_enabled != "1" or not (webhook_url or "").strip():
            return
        # Avoid spamming channel on ordinary edits; notify on new external incidents/urgent items or completion
        if not created and getattr(instance, "external_source", None) not in {"sentry", "alertmanager"}:
            return
        if created and instance.priority not in {"urgent", "high"} and not getattr(instance, "external_source", None):
            return

        from plane.prismatica_integrations.handlers.teams import send_teams_notification

        key = f"{instance.project.identifier}-{instance.sequence_id}"
        status_label = "Completed" if not created else "Created"
        send_teams_notification(
            webhook_url=webhook_url.strip(),
            title=f"[{key}] {instance.name}",
            subtitle=f"Work item {status_label.lower()} ({instance.project.name})",
            facts=[
                ("Status", instance.state.name if instance.state else status_label),
                ("Priority", str(instance.priority or "medium").title()),
                ("Source", instance.external_source or "plane"),
            ],
            url=None,
        )
    except Exception:
        # Never block or fail core Plane Issue writes because of an external webhook hiccup
        return


def inject_signals():
    from plane.db.models import Issue

    post_save.connect(
        _on_issue_saved,
        sender=Issue,
        dispatch_uid="prismatica_integrations_teams_issue_notify",
    )


def inject_all():
    inject_config_variables()
    inject_urls()
    inject_signals()
