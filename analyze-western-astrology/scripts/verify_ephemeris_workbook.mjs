#!/usr/bin/env node
/** Inspect an exported ephemeris workbook and render every worksheet for QA. */

import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index];
    const value = argv[index + 1];
    if (!key?.startsWith("--") || !value) throw new Error("Usage: node verify_ephemeris_workbook.mjs --input file.xlsx --preview-dir previews");
    args[key.slice(2)] = value;
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));
if (!args.input || !args["preview-dir"]) throw new Error("Usage: node verify_ephemeris_workbook.mjs --input file.xlsx --preview-dir previews");

const inputPath = path.resolve(args.input);
const previewDir = path.resolve(args["preview-dir"]);
await fs.mkdir(previewDir, { recursive: true });
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(inputPath));
const summaries = [];
const errors = [];

for (const sheet of workbook.worksheets.items) {
  const used = sheet.getUsedRange();
  const address = used?.address ?? "A1:A1";
  const values = used?.values ?? [];
  for (let row = 0; row < values.length; row += 1) {
    for (let column = 0; column < (values[row]?.length ?? 0); column += 1) {
      const value = values[row][column];
      if (typeof value === "string" && /^#(REF!|DIV\/0!|VALUE!|NAME\?|N\/A|NUM!|NULL!)/.test(value)) {
        errors.push(`${sheet.name}!R${row + 1}C${column + 1}:${value}`);
      }
    }
  }
  const end = address.split(":").at(-1) ?? "A1";
  const lastCol = end.replace(/\d+/g, "") || "A";
  const lastRow = Number(end.replace(/\D+/g, "")) || 1;
  const renderRange = `A1:${lastCol}${Math.min(lastRow, 35)}`;
  const preview = await workbook.render({ sheetName: sheet.name, range: renderRange, scale: 1, format: "png" });
  const safeName = sheet.name.replace(/[\\/:*?"<>|]/g, "_");
  await fs.writeFile(path.join(previewDir, `${safeName}.png`), new Uint8Array(await preview.arrayBuffer()));
  summaries.push({ sheet: sheet.name, usedRange: address, renderRange });
}

console.log(JSON.stringify({ input: inputPath, summaries, errors }, null, 2));
if (errors.length) process.exitCode = 2;
