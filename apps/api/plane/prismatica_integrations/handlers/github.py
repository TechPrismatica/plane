# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from plane.prismatica_integrations.handlers.git_common import (
    process_external_git_issue,
    process_pipeline_status,
    process_pull_request,
    process_push,
)


def handle_pull_request(payload: dict, auto_complete: bool = True) -> list[str]:
    pr = payload.get("pull_request") or {}
    repo = payload.get("repository") or {}
    repo_url = (repo.get("html_url") or "").rstrip("/")
    source_branch = ((pr.get("head") or {}).get("ref")) or ""
    branch_url = f"{repo_url}/tree/{source_branch}" if repo_url and source_branch else ""
    merged = bool(pr.get("merged"))
    state = "merged" if merged else (pr.get("state") or "open")
    action = payload.get("action") or ""
    if state == "merged":
        action = "merged"
    return process_pull_request(
        provider="github",
        number=pr.get("number") or "",
        title=pr.get("title") or "",
        description=pr.get("body") or "",
        url=pr.get("html_url") or "",
        state=state,
        action=action,
        draft=bool(pr.get("draft")),
        source_branch=source_branch,
        target_branch=((pr.get("base") or {}).get("ref")) or "",
        branch_url=branch_url,
        author=((pr.get("user") or {}).get("login")) or "github",
        repo_name=repo.get("full_name") or repo.get("name") or "github",
        auto_complete=auto_complete,
    )


def handle_push(payload: dict) -> list[str]:
    repo = payload.get("repository") or {}
    repo_url = (repo.get("html_url") or "").rstrip("/")
    ref_name = payload.get("ref") or ""
    branch = ref_name.removeprefix("refs/heads/")
    branch_url = f"{repo_url}/tree/{branch}" if repo_url and branch else ""
    return process_push(
        provider="github",
        ref_name=ref_name,
        before_sha=payload.get("before") or "",
        after_sha=payload.get("after") or "",
        branch_url=branch_url,
        repo_name=repo.get("full_name") or repo.get("name") or "github",
        commits=payload.get("commits") or [],
    )


def handle_check_run(payload: dict) -> list[str]:
    check = payload.get("check_run") or {}
    repo = payload.get("repository") or {}
    prs = check.get("pull_requests") or []
    head_branch = ((check.get("check_suite") or {}).get("head_branch")) or ""
    ref_text = f"{head_branch}\n" + "\n".join(str(p.get("url") or "") for p in prs)
    status = check.get("conclusion") or check.get("status") or "unknown"
    return process_pipeline_status(
        provider="github",
        name=check.get("name") or "GitHub Check",
        status=status,
        url=check.get("html_url") or "",
        ref_text=ref_text,
        sha=check.get("head_sha") or "",
        repo_name=repo.get("full_name") or repo.get("name") or "github",
    )


def handle_issues(payload: dict, default_project: str | None = None) -> list[str]:
    gh_issue = payload.get("issue") or {}
    repo = payload.get("repository") or {}
    return process_external_git_issue(
        provider="github",
        repo_name=repo.get("full_name") or repo.get("name") or "github",
        external_id=f"{repo.get('full_name', 'gh')}#{gh_issue.get('number', '')}",
        number=gh_issue.get("number") or "",
        title=gh_issue.get("title") or "",
        description_html=gh_issue.get("body") or "",
        url=gh_issue.get("html_url") or "",
        action=payload.get("action") or "",
        is_closed=(gh_issue.get("state") == "closed" or payload.get("action") == "closed"),
        default_project=default_project,
    )
