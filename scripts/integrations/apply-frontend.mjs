import { copyFileSync, mkdirSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, resolve } from "node:path";
import { applyEdit, AnchorMissError } from "../entra/anchors.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const p = (rel) => resolve(root, rel);

function writeTemplates() {
  const source = p("scripts/integrations/templates/issue-integrations-panel.tsx");
  const target = p("apps/web/components/issues/issue-detail-widgets/integrations-panel.tsx");
  mkdirSync(dirname(target), { recursive: true });
  copyFileSync(source, target);
}

export const edits = [
  {
    file: p("apps/web/components/issues/issue-detail-widgets/root.tsx"),
    find: `import { IssueDetailWidgetModals } from "./issue-detail-widget-modals";`,
    insert:
      `import { IssueDetailWidgetModals } from "./issue-detail-widget-modals";\n` +
      `import { IssueIntegrationsPanel } from "./integrations-panel";`,
    marker: `IssueIntegrationsPanel } from "./integrations-panel"`,
  },
  {
    file: p("apps/web/components/issues/issue-detail-widgets/root.tsx"),
    find:
      `        <IssueDetailWidgetCollapsibles\n` +
      `          workspaceSlug={workspaceSlug}\n` +
      `          projectId={projectId}\n` +
      `          issueId={issueId}\n` +
      `          disabled={disabled}\n` +
      `          issueServiceType={issueServiceType}\n` +
      `          hideWidgets={hideWidgets}\n` +
      `        />\n` +
      `      </div>`,
    insert:
      `        <IssueDetailWidgetCollapsibles\n` +
      `          workspaceSlug={workspaceSlug}\n` +
      `          projectId={projectId}\n` +
      `          issueId={issueId}\n` +
      `          disabled={disabled}\n` +
      `          issueServiceType={issueServiceType}\n` +
      `          hideWidgets={hideWidgets}\n` +
      `        />\n` +
      `        <IssueIntegrationsPanel workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} />\n` +
      `      </div>`,
    marker: `<IssueIntegrationsPanel workspaceSlug={workspaceSlug}`,
  },
];

const isMain = import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  const allowNoop = process.argv.includes("--allow-noop");
  writeTemplates();

  let applied = 0;
  try {
    for (const edit of edits) if (applyEdit(edit)) applied++;
  } catch (error) {
    if (error instanceof AnchorMissError) {
      console.error(`\n[integrations codemod] FAILED\n${error.message}\n`);
      process.exit(1);
    }
    throw error;
  }
  console.log(`[integrations codemod] ${applied} edit(s) applied, ${edits.length - applied} already present`);

  if (applied === 0 && !allowNoop) {
    console.error("\n[integrations codemod] FAILED: applied 0 edits on fresh checkout without --allow-noop\n");
    process.exit(1);
  }
}
