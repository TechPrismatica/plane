# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from plane.prismatica_integrations.handlers.git_common import (
    process_external_git_issue,
    process_pipeline_status,
    process_pull_request,
    process_push,
)


def handle_merge_request(payload: dict, auto_complete: bool = True) -> list[str]:
    attrs = payload.get("object_attributes") or {}
    project = payload.get("project") or {}
    repo_url = (project.get("web_url") or "").rstrip("/")
    source_branch = attrs.get("source_branch") or ""
    branch_url = f"{repo_url}/-/tree/{source_branch}" if repo_url and source_branch else ""
    draft = bool(attrs.get("work_in_progress") or attrs.get("draft"))
    return process_pull_request(
        provider="gitlab",
        number=attrs.get("iid") or "",
        title=attrs.get("title") or "",
        description=attrs.get("description") or "",
        url=attrs.get("url") or "",
        state=attrs.get("state") or "opened",
        action=attrs.get("action") or "",
        draft=draft,
        source_branch=source_branch,
        target_branch=attrs.get("target_branch") or "",
        branch_url=branch_url,
        author=(payload.get("user") or {}).get("name") or (payload.get("user") or {}).get("username") or "gitlab",
        repo_name=project.get("path_with_namespace") or project.get("name") or "gitlab",
        auto_complete=auto_complete,
    )


def handle_push(payload: dict) -> list[str]:
    project = payload.get("project") or {}
    repo_url = (project.get("web_url") or "").rstrip("/")
    ref_name = payload.get("ref") or ""
    branch = ref_name.removeprefix("refs/heads/")
    branch_url = f"{repo_url}/-/tree/{branch}" if repo_url and branch else ""
    return process_push(
        provider="gitlab",
        ref_name=ref_name,
        before_sha=payload.get("before") or "",
        after_sha=payload.get("after") or "",
        branch_url=branch_url,
        repo_name=project.get("path_with_namespace") or project.get("name") or "gitlab",
        commits=payload.get("commits") or [],
    )


def handle_pipeline(payload: dict) -> list[str]:
    attrs = payload.get("object_attributes") or {}
    project = payload.get("project") or {}
    repo_url = (project.get("web_url") or "").rstrip("/")
    pid = attrs.get("id")
    commit = payload.get("commit") or {}
    ref_text = f"{attrs.get('ref') or ''}\n{commit.get('message') or ''}"
    url = attrs.get("url") or (f"{repo_url}/-/pipelines/{pid}" if repo_url and pid else "")
    return process_pipeline_status(
        provider="gitlab",
        name=f"GitLab Pipeline #{pid}",
        status=attrs.get("status") or "unknown",
        url=url,
        ref_text=ref_text,
        sha=attrs.get("sha") or "",
        repo_name=project.get("path_with_namespace") or project.get("name") or "gitlab",
    )


def handle_issue(payload: dict, default_project: str | None = None) -> list[str]:
    attrs = payload.get("object_attributes") or {}
    project = payload.get("project") or {}
    return process_external_git_issue(
        provider="gitlab",
        repo_name=project.get("path_with_namespace") or project.get("name") or "gitlab",
        external_id=f"{project.get('id', 'gl')}#{attrs.get('iid', '')}",
        number=attrs.get("iid") or "",
        title=attrs.get("title") or "",
        description_html=attrs.get("description") or "",
        url=attrs.get("url") or "",
        action=attrs.get("action") or "",
        is_closed=(attrs.get("state") == "closed" or attrs.get("action") == "close"),
        default_project=default_project,
    )
