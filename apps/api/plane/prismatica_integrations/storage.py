# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Zero-migration persistence helpers backed by existing Plane models."""

import html
import json

from django.db.models import Q
from django.utils import timezone

from plane.db.models import Issue, IssueComment, IssueLink, Project, State
from plane.prismatica_integrations.parser import build_suggested_branch, extract_figma_urls


def issue_key(issue: Issue) -> str:
    return f"{issue.project.identifier}-{issue.sequence_id}"


def find_issues(refs: list[tuple[str, int]]) -> list[Issue]:
    """Fetch active Plane issues matching any (project.identifier, sequence_id) tuple."""
    if not refs:
        return []
    query = Q()
    for identifier, sequence_id in refs:
        query |= Q(project__identifier__iexact=identifier, sequence_id=sequence_id)
    issues = list(
        Issue.objects.select_related("project", "state", "workspace")
        .filter(query, archived_at__isnull=True)
        .order_by("sequence_id")
    )
    by_key = {(i.project.identifier.upper(), i.sequence_id): i for i in issues}
    return [by_key[r] for r in refs if r in by_key]


def resolve_state(project: Project, target_group: str) -> State | None:
    return (
        State.objects.filter(project=project, group=target_group)
        .order_by("-default", "sequence")
        .first()
    )


def transition_state(
    issue: Issue,
    target_group: str,
    only_from_groups: set[str] | None = None,
) -> bool:
    """Move `issue` into `target_group` state if allowed; returns True if changed."""
    current_group = issue.state.group if issue.state else None
    if current_group == target_group:
        return False
    if only_from_groups is not None and current_group not in only_from_groups:
        return False
    target = resolve_state(issue.project, target_group)
    if target is None:
        return False
    issue.state = target
    update_fields = ["state", "updated_at"]
    if target_group == "completed":
        issue.completed_at = timezone.now()
        update_fields.append("completed_at")
    elif current_group == "completed":
        issue.completed_at = None
        update_fields.append("completed_at")
    issue.save(update_fields=update_fields)
    return True


def upsert_link(issue: Issue, url: str, title: str, metadata: dict) -> IssueLink:
    """Create or update an `IssueLink` keyed by `(issue, url)` without touching arbitrary user links."""
    safe_title = (title or url)[:255]
    obj, created = IssueLink.objects.get_or_create(
        issue=issue,
        url=url,
        defaults={
            "project": issue.project,
            "workspace": issue.workspace,
            "title": safe_title,
            "metadata": metadata,
        },
    )
    if not created:
        merged = dict(obj.metadata or {})
        merged.update(metadata)
        obj.title = safe_title
        obj.metadata = merged
        obj.save(update_fields=["title", "metadata", "updated_at"])
    return obj


def post_system_comment(issue: Issue, text_summary: str, link_url: str | None = None, link_label: str | None = None):
    escaped_text = html.escape(text_summary)
    if link_url:
        label = html.escape(link_label or link_url)
        safe_url = html.escape(link_url, quote=True)
        comment_html = f'<p>{escaped_text} — <a href="{safe_url}" target="_blank" rel="noreferrer">{label}</a></p>'
        stripped = f"{text_summary} — {link_url}"
    else:
        comment_html = f"<p>{escaped_text}</p>"
        stripped = text_summary

    return IssueComment.objects.create(
        issue=issue,
        project=issue.project,
        workspace=issue.workspace,
        actor=None,
        comment_html=comment_html,
        comment_stripped=stripped,
        comment_json={"type": "doc", "content": [{"type": "paragraph", "text": stripped}]},
    )


def upsert_external_issue(
    project_identifier: str,
    external_source: str,
    external_id: str,
    name: str,
    description_html: str,
    priority: str = "medium",
    target_group: str = "unstarted",
) -> tuple[Issue | None, bool]:
    """Create or update an external-source Work Item (Sentry, Alertmanager, GitLab/GitHub Issues)."""
    project = (
        Project.objects.select_related("workspace")
        .filter(identifier__iexact=project_identifier)
        .first()
    )
    if project is None:
        return (None, False)

    existing = (
        Issue.objects.select_related("project", "state", "workspace")
        .filter(project=project, external_source=external_source, external_id=str(external_id))
        .first()
    )
    safe_name = (name or external_id)[:255]
    if existing is not None:
        changed = False
        if existing.name != safe_name:
            existing.name = safe_name
            changed = True
        if priority and existing.priority != priority:
            existing.priority = priority
            changed = True
        if changed:
            existing.save(update_fields=["name", "priority", "updated_at"])
        if target_group:
            transition_state(existing, target_group)
        return (existing, False)

    initial_state = resolve_state(project, target_group) or resolve_state(project, "backlog")
    created = Issue.objects.create(
        project=project,
        workspace=project.workspace,
        name=safe_name,
        description_html=description_html,
        priority=priority,
        state=initial_state,
        external_source=external_source,
        external_id=str(external_id),
    )
    return (created, True)


def serialize_dev_links(issue: Issue) -> dict:
    """Group all structured `IssueLink` records and Figma URLs for the Work Item Development UI."""
    links = IssueLink.objects.filter(issue=issue).order_by("-updated_at")
    grouped = {
        "suggested_branch": build_suggested_branch(issue.project.identifier, issue.sequence_id, issue.name),
        "issue_key": issue_key(issue),
        "branches": [],
        "pull_requests": [],
        "commits": [],
        "pipelines": [],
        "external_issues": [],
        "sentry_issues": [],
        "alerts": [],
        "figma_embeds": [],
    }

    kind_map = {
        "branch": "branches",
        "pull_request": "pull_requests",
        "merge_request": "pull_requests",
        "commit": "commits",
        "pipeline": "pipelines",
        "external_issue": "external_issues",
        "sentry": "sentry_issues",
        "alert": "alerts",
        "figma": "figma_embeds",
    }

    seen_figma = set()
    for link in links:
        meta = link.metadata if isinstance(link.metadata, dict) else {}
        kind = meta.get("kind", "")
        target_bucket = kind_map.get(kind)
        if not target_bucket and "figma.com/" in (link.url or ""):
            target_bucket = "figma_embeds"
        if not target_bucket:
            continue
        item = {"id": str(link.id), "title": link.title, "url": link.url, **meta}
        grouped[target_bucket].append(item)
        if target_bucket == "figma_embeds":
            seen_figma.add(link.url)

    desc_text = issue.description_html
    if isinstance(desc_text, dict):
        desc_text = json.dumps(desc_text)
    for figma_url in extract_figma_urls(str(desc_text or "")):
        if figma_url not in seen_figma:
            seen_figma.add(figma_url)
            grouped["figma_embeds"].append(
                {"id": f"desc-{len(seen_figma)}", "title": "Figma Design", "url": figma_url, "kind": "figma"}
            )

    return grouped
