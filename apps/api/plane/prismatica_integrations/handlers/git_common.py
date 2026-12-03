# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Shared domain handlers for Git providers (GitLab & GitHub)."""

from plane.prismatica_integrations.parser import extract_closing_refs, extract_issue_refs
from plane.prismatica_integrations.storage import (
    find_issues,
    issue_key,
    post_system_comment,
    transition_state,
    upsert_external_issue,
    upsert_link,
)

ZERO_SHA = "0" * 40


def process_pull_request(
    *,
    provider: str,
    number: int | str,
    title: str,
    description: str,
    url: str,
    state: str,
    action: str,
    draft: bool,
    source_branch: str,
    target_branch: str,
    branch_url: str,
    author: str,
    repo_name: str,
    auto_complete: bool = True,
) -> list[str]:
    """Upsert MR/PR + branch links, post activity comment, and advance work-item state."""
    search_text = f"{source_branch}\n{title}\n{description}"
    refs = extract_issue_refs(search_text)
    if not refs or not url:
        return []

    closing = extract_closing_refs(f"{title}\n{description}")
    issues = find_issues(refs)
    updated = []
    kind_label = "MR" if provider == "gitlab" else "PR"

    for issue in issues:
        ref = (issue.project.identifier.upper(), issue.sequence_id)
        upsert_link(
            issue,
            url,
            f"[{repo_name} {kind_label} !{number}] {title}" if provider == "gitlab" else f"[{repo_name} #{number}] {title}",
            {
                "kind": "pull_request",
                "provider": provider,
                "number": number,
                "state": state,
                "draft": draft,
                "source_branch": source_branch,
                "target_branch": target_branch,
                "author": author,
                "repo": repo_name,
            },
        )
        if source_branch and branch_url:
            upsert_link(
                issue,
                branch_url,
                source_branch,
                {
                    "kind": "branch",
                    "provider": provider,
                    "branch": source_branch,
                    "repo": repo_name,
                    "status": "deleted" if state == "merged" else "active",
                },
            )

        if state == "merged":
            post_system_comment(
                issue,
                f"{provider.title()} {kind_label} merged by {author}: {title}",
                url,
                f"{repo_name} {kind_label} #{number}",
            )
            if auto_complete or ref in closing:
                transition_state(issue, "completed")
        elif action in {"open", "opened", "reopen", "reopened", "ready_for_review"}:
            verb = "reopened" if action in {"reopen", "reopened"} else "ready for review" if action == "ready_for_review" else "opened"
            post_system_comment(
                issue,
                f"{provider.title()} {kind_label} {verb} by {author}: {title}",
                url,
                f"{repo_name} {kind_label} #{number}",
            )
            transition_state(issue, "started", only_from_groups={"backlog", "unstarted"})
        elif action == "approved":
            post_system_comment(
                issue,
                f"{provider.title()} {kind_label} approved by {author}: {title}",
                url,
                f"{repo_name} {kind_label} #{number}",
            )
        elif action in {"close", "closed"}:
            post_system_comment(
                issue,
                f"{provider.title()} {kind_label} closed without merge: {title}",
                url,
                f"{repo_name} {kind_label} #{number}",
            )

        updated.append(issue_key(issue))

    return updated


