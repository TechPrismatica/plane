# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import html

from plane.prismatica_integrations.storage import (
    issue_key,
    post_system_comment,
    upsert_external_issue,
    upsert_link,
)

SEVERITY_PRIORITY = {
    "critical": "urgent",
    "page": "urgent",
    "error": "high",
    "warning": "medium",
    "info": "low",
}


def handle_alertmanager(payload: dict, default_project: str | None = None) -> list[str]:
    """Upsert deduplicated Plane incidents from Prometheus Alertmanager webhook payloads."""
    if not default_project:
        return []

    updated = []
    for alert in payload.get("alerts") or []:
        labels = alert.get("labels") or {}
        annotations = alert.get("annotations") or {}
        alertname = labels.get("alertname") or "PrometheusAlert"
        namespace = labels.get("namespace") or labels.get("job") or ""
        severity = (labels.get("severity") or "warning").lower()
        status = (alert.get("status") or "firing").lower()
        fingerprint = alert.get("fingerprint") or f"{alertname}:{namespace}"
        summary = annotations.get("summary") or annotations.get("description") or alertname
        url = alert.get("generatorURL") or ""

        target_group = "completed" if status == "resolved" else "started"
        priority = SEVERITY_PRIORITY.get(severity, "medium")
        title = f"[Alert] {alertname}" + (f" ({namespace})" if namespace else "")
        desc_html = (
            f"<p><strong>{html.escape(alertname)}</strong> [{html.escape(severity)} / {html.escape(status)}]</p>"
            f"<p>{html.escape(summary)}</p>"
            + (f'<p><a href="{html.escape(url, quote=True)}">View in Prometheus</a></p>' if url else "")
        )

        issue, created = upsert_external_issue(
            project_identifier=default_project,
            external_source="alertmanager",
            external_id=str(fingerprint),
            name=title,
            description_html=desc_html,
            priority=priority,
            target_group=target_group,
        )
        if issue is None:
            continue
        if url:
            upsert_link(
                issue,
                url,
                title,
                {"kind": "alert", "status": status, "severity": severity, "namespace": namespace},
            )
        if created:
            post_system_comment(issue, f"Alert firing: {summary}", url or None, alertname)
        elif status == "resolved":
            post_system_comment(issue, f"Alert resolved: {summary}", url or None, alertname)

        updated.append(issue_key(issue))

    return updated
