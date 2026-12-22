#!/usr/bin/env node
import { createInterface } from "node:readline";
import { readFileSync } from "node:fs";
import { createReferenceNode } from "./gic.mjs";

const manifestPath = process.argv[2];
if (!manifestPath) {
  process.stderr.write("Usage: node src/stdio.mjs <node-manifest.json>\\n");
  process.exit(2);
}
let manifest;
try { manifest = JSON.parse(readFileSync(manifestPath, "utf8")); }
catch (error) { process.stderr.write(`Cannot load manifest: ${error.message}\\n`); process.exit(2); }
let node;
try { node = createReferenceNode(manifest); }
catch (error) { process.stderr.write(`Invalid manifest: ${error.message}\\n`); process.exit(2); }
const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of lines) {
  if (!line.trim()) continue;
  let request;
  try { request = JSON.parse(line); }
  catch { process.stdout.write(JSON.stringify({ id: null, error: { code: "INVALID_JSON", message: "Input line is not valid JSON" } }) + "\\n"); continue; }
  process.stdout.write(JSON.stringify(node.handle(request)) + "\\n");
}
