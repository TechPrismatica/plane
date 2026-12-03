/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@plane/constants";

type DevLinkItem = {
  id: string;
  title: string;
  url: string;
  provider?: string;
  state?: string;
  status?: string;
  draft?: boolean;
  short_sha?: string;
  author?: string;
  branch?: string;
  source_branch?: string;
  target_branch?: string;
  level?: string;
  severity?: string;
  short_id?: string;
  number?: string | number;
};

type DevLinksResponse = {
  suggested_branch: string;
  issue_key: string;
  branches: DevLinkItem[];
  pull_requests: DevLinkItem[];
  commits: DevLinkItem[];
  pipelines: DevLinkItem[];
  external_issues: DevLinkItem[];
  sentry_issues: DevLinkItem[];
  alerts: DevLinkItem[];
  figma_embeds: DevLinkItem[];
};

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
};

function badgeTone(status?: string): string {
  switch ((status || "").toLowerCase()) {
    case "merged":
      return "bg-purple-500/15 text-purple-400 border-purple-500/30";
    case "success":
    case "resolved":
      return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
    case "failed":
    case "closed":
    case "critical":
    case "fatal":
    case "firing":
      return "bg-rose-500/15 text-rose-400 border-rose-500/30";
    case "running":
    case "opened":
    case "open":
    case "active":
      return "bg-sky-500/15 text-sky-400 border-sky-500/30";
    default:
      return "bg-layer-2 text-secondary border-subtle";
  }
}

export function IssueIntegrationsPanel({ workspaceSlug, projectId, issueId }: Props) {
  const [data, setData] = useState<DevLinksResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const [expandedFigma, setExpandedFigma] = useState<Record<string, boolean>>({});

  useEffect(() => {
    let active = true;
    const base = API_BASE_URL || (typeof window !== "undefined" ? window.location.origin : "");
    if (!base || !workspaceSlug || !projectId || !issueId) return;

    fetch(`${base}/api/integrations/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/dev-links/`, {
      credentials: "include",
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((json) => {
        if (active && json) setData(json);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [workspaceSlug, projectId, issueId]);

  if (!data) return null;

  const handleCopyBranch = async () => {
    try {
      await navigator.clipboard.writeText(data.suggested_branch);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard restrictions
    }
  };

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-subtle bg-surface-1 p-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-medium text-primary">Development &amp; Tool Links</div>
        <button
          type="button"
          onClick={handleCopyBranch}
          title={`Copy ${data.suggested_branch}`}
          className="inline-flex items-center gap-1.5 rounded border border-subtle bg-surface-2 px-2 py-1 font-mono text-[11px] text-secondary hover:bg-layer-1 hover:text-primary"
        >
          <span>{copied ? "Copied!" : data.suggested_branch}</span>
        </button>
      </div>

      {data.branches.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-medium text-tertiary">Branches:</span>
          {data.branches.map((b) => (
            <a
              key={b.id}
              href={b.url}
              target="_blank"
              rel="noreferrer"
              className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[11px] hover:underline ${badgeTone(b.status)}`}
            >
              <span>{b.provider === "gitlab" ? "GL" : "GH"}</span>
              <span>{b.branch || b.title}</span>
            </a>
          ))}
        </div>
      )}

      {data.pull_requests.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <span className="text-[11px] font-medium text-tertiary">Merge / Pull Requests</span>
          {data.pull_requests.map((pr) => (
            <a
              key={pr.id}
              href={pr.url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between gap-2 rounded border border-subtle bg-surface-2 px-2.5 py-1.5 hover:bg-layer-1"
            >
              <span className="truncate font-medium text-primary">{pr.title}</span>
              <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] uppercase ${badgeTone(pr.draft ? "draft" : pr.state)}`}>
                {pr.draft ? "draft" : pr.state || "open"}
              </span>
            </a>
          ))}
        </div>
      )}

      {data.pipelines.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-medium text-tertiary">Pipelines:</span>
          {data.pipelines.map((p) => (
            <a
              key={p.id}
              href={p.url}
              target="_blank"
              rel="noreferrer"
              className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] hover:underline ${badgeTone(p.status)}`}
            >
              <span>{p.title}</span>
            </a>
          ))}
        </div>
      )}

      {data.commits.length > 0 && (
        <div className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-tertiary">Commits</span>
          {data.commits.slice(0, 6).map((c) => (
            <a
              key={c.id}
              href={c.url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between gap-2 truncate text-[11px] text-secondary hover:text-primary hover:underline"
            >
              <span className="truncate font-mono">{c.title}</span>
              {c.author && <span className="shrink-0 text-tertiary">{c.author}</span>}
            </a>
          ))}
        </div>
      )}

      {(data.sentry_issues.length > 0 || data.alerts.length > 0 || data.external_issues.length > 0) && (
        <div className="flex flex-wrap gap-1.5">
          {data.sentry_issues.map((s) => (
            <a
              key={s.id}
              href={s.url}
              target="_blank"
              rel="noreferrer"
              className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] hover:underline ${badgeTone(s.status || s.level)}`}
            >
              <span>Sentry: {s.short_id || s.title}</span>
            </a>
          ))}
          {data.alerts.map((a) => (
            <a
              key={a.id}
              href={a.url}
              target="_blank"
              rel="noreferrer"
              className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] hover:underline ${badgeTone(a.status || a.severity)}`}
            >
              <span>{a.title}</span>
            </a>
          ))}
          {data.external_issues.map((ext) => (
            <a
              key={ext.id}
              href={ext.url}
              target="_blank"
              rel="noreferrer"
              className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] hover:underline ${badgeTone(ext.state)}`}
            >
              <span>{ext.title}</span>
            </a>
          ))}
        </div>
      )}

      {data.figma_embeds.length > 0 && (
        <div className="flex flex-col gap-2">
          <span className="text-[11px] font-medium text-tertiary">Figma Designs</span>
          {data.figma_embeds.map((fig) => {
            const isOpen = Boolean(expandedFigma[fig.id]);
            return (
              <div key={fig.id} className="overflow-hidden rounded border border-subtle bg-surface-2">
                <div className="flex items-center justify-between gap-2 px-2.5 py-1.5">
                  <a href={fig.url} target="_blank" rel="noreferrer" className="truncate font-medium text-primary hover:underline">
                    {fig.title || fig.url}
                  </a>
                  <button
                    type="button"
                    onClick={() => setExpandedFigma((prev) => ({ ...prev, [fig.id]: !isOpen }))}
                    className="shrink-0 rounded border border-subtle px-2 py-0.5 text-[11px] text-secondary hover:text-primary"
                  >
                    {isOpen ? "Hide Embed" : "Preview Figma"}
                  </button>
                </div>
                {isOpen && (
                  <iframe
                    title={fig.title || "Figma Embed"}
                    src={`https://www.figma.com/embed?embed_host=plane&url=${encodeURIComponent(fig.url)}`}
                    className="h-80 w-full border-t border-subtle"
                    allowFullScreen
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
