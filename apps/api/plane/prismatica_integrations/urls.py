# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.urls import path

from plane.prismatica_integrations.views import (
    AlertmanagerWebhookEndpoint,
    GitHubWebhookEndpoint,
    GitLabWebhookEndpoint,
    IntegrationsStatusEndpoint,
    IssueDevLinksEndpoint,
    SentryWebhookEndpoint,
    TeamsWebhookEndpoint,
)

urlpatterns = [
    path("status/", IntegrationsStatusEndpoint.as_view(), name="prismatica-integrations-status"),
    path("gitlab/webhook/", GitLabWebhookEndpoint.as_view(), name="prismatica-gitlab-webhook"),
    path("github/webhook/", GitHubWebhookEndpoint.as_view(), name="prismatica-github-webhook"),
    path("sentry/webhook/", SentryWebhookEndpoint.as_view(), name="prismatica-sentry-webhook"),
    path("alerts/webhook/", AlertmanagerWebhookEndpoint.as_view(), name="prismatica-alerts-webhook"),
    path("teams/webhook/", TeamsWebhookEndpoint.as_view(), name="prismatica-teams-webhook"),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/dev-links/",
        IssueDevLinksEndpoint.as_view(),
        name="prismatica-issue-dev-links",
    ),
]
