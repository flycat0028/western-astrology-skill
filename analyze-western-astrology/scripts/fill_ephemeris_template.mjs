#!/usr/bin/env node
/** Fill user-defined ranges in an existing XLSX template without replacing its layout. */

import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const SIGN_ZH = {
  Aries: "白羊", Taurus: "金牛", Gemini: "双子", Cancer: "巨蟹", Leo: "狮子", Virgo: "处女",
  Libra: "天秤", Scorpio: "天蝎", Sagittarius: "射手", Capricorn: "摩羯", Aquarius: "水瓶", Pisces: "双鱼",
};
const SIGN_ORDER = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"];

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index];
    const value = argv[index + 1];
    if (!key?.startsWith("--") || !value) {
      throw new Error("Usage: node fill_ephemeris_template.mjs --input analysis.json --template template.xlsx --map map.json --output output.xlsx [--preview-dir previews]");
    }
    args[key.slice(2)] = value;
  }
  return args;
}

function excelCol(number) {
  let value = number;
  let output = "";
  while (value > 0) {
    value -= 1;
    output = String.fromCharCode(65 + (value % 26)) + output;
    value = Math.floor(value / 26);
  }
  return output;
}

function startCell(value) {
  const match = /^([A-Z]+)([1-9]\d*)$/i.exec(String(value));
  if (!match) throw new Error(`Invalid start_cell: ${value}`);
  let column = 0;
  for (const char of match[1].toUpperCase()) column = column * 26 + char.charCodeAt(0) - 64;
  return { row: Number(match[2]), column };
}

function positionText(state, locale) {
  const degree = Number(state?.degree_in_sign ?? 0);
  const whole = Math.floor(degree);
  const minutes = Math.round((degree - whole) * 60);
  const adjustedWhole = minutes === 60 ? 0 : whole;
  const adjustedMinutes = minutes === 60 ? 0 : minutes;
  const signIndex = SIGN_ORDER.indexOf(state?.sign);
  const adjustedSign = minutes === 60 && signIndex >= 0 ? SIGN_ORDER[(signIndex + 1) % 12] : state?.sign;
  const sign = locale === "zh-CN" ? (SIGN_ZH[adjustedSign] ?? adjustedSign ?? "") : (adjustedSign ?? "");
  return `${sign} ${adjustedWhole}°${String(adjustedMinutes).padStart(2, "0")}′${state?.retrograde ? (locale === "zh-CN" ? " ℞" : " R") : ""}`;
}

function dailyRows(data, locale) {
  return (data.daily ?? []).map((day) => {
    const row = { date_local: day.date_local, time_local: day.time_local, utc: day.utc };
    for (const [body, state] of Object.entries(day.bodies ?? {})) {
      row[`${body}.position`] = positionText(state, locale);
      row[`${body}.longitude`] = state.longitude;
      row[`${body}.latitude`] = state.latitude;
      row[`${body}.speed`] = state.speed_deg_per_day;
      row[`${body}.sign`] = state.sign;
      row[`${body}.degree`] = state.degree_in_sign;
      row[`${body}.retrograde`] = Boolean(state.retrograde);
    }
    return row;
  });
}

function datasets(data, locale) {
  const events = data.events ?? {};
  return {
    daily: dailyRows(data, locale),
    ingresses: events.ingresses ?? [],
    stations: events.stations ?? [],
    retrograde_cycles: events.retrograde_cycles ?? [],
    major_aspects: events.major_aspects ?? [],
    lunar_phases: events.lunar_phases ?? [],
    eclipse_candidates: events.eclipse_candidates ?? [],
    personal_transits: events.personal_transits ?? [],
    validation: data.validation ?? [],
    warnings: (data.warnings ?? []).map((warning) => ({ warning })),
  };
}

const args = parseArgs(process.argv.slice(2));
for (const required of ["input", "template", "map", "output"]) {
  if (!args[required]) throw new Error(`Missing --${required}`);
}
const data = JSON.parse(await fs.readFile(path.resolve(args.input), "utf8"));
const mapping = JSON.parse(await fs.readFile(path.resolve(args.map), "utf8"));
if (String(data?.meta?.schema_version) !== "1.0") throw new Error(`Unsupported analysis schema: ${data?.meta?.schema_version}`);
const failures = (data.validation ?? []).filter((item) => item?.status === "FAIL");
if (failures.length) throw new Error(`Refusing to fill a template from invalid data: ${failures.map((item) => item.check).join(", ")}`);
if (!Array.isArray(mapping.targets) || !mapping.targets.length) throw new Error("Template map requires a non-empty targets list");

const available = datasets(data, mapping.locale ?? "en");
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(path.resolve(args.template)));
const touchedSheets = new Set();
for (const target of mapping.targets) {
  const rows = available[target.dataset];
  if (!rows) throw new Error(`Unknown dataset ${target.dataset}`);
  if (!Array.isArray(target.columns) || !target.columns.length) throw new Error(`${target.dataset} requires columns`);
  if (!target.clear_range) throw new Error(`${target.dataset} requires clear_range to prevent stale rows`);
  const sheet = workbook.worksheets.getItem(target.sheet);
  if (!sheet) throw new Error(`Template sheet not found: ${target.sheet}`);
  const columns = target.columns.map((column) => typeof column === "string" ? { field: column, header: column } : column);
  for (const column of columns) {
    if (!column?.field) throw new Error(`${target.dataset} contains a column without field`);
  }
  const matrix = [];
  if (target.include_headers !== false) matrix.push(columns.map((column) => column.header ?? column.field));
  for (const row of rows) matrix.push(columns.map((column) => row[column.field] ?? null));
  sheet.getRange(target.clear_range).clear({ applyTo: "contents" });
  if (matrix.length) {
    const start = startCell(target.start_cell ?? "A1");
    const endColumn = excelCol(start.column + columns.length - 1);
    const endRow = start.row + matrix.length - 1;
    sheet.getRange(`${excelCol(start.column)}${start.row}:${endColumn}${endRow}`).values = matrix;
  }
  touchedSheets.add(target.sheet);
}

if (args["preview-dir"]) {
  const previewDir = path.resolve(args["preview-dir"]);
  await fs.mkdir(previewDir, { recursive: true });
  for (const sheetName of touchedSheets) {
    const sheet = workbook.worksheets.getItem(sheetName);
    const used = sheet.getUsedRange();
    const address = used?.address ?? "A1:A1";
    const end = address.split(":").at(-1) ?? "A1";
    const lastCol = end.replace(/\d+/g, "") || "A";
    const lastRow = Number(end.replace(/\D+/g, "")) || 1;
    const preview = await workbook.render({ sheetName, range: `A1:${lastCol}${Math.min(lastRow, 35)}`, scale: 1, format: "png" });
    await fs.writeFile(path.join(previewDir, `${sheetName.replace(/[\\/:*?"<>|]/g, "_")}.png`), new Uint8Array(await preview.arrayBuffer()));
  }
}

await fs.mkdir(path.dirname(path.resolve(args.output)), { recursive: true });
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(path.resolve(args.output));
console.log(JSON.stringify({ output: path.resolve(args.output), touchedSheets: [...touchedSheets] }, null, 2));
