# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import html
import requests

from plane.db.models import Issue, Project
from plane.prismatica_integrations.parser import extract_issue_refs, parse_teams_command
from plane.prismatica_integrations.storage import find_issues, issue_key, resolve_state


def build_adaptive_card(title: str, subtitle: str, facts: list[tuple[str, str]], url: str | None = None) -> dict:
    body = [
        {"type": "TextBlock", "text": title, "weight": "Bolder", "size": "Medium", "wrap": True},
        {"type": "TextBlock", "text": subtitle, "isSubtle": True, "spacing": "None", "wrap": True},
    ]
    if facts:
        body.append({"type": "FactSet", "facts": [{"title": k, "value": str(v)} for k, v in facts]})

    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": body,
    }
    if url:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open in Plane", "url": url}]

    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": card,
            }
        ],
    }


def send_teams_notification(
    webhook_url: str,
    title: str,
    subtitle: str,
    facts: list[tuple[str, str]],
    url: str | None = None,
) -> bool:
    if not webhook_url:
        return False
    payload = build_adaptive_card(title=title, subtitle=subtitle, facts=facts, url=url)
    resp = requests.post(webhook_url, json=payload, timeout=3)
    return 200 <= resp.status_code < 300


def handle_teams_command(payload: dict, default_project: str | None = None) -> dict:
    """Handle Microsoft Teams Outgoing Webhook commands (`create`, `status`, `list`, `help`)."""
    cmd, args = parse_teams_command(payload.get("text"))
    sender = ((payload.get("from") or {}).get("name")) or "Teams User"

    if cmd == "help":
        return build_adaptive_card(
            title="Plane Bot Commands",
            subtitle="Manage Prismatica work items directly from Microsoft Teams",
            facts=[
                ("create <PROJ> <title>", "Create a work item in project <PROJ>"),
                ("status <PROJ-123>", "Show status, priority, and details"),
                ("list <PROJ>", "Show the 5 latest open work items"),
            ],
        )

    if cmd == "status":
        refs = extract_issue_refs(" ".join(args))
        issues = find_issues(refs)
        if not issues:
            return build_adaptive_card("Work item not found", "Provide a valid key like VICO-12.", [])
        issue = issues[0]
        return build_adaptive_card(
            title=f"[{issue_key(issue)}] {issue.name}",
            subtitle=f"Project: {issue.project.name}",
            facts=[
                ("State", issue.state.name if issue.state else "Unknown"),
                ("Priority", str(issue.priority or "medium").title()),
            ],
        )

    if cmd == "list":
        proj_ident = (args[0] if args else default_project or "").strip()
        project = Project.objects.filter(identifier__iexact=proj_ident).first() if proj_ident else None
        if project is None:
            return build_adaptive_card("Project not found", "Usage: list <PROJECT_IDENTIFIER>", [])
        recent = (
            Issue.objects.select_related("state")
            .filter(project=project, archived_at__isnull=True)
            .exclude(state__group="completed")
            .order_by("-created_at")[:5]
        )
        facts = [(f"{project.identifier}-{i.sequence_id}", f"{i.name} ({i.state.name if i.state else '?'})") for i in recent]
        return build_adaptive_card(
            title=f"Latest open items in {project.name}",
            subtitle=f"{len(facts)} shown",
            facts=facts or [("None", "No open work items")],
        )

    # cmd == "create"
    proj_ident = default_project or ""
    title_tokens = list(args)
    if title_tokens:
        candidate = Project.objects.select_related("workspace").filter(identifier__iexact=title_tokens[0]).first()
        if candidate is not None:
            project = candidate
            title_tokens = title_tokens[1:]
        else:
            project = Project.objects.select_related("workspace").filter(identifier__iexact=proj_ident).first() if proj_ident else None
    else:
        project = None

    title = " ".join(title_tokens).strip()
    if project is None or not title:
        return build_adaptive_card(
            title="Could not create work item",
            subtitle="Usage: create <PROJECT_IDENTIFIER> <title>",
            facts=[],
        )

    initial_state = resolve_state(project, "unstarted") or resolve_state(project, "backlog")
    created = Issue.objects.create(
        project=project,
        workspace=project.workspace,
        name=title[:255],
        description_html=f"<p>Created from Microsoft Teams by {html.escape(sender)}</p>",
        priority="medium",
        state=initial_state,
        external_source="teams",
    )
    key = f"{project.identifier}-{created.sequence_id}"
    return build_adaptive_card(
        title=f"Created [{key}] {created.name}",
        subtitle=f"Requested by {sender} in {project.name}",
        facts=[("State", initial_state.name if initial_state else "Backlog"), ("Priority", "Medium")],
    )
