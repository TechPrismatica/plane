# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
import pytest
from unittest.mock import patch


@pytest.mark.unit
def test_inject_all_is_idempotent():
    from plane.prismatica_integrations.injection import inject_all
    from plane.app import urls as app_urls
    from plane.utils.instance_config_variables import instance_config_variables

    inject_all()
    count_urls = sum(
        1 for p in app_urls.urlpatterns if getattr(p, "pattern", None) and str(p.pattern) == "integrations/"
    )
    count_keys = sum(1 for v in instance_config_variables if v["key"] == "IS_GITLAB_SYNC_ENABLED")
    inject_all()
    assert sum(1 for p in app_urls.urlpatterns if getattr(p, "pattern", None) and str(p.pattern) == "integrations/") == count_urls == 1
    assert sum(1 for v in instance_config_variables if v["key"] == "IS_GITLAB_SYNC_ENABLED") == count_keys == 1


@pytest.mark.unit
def test_gitlab_webhook_rejects_bad_token(rf):
    from plane.prismatica_integrations.views import GitLabWebhookEndpoint

    req = rf.post(
        "/api/integrations/gitlab/webhook/",
        data=json.dumps({}),
        content_type="application/json",
        HTTP_X_GITLAB_TOKEN="wrong",
        HTTP_X_GITLAB_EVENT="Merge Request Hook",
    )
    with patch(
        "plane.prismatica_integrations.views._cfg",
        return_value={
            "IS_GITLAB_SYNC_ENABLED": "1",
            "GITLAB_WEBHOOK_SECRET": "real-secret",
            "GITLAB_AUTO_COMPLETE_ON_MERGE": "1",
        },
    ):
        resp = GitLabWebhookEndpoint.as_view()(req)
    assert resp.status_code == 403


@pytest.mark.unit
def test_teams_help_command_returns_adaptive_card():
    from plane.prismatica_integrations.handlers.teams import handle_teams_command

    card = handle_teams_command({"text": "<at>Plane</at> help", "from": {"name": "Faizan"}})
    assert card["type"] == "message"
    assert card["attachments"][0]["contentType"] == "application/vnd.microsoft.card.adaptive"
