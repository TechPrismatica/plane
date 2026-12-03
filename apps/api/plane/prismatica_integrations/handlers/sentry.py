# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import html

from plane.prismatica_integrations.parser import extract_issue_refs
from plane.prismatica_integrations.storage import (
    find_issues,
    issue_key,
    post_system_comment,
    upsert_external_issue,
    upsert_link,
)

LEVEL_PRIORITY = {
    "fatal": "urgent",
    "error": "high",
    "warning": "medium",
    "info": "low",
    "debug": "low",
}


def handle_sentry_event(payload: dict, resource: str, default_project: str | None = None) -> list[str]:
    """Sync Sentry issue/alert webhooks into Plane bug work items."""
    action = (payload.get("action") or "").lower()
    data = payload.get("data") or {}
    sentry_issue = data.get("issue") or (data.get("event") or {})
    if not sentry_issue:
        return []

    ext_id = str(sentry_issue.get("id") or sentry_issue.get("issue_id") or "")
    short_id = sentry_issue.get("shortId") or ext_id
    title = sentry_issue.get("title") or sentry_issue.get("culprit") or f"Sentry Issue {short_id}"
    culprit = sentry_issue.get("culprit") or ""
    level = (sentry_issue.get("level") or "error").lower()
    status = (sentry_issue.get("status") or ("resolved" if action == "resolved" else "unresolved")).lower()
    url = sentry_issue.get("permalink") or sentry_issue.get("web_url") or sentry_issue.get("url") or ""
    project_slug = ((sentry_issue.get("project") or {}).get("slug")) or ""

    meta = {
        "kind": "sentry",
        "short_id": short_id,
        "level": level,
        "status": status,
        "culprit": culprit,
        "project": project_slug,
    }

    # If the Sentry issue/alert title explicitly names a Plane key, attach directly
    refs = extract_issue_refs(f"{title} {culprit}")
    if refs:
        updated = []
        for issue in find_issues(refs):
            if url:
                upsert_link(issue, url, f"[Sentry {short_id}] {title}", meta)
            updated.append(issue_key(issue))
        return updated

    if not default_project or not ext_id:
        return []

    target_group = "completed" if status == "resolved" else ("started" if action == "unresolved" else "unstarted")
    priority = LEVEL_PRIORITY.get(level, "high")
    desc_html = (
        f"<p><strong>Sentry {html.escape(str(short_id))}</strong> ({html.escape(level)})</p>"
        f"<p>Culprit: <code>{html.escape(culprit)}</code></p>"
        + (f'<p><a href="{html.escape(url, quote=True)}">Open in Sentry</a></p>' if url else "")
    )

    issue, created = upsert_external_issue(
        project_identifier=default_project,
        external_source="sentry",
        external_id=ext_id,
        name=f"[Sentry {short_id}] {title}",
        description_html=desc_html,
        priority=priority,
        target_group=target_group,
    )
    if issue is None:
        return []
    if url:
        upsert_link(issue, url, f"[Sentry {short_id}] {title}", meta)
    if created:
        post_system_comment(issue, f"Auto-created from Sentry ({resource}: {action or status})", url or None, str(short_id))
    elif status == "resolved":
        post_system_comment(issue, "Marked resolved in Sentry", url or None, str(short_id))

    return [issue_key(issue)]
