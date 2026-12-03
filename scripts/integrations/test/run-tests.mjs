import assert from "node:assert/strict";
import { edits } from "../apply-frontend.mjs";

const violations = [];
for (let i = 0; i < edits.length; i++) {
  for (let j = 0; j < edits.length; j++) {
    if (i === j) continue;
    if (edits[i].file !== edits[j].file) continue;
    if (!edits[i].marker) continue;
    if (edits[j].insert.includes(edits[i].marker)) {
      violations.push(`edit ${i} marker collides with edit ${j} insert`);
    }
  }
}
assert.equal(violations.length, 0, violations.join("\n"));
console.log("integrations codemod harness: 1 passed");
