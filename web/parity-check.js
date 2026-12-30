"use strict";
// Run by the tests with node, not loaded by the page.
//
// Reads one job as JSON on stdin and prints one answer per case.
//
//   {"op": "explore", "cases": [{"rows": [...], "opts": {"withhold": {...}, "fill": "skip"}}, ...]}
//     answer: [{"id", "signals_used", "priority_score", "ranks": {...}, "detail": {...}}, ...] per case
//
//   {"op": "order", "cases": [{"results": [...]}, ...]}
//     answer: the ids in the order the page lists them, per case
//
//   {"op": "compare", "cases": [{"rows": [...], "id": "...", "withhold": {...}}, ...]}
//     answer: {"skip": standing, "zero": standing} per case
//
//   {"op": "missing", "cases": [{"rows": [...], "id": "...", "withhold": {...}}, ...]}
//     answer: how many of that industry's numbers are missing, per case
//
// The tests compare the first kind with what backbone.workers.priority and percent_ranks return for the same rows.

const fs = require("fs");
const api = require("./priority.js");

const job = JSON.parse(fs.readFileSync(0, "utf8"));
let answers;
if (job.op === "explore") {
  answers = job.cases.map((c) => api.explore(c.rows, c.opts));
} else if (job.op === "order") {
  answers = job.cases.map((c) => api.order(c.results).map((r) => r.id));
} else if (job.op === "compare") {
  answers = job.cases.map((c) => api.compareFill(c.rows, c.id, c.withhold));
} else if (job.op === "missing") {
  answers = job.cases.map((c) => api.missingCount(c.rows, c.id, c.withhold));
} else {
  console.error("unknown op: " + job.op);
  process.exit(2);
}
process.stdout.write(JSON.stringify(answers));
