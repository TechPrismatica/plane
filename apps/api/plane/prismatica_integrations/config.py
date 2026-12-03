# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import os

INTEGRATION_CONFIG_VARIABLES = [
    # GitLab (Self-Managed / GitLab.com)
    {
        "key": "IS_GITLAB_SYNC_ENABLED",
        "value": os.environ.get("IS_GITLAB_SYNC_ENABLED", "0"),
        "category": "GITLAB_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "GITLAB_SYNC_URL",
        "value": os.environ.get("GITLAB_SYNC_URL", ""),
        "category": "GITLAB_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "GITLAB_WEBHOOK_SECRET",
        "value": os.environ.get("GITLAB_WEBHOOK_SECRET", ""),
        "category": "GITLAB_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "GITLAB_AUTO_COMPLETE_ON_MERGE",
        "value": os.environ.get("GITLAB_AUTO_COMPLETE_ON_MERGE", "1"),
        "category": "GITLAB_SYNC",
        "is_encrypted": False,
    },
    # GitHub
    {
        "key": "IS_GITHUB_SYNC_ENABLED",
        "value": os.environ.get("IS_GITHUB_SYNC_ENABLED", "0"),
        "category": "GITHUB_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "GITHUB_WEBHOOK_SECRET",
        "value": os.environ.get("GITHUB_WEBHOOK_SECRET", ""),
        "category": "GITHUB_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "GITHUB_AUTO_COMPLETE_ON_MERGE",
        "value": os.environ.get("GITHUB_AUTO_COMPLETE_ON_MERGE", "1"),
        "category": "GITHUB_SYNC",
        "is_encrypted": False,
    },
    # Sentry
    {
        "key": "IS_SENTRY_SYNC_ENABLED",
        "value": os.environ.get("IS_SENTRY_SYNC_ENABLED", "0"),
        "category": "SENTRY_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "SENTRY_WEBHOOK_SECRET",
        "value": os.environ.get("SENTRY_WEBHOOK_SECRET", ""),
        "category": "SENTRY_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "SENTRY_DEFAULT_PROJECT",
        "value": os.environ.get("SENTRY_DEFAULT_PROJECT", ""),
        "category": "SENTRY_SYNC",
        "is_encrypted": False,
    },
    # Prometheus Alertmanager
    {
        "key": "IS_ALERTS_SYNC_ENABLED",
        "value": os.environ.get("IS_ALERTS_SYNC_ENABLED", "0"),
        "category": "ALERTS_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "ALERTS_WEBHOOK_TOKEN",
        "value": os.environ.get("ALERTS_WEBHOOK_TOKEN", ""),
        "category": "ALERTS_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "ALERTS_DEFAULT_PROJECT",
        "value": os.environ.get("ALERTS_DEFAULT_PROJECT", ""),
        "category": "ALERTS_SYNC",
        "is_encrypted": False,
    },
    # Microsoft Teams
    {
        "key": "IS_TEAMS_SYNC_ENABLED",
        "value": os.environ.get("IS_TEAMS_SYNC_ENABLED", "0"),
        "category": "TEAMS_SYNC",
        "is_encrypted": False,
    },
    {
        "key": "TEAMS_OUTGOING_WEBHOOK_SECRET",
        "value": os.environ.get("TEAMS_OUTGOING_WEBHOOK_SECRET", ""),
        "category": "TEAMS_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "TEAMS_INCOMING_WEBHOOK_URL",
        "value": os.environ.get("TEAMS_INCOMING_WEBHOOK_URL", ""),
        "category": "TEAMS_SYNC",
        "is_encrypted": True,
    },
    {
        "key": "TEAMS_DEFAULT_PROJECT",
        "value": os.environ.get("TEAMS_DEFAULT_PROJECT", ""),
        "category": "TEAMS_SYNC",
        "is_encrypted": False,
    },
]

INTEGRATION_CONFIG_BY_KEY = {v["key"]: v for v in INTEGRATION_CONFIG_VARIABLES}


def get_integration_settings(keys: list[tuple[str, str]]) -> dict[str, str]:
    """Resolve integration config with non-empty env vars taking precedence over DB rows."""
    resolved: dict[str, str] = {}
    missing_from_env: list[dict[str, str]] = []
    defaults_by_key: dict[str, str] = {}

    for key, default in keys:
        env_val = (os.environ.get(key) or "").strip()
        if env_val:
            resolved[key] = env_val
        else:
            defaults_by_key[key] = default
            missing_from_env.append({"key": key, "default": default})

    if missing_from_env:
        from plane.license.utils.instance_value import get_configuration_value

        db_values = get_configuration_value(missing_from_env)
        for item, db_val in zip(missing_from_env, db_values):
            key = item["key"]
            trimmed = str(db_val).strip() if db_val is not None else ""
            resolved[key] = trimmed if trimmed else defaults_by_key[key]

    return resolved
