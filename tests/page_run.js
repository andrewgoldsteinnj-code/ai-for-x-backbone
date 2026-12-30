"use strict";
// Runs web/priority.js, web/sample.js and web/app.js against a stand-in for the page, so the tests can read
// what the page script writes. It is a test helper, not part of the page.
//
//   node tests/page_run.js <web dir>        job as JSON on stdin, answers as JSON on stdout
//
// job: { "ids": [every id in index.html], "checked": [ids of controls that start checked],
//        "sample": null or the text to run in place of sample.js,
//        "steps": [ { "set": [[id, property, value], ...], "fire": [[id, event], ...], "read": [id, ...] }, ... ] }
//
// The stand-in has only what the page script uses. Asking for an id the page does not have throws, and so does
// a script that uses something the stand-in lacks, so a change in either shows up as a failed test.

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const webDir = process.argv[2];
const job = JSON.parse(fs.readFileSync(0, "utf8"));

class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.attrs = {};
    this.handlers = {};
    this.className = "";
    this.value = "";
    this.checked = false;
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  append(...kids) { for (const kid of kids) this.children.push(kid); }
  replaceChildren(...kids) { this.children = []; this.append(...kids); }
  addEventListener(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); }
  set textContent(text) { this.children = [String(text)]; }
  get textContent() { return this.children.map((kid) => (typeof kid === "string" ? kid : kid.textContent)).join(""); }
  fire(type) { for (const fn of this.handlers[type] || []) fn({ type: type }); }
}

function dump(node) {
  if (typeof node === "string") return node;
  return { tag: node.tag, cls: node.className, attrs: node.attrs, value: node.value, checked: node.checked, kids: node.children.map(dump) };
}

const elements = {};
for (const id of job.ids) elements[id] = new Element("page");
for (const id of job.checked) elements[id].checked = true;

const sandbox = {
  document: {
    getElementById(id) {
      if (!(id in elements)) throw new Error("the page has no element with the id " + id);
      return elements[id];
    },
    createElement(tag) { return new Element(tag); },
  },
};
vm.createContext(sandbox);
const run = (file, text) => vm.runInContext(text, sandbox, { filename: file });
run("priority.js", fs.readFileSync(path.join(webDir, "priority.js"), "utf8"));
run("sample.js", job.sample === null ? fs.readFileSync(path.join(webDir, "sample.js"), "utf8") : job.sample);
run("app.js", fs.readFileSync(path.join(webDir, "app.js"), "utf8"));

const answers = [];
for (const step of job.steps) {
  for (const [id, prop, value] of step.set || []) {
    if (!(id in elements)) throw new Error("no element " + id);
    elements[id][prop] = value;
  }
  for (const [id, type] of step.fire || []) elements[id].fire(type);
  const read = {};
  for (const id of step.read || []) read[id] = dump(elements[id]);
  answers.push(read);
}
process.stdout.write(JSON.stringify(answers));