def process_push(
    *,
    provider: str,
    ref_name: str,
    before_sha: str,
    after_sha: str,
    branch_url: str,
    repo_name: str,
    commits: list[dict],
) -> list[str]:
    """Record active/deleted branches and deduplicated commits referencing Plane work items."""
    branch = ref_name.removeprefix("refs/heads/")
    deleted = after_sha == ZERO_SHA
    branch_refs = extract_issue_refs(branch)
    commit_map: list[tuple[dict, list[tuple[str, int]]]] = []
    all_refs = list(branch_refs)

    for commit in commits:
        msg = commit.get("message") or ""
        c_refs = extract_issue_refs(msg)
        if c_refs or branch_refs:
            target_refs = c_refs or branch_refs
            commit_map.append((commit, target_refs))
            for r in target_refs:
                if r not in all_refs:
                    all_refs.append(r)

    if not all_refs:
        return []

    issues = {
        (i.project.identifier.upper(), i.sequence_id): i
        for i in find_issues(all_refs)
    }
    updated = set()

    if branch_url:
        for r in branch_refs:
            issue = issues.get(r)
            if issue is None:
                continue
            upsert_link(
                issue,
                branch_url,
                branch,
                {
                    "kind": "branch",
                    "provider": provider,
                    "branch": branch,
                    "repo": repo_name,
                    "status": "deleted" if deleted else "active",
                },
            )
            if not deleted:
                transition_state(issue, "started", only_from_groups={"backlog", "unstarted"})
            updated.add(issue_key(issue))

    for commit, target_refs in commit_map:
        c_url = commit.get("url")
        sha = (commit.get("id") or "")[:8]
        first_line = (commit.get("message") or "").splitlines()[0].strip() if commit.get("message") else sha
        author = ((commit.get("author") or {}).get("name")) or "dev"
        if not c_url:
            continue
        for r in target_refs:
            issue = issues.get(r)
            if issue is None:
                continue
            upsert_link(
                issue,
                c_url,
                f"{sha}: {first_line}",
                {
                    "kind": "commit",
                    "provider": provider,
                    "sha": commit.get("id") or sha,
                    "short_sha": sha,
                    "branch": branch,
                    "author": author,
                    "repo": repo_name,
                    "message": first_line,
                },
            )
            if before_sha != ZERO_SHA or not deleted:
                transition_state(issue, "started", only_from_groups={"backlog", "unstarted"})
            updated.add(issue_key(issue))

    return sorted(updated)


def process_pipeline_status(
    *,
    provider: str,
    name: str,
    status: str,
    url: str,
    ref_text: str,
    sha: str,
    repo_name: str,
) -> list[str]:
    """Attach CI pipeline / Actions check status to any referenced work item."""
    refs = extract_issue_refs(ref_text)
    if not refs or not url:
        return []
    updated = []
    for issue in find_issues(refs):
        upsert_link(
            issue,
            url,
            f"{name} ({status})",
            {
                "kind": "pipeline",
                "provider": provider,
                "name": name,
                "status": status,
                "sha": (sha or "")[:8],
                "repo": repo_name,
            },
        )
        updated.append(issue_key(issue))
    return updated


def process_external_git_issue(
    *,
    provider: str,
    repo_name: str,
    external_id: str,
    number: int | str,
    title: str,
    description_html: str,
    url: str,
    action: str,
    is_closed: bool,
    default_project: str | None = None,
) -> list[str]:
    """Link an external Git issue referencing KEY-123, or sync into `default_project`."""
    refs = extract_issue_refs(f"{title}\n{description_html}")
    updated = []
    if refs:
        for issue in find_issues(refs):
            upsert_link(
                issue,
                url,
                f"[{repo_name} #{number}] {title}",
                {"kind": "external_issue", "provider": provider, "number": number, "state": "closed" if is_closed else "open"},
            )
            updated.append(issue_key(issue))
        return updated

    if not default_project:
        return []

    target_group = "completed" if is_closed else ("started" if action == "reopen" else "unstarted")
    issue, created = upsert_external_issue(
        project_identifier=default_project,
        external_source=provider,
        external_id=external_id,
        name=title,
        description_html=description_html or f'<p><a href="{url}">{repo_name} #{number}</a></p>',
        priority="medium",
        target_group=target_group,
    )
    if issue is None:
        return []
    upsert_link(
        issue,
        url,
        f"[{repo_name} #{number}] {title}",
        {"kind": "external_issue", "provider": provider, "number": number, "state": "closed" if is_closed else "open"},
    )
    if created:
        post_system_comment(issue, f"Synced from {provider.title()} issue #{number}", url, f"{repo_name} #{number}")
    return [issue_key(issue)]
