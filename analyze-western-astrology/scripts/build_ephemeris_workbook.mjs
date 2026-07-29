#!/usr/bin/env node
/** Build a formatted XLSX workbook from analyze_ephemeris.py JSON output. */

import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const BODY_ZH = {
  Sun: "太阳", Moon: "月亮", Mercury: "水星", Venus: "金星", Mars: "火星",
  Jupiter: "木星", Saturn: "土星", Uranus: "天王星", Neptune: "海王星",
  Pluto: "冥王星", Chiron: "凯龙星",
};
const SIGN_ZH = {
  Aries: "白羊", Taurus: "金牛", Gemini: "双子", Cancer: "巨蟹", Leo: "狮子", Virgo: "处女",
  Libra: "天秤", Scorpio: "天蝎", Sagittarius: "射手", Capricorn: "摩羯", Aquarius: "水瓶", Pisces: "双鱼",
};
const SIGN_ORDER = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"];
const ASPECT_ZH = { conjunction: "合", sextile: "六合", square: "刑", trine: "拱", opposition: "冲" };
const PHASE_ZH = { new_moon: "新月", first_quarter: "上弦月", full_moon: "满月", last_quarter: "下弦月" };
const HEADER_FILL = "#1F4E78";
const HEADER_FONT = "#FFFFFF";
const BODY_FONT = "#1F2937";
const FONT = "Aptos";

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (!token.startsWith("--")) throw new Error(`Unexpected argument: ${token}`);
    const key = token.slice(2);
    if (key === "help") args.help = true;
    else {
      const value = argv[index + 1];
      if (!value || value.startsWith("--")) throw new Error(`Missing value for --${key}`);
      args[key] = value;
      index += 1;
    }
  }
  return args;
}

function usage() {
  return [
    "Usage:",
    "  node build_ephemeris_workbook.mjs --input analysis.json --output ephemeris.xlsx [--preview-dir previews] [--allow-validation-fail true]",
  ].join("\n");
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

function safeTableName(name) {
  return `T_${name.replace(/[^A-Za-z0-9_]/g, "_")}`.slice(0, 220);
}

function bodyName(name) { return BODY_ZH[name] ?? name; }
function signName(name) { return SIGN_ZH[name] ?? name; }
function aspectName(name) { return ASPECT_ZH[name] ?? name; }

function localWallDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(value)) return value;
  return new Date(`${value.slice(0, 19)}Z`);
}

function positionText(body) {
  const degree = Number(body.degree_in_sign ?? 0);
  const whole = Math.floor(degree);
  const minutes = Math.round((degree - whole) * 60);
  const adjustedWhole = minutes === 60 ? 0 : whole;
  const adjustedMinutes = minutes === 60 ? 0 : minutes;
  const signIndex = SIGN_ORDER.indexOf(body.sign);
  const adjustedSign = minutes === 60 && signIndex >= 0 ? SIGN_ORDER[(signIndex + 1) % 12] : body.sign;
  return `${signName(adjustedSign)} ${String(adjustedWhole).padStart(2, "0")}°${String(adjustedMinutes).padStart(2, "0")}′${body.retrograde ? " ℞" : ""}`;
}

function nonEmptyRows(headers, rows) {
  if (rows.length) return [headers, ...rows];
  return [headers, ["无符合条件的记录", ...Array(Math.max(headers.length - 1, 0)).fill(null)]];
}

const args = parseArgs(process.argv.slice(2));
if (args.help) {
  console.log(usage());
  process.exit(0);
}
if (!args.input || !args.output) throw new Error(usage());

const inputPath = path.resolve(args.input);
const outputPath = path.resolve(args.output);
const previewDir = args["preview-dir"] ? path.resolve(args["preview-dir"]) : null;
const data = JSON.parse(await fs.readFile(inputPath, "utf8"));
if (String(data?.meta?.schema_version) !== "1.0") throw new Error(`Unsupported analysis schema: ${data?.meta?.schema_version}`);
const validationFailures = (data.validation ?? []).filter((item) => item?.status === "FAIL");
if (validationFailures.length && args["allow-validation-fail"] !== "true") {
  throw new Error(`Refusing to export an invalid ephemeris: ${validationFailures.map((item) => item.check).join(", ")}`);
}

const workbook = Workbook.create();

function addTableSheet(name, matrix, widths = {}, options = {}) {
  const sheet = workbook.worksheets.add(name);
  const rows = matrix.length;
  const cols = matrix[0].length;
  const lastCol = excelCol(cols);
  const range = sheet.getRange(`A1:${lastCol}${rows}`);
  range.values = matrix;
  range.format.font = { name: FONT, size: 10, color: BODY_FONT };
  range.format.verticalAlignment = "center";
  range.format.wrapText = true;
  const header = sheet.getRange(`A1:${lastCol}1`);
  header.format.fill = HEADER_FILL;
  header.format.font = { name: FONT, size: 11, bold: true, color: HEADER_FONT };
  header.format.horizontalAlignment = "center";
  header.format.rowHeight = 28;
  const table = sheet.tables.add(`A1:${lastCol}${rows}`, true, safeTableName(name));
  table.style = "TableStyleMedium2";
  sheet.freezePanes.freezeRows(1);
  if (options.freezeColumns) sheet.freezePanes.freezeColumns(options.freezeColumns);
  sheet.showGridLines = false;
  range.format.autofitRows();
  range.format.autofitColumns();
  for (const [column, width] of Object.entries(widths)) sheet.getRange(`${column}:${column}`).format.columnWidth = width;
  return sheet;
}

const sourceMeta = data.meta.source_meta ?? {};
const events = data.events ?? {};
const explanation = nonEmptyRows(
  ["项目", "内容"],
  [
    ["数据范围", `${data.meta.target_start_local} 至 ${data.meta.target_stop_local}`],
    ["显示时区", data.meta.timezone],
    ["每日采样", `${data.meta.daily_sample_time_local}（当地时间）`],
    ["天文数据", "NASA/JPL Horizons 地心视黄经/黄纬；用于公共天象与个人行运时间复核"],
    ["个人盘面", "本命宫位、角点、返照盘与软件相位表仍需由排盘软件读取，不由JPL替代"],
    ["插值精度", data.meta.interpolation_precision],
    ["食相说明", "食相候选仅由朔望与月纬筛查，类型及接触时刻必须对照权威食相目录"],
    ["本命参数", data.meta.natal_points_included ? "已载入匿名本命点；详见个人行运" : "未提供，因此不生成个人行运记录"],
    ["TLS校验", sourceMeta.tls_verification ?? "未记录"],
    ["生成时间UTC", data.meta.generated_at_utc],
  ],
);
const explanationSheet = addTableSheet("说明", explanation, { A: 18, B: 90 });
explanationSheet.getRange(`B${explanation.length}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const dailyBodies = data.daily?.length ? Object.keys(data.daily[0].bodies ?? {}) : [];
const dailyWideHeaders = ["日期", "当地时间", ...dailyBodies.map(bodyName)];
const dailyWideRows = (data.daily ?? []).map((day) => [
  new Date(`${day.date_local}T00:00:00Z`),
  day.time_local,
  ...dailyBodies.map((body) => positionText(day.bodies[body])),
]);
const dailyWide = addTableSheet("每日星历_宽表", nonEmptyRows(dailyWideHeaders, dailyWideRows), { A: 14, B: 11 }, { freezeColumns: 2 });
dailyWide.getRange(`A2:A${Math.max(dailyWideRows.length + 1, 2)}`).format.numberFormat = "yyyy-mm-dd";
for (let index = 3; index <= dailyWideHeaders.length; index += 1) {
  dailyWide.getRange(`${excelCol(index)}:${excelCol(index)}`).format.columnWidth = 16;
}

const dailyLongHeaders = ["日期", "当地时间", "天体", "黄经", "黄纬", "速度(°/日)", "星座", "座内度数", "逆行", "位置文本"];
const dailyLongRows = [];
for (const day of data.daily ?? []) {
  for (const body of dailyBodies) {
    const state = day.bodies[body];
    dailyLongRows.push([
      new Date(`${day.date_local}T00:00:00Z`), day.time_local, bodyName(body), state.longitude,
      state.latitude, state.speed_deg_per_day, signName(state.sign), state.degree_in_sign,
      state.retrograde ? "是" : "否", positionText(state),
    ]);
  }
}
const dailyLong = addTableSheet("每日星历_长表", nonEmptyRows(dailyLongHeaders, dailyLongRows), { A: 14, B: 11, C: 11, D: 13, E: 12, F: 14, G: 11, H: 12, I: 9, J: 18 }, { freezeColumns: 3 });
dailyLong.getRange(`A2:A${Math.max(dailyLongRows.length + 1, 2)}`).format.numberFormat = "yyyy-mm-dd";
dailyLong.getRange(`D2:H${Math.max(dailyLongRows.length + 1, 2)}`).format.numberFormat = "0.000000";

const ingressRows = (events.ingresses ?? []).map((item) => [
  localWallDate(item.exact_local), bodyName(item.body), item.direction === "retrograde" ? "逆行进入" : "顺行进入",
  signName(item.entered_sign), item.longitude,
]);
const ingressSheet = addTableSheet("换座清单", nonEmptyRows(["当地时间", "天体", "方向", "进入星座", "黄经"], ingressRows), { A: 27, B: 11, C: 12, D: 12, E: 13 });
if (ingressRows.length) ingressSheet.getRange(`A2:A${ingressRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const stationRows = (events.stations ?? []).map((item) => [
  localWallDate(item.exact_local), bodyName(item.body), item.station === "retrograde" ? "驻逆" : "驻顺",
  signName(item.sign), item.degree_in_sign, item.longitude,
]);
const stationSheet = addTableSheet("驻留清单", nonEmptyRows(["当地时间", "天体", "事件", "星座", "座内度数", "黄经"], stationRows), { A: 27, B: 11, C: 10, D: 12, E: 13, F: 13 });
if (stationRows.length) stationSheet.getRange(`A2:A${stationRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const retrogradeRows = (events.retrograde_cycles ?? []).map((item) => [
  bodyName(item.body), localWallDate(item.start_local), localWallDate(item.end_local), item.continues_after_range ? "是" : "否",
]);
const retrogradeSheet = addTableSheet("逆行周期", nonEmptyRows(["天体", "开始（当地）", "结束（当地）", "跨出范围"], retrogradeRows), { A: 12, B: 28, C: 28, D: 12 });
if (retrogradeRows.length) retrogradeSheet.getRange(`B2:C${retrogradeRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const aspectRows = (events.major_aspects ?? []).map((item) => [
  localWallDate(item.exact_local), bodyName(item.body1), aspectName(item.aspect), bodyName(item.body2), item.angle,
]);
const aspectSheet = addTableSheet("主要相位", nonEmptyRows(["当地时间", "天体1", "相位", "天体2", "角度"], aspectRows), { A: 27, B: 12, C: 10, D: 12, E: 10 });
if (aspectRows.length) aspectSheet.getRange(`A2:A${aspectRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const phaseRows = (events.lunar_phases ?? []).map((item) => [
  localWallDate(item.exact_local), PHASE_ZH[item.phase] ?? item.phase, signName(item.sign), item.degree_in_sign,
  item.longitude, item.moon_latitude,
]);
const phaseSheet = addTableSheet("月相", nonEmptyRows(["当地时间", "月相", "星座", "座内度数", "月亮黄经", "月亮黄纬"], phaseRows), { A: 27, B: 12, C: 12, D: 13, E: 13, F: 13 });
if (phaseRows.length) phaseSheet.getRange(`A2:A${phaseRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const eclipseRows = (events.eclipse_candidates ?? []).map((item) => [
  localWallDate(item.exact_local), item.candidate_type === "solar_eclipse" ? "日食候选" : "月食候选",
  signName(item.sign), item.degree_in_sign, item.moon_latitude, "必须复核", item.note,
]);
const eclipseSheet = addTableSheet("食相候选", nonEmptyRows(["当地时间", "候选类型", "星座", "座内度数", "月亮黄纬", "状态", "说明"], eclipseRows), { A: 27, B: 13, C: 12, D: 13, E: 13, F: 12, G: 65 });
if (eclipseRows.length) eclipseSheet.getRange(`A2:A${eclipseRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const personalRows = (events.personal_transits ?? []).map((item) => [
  localWallDate(item.window_start_local), localWallDate(item.exact_local), localWallDate(item.window_end_local), bodyName(item.transiting_body),
  aspectName(item.aspect), item.natal_point, item.natal_kind, item.orb_limit,
]);
const personalSheet = addTableSheet("个人行运", nonEmptyRows(["进入容许度", "精确时间", "离开容许度", "行运行星", "相位", "本命点", "本命点类型", "容许度"], personalRows), { A: 27, B: 27, C: 27, D: 12, E: 10, F: 16, G: 14, H: 11 });
if (personalRows.length) personalSheet.getRange(`A2:C${personalRows.length + 1}`).format.numberFormat = "yyyy-mm-dd hh:mm";

const validationRows = [
  ...(data.validation ?? []).map((item) => [item.check, item.status, item.detail]),
  ...(data.warnings ?? []).map((warning) => ["方法限制", "WARN", warning]),
];
const validationSheet = addTableSheet("校验报告", nonEmptyRows(["检查项", "状态", "说明"], validationRows), { A: 32, B: 11, C: 85 });
validationSheet.getRange(`A2:C${validationRows.length + 1}`).format.rowHeight = 42;

const signatures = sourceMeta.api_signatures ?? {};
const signatureRows = Object.entries(signatures).map(([body, info]) => [
  bodyName(body), info.source ?? sourceMeta.source, info.version ?? "", info.request_url ?? sourceMeta.source_url,
]);
const sourceRows = [
  ["JPL API文档", "参数与返回格式", sourceMeta.documentation_url ?? "https://ssd-api.jpl.nasa.gov/doc/horizons.html", "检查signature.version与error"],
  ["JPL Horizons", "地心视黄经/黄纬", sourceMeta.source_url ?? "https://ssd.jpl.nasa.gov/api/horizons.api", sourceMeta.quantity ?? "quantity 31"],
  ...signatureRows.map((row) => [`JPL请求：${row[0]}`, `${row[1]} API ${row[2]}`, row[3], "原始请求URL"]),
];
const sourceSheet = addTableSheet("来源", nonEmptyRows(["来源", "用途", "URL", "备注"], sourceRows), { A: 24, B: 30, C: 95, D: 38 });
sourceSheet.getRange(`A2:D${sourceRows.length + 1}`).format.rowHeight = 32;
sourceSheet.getRange(`C2:C${sourceRows.length + 1}`).format.wrapText = false;

if (previewDir) {
  await fs.mkdir(previewDir, { recursive: true });
  for (const sheet of workbook.worksheets.items) {
    const used = sheet.getUsedRange();
    const address = used?.address ?? "A1:A1";
    const end = address.split(":").at(-1) ?? "A1";
    const lastCol = end.replace(/\d+/g, "") || "A";
    const lastRow = Number(end.replace(/\D+/g, "")) || 1;
    const renderRange = `A1:${lastCol}${Math.min(lastRow, 35)}`;
    const preview = await workbook.render({ sheetName: sheet.name, range: renderRange, scale: 1, format: "png" });
    const safeName = sheet.name.replace(/[\\/:*?"<>|]/g, "_");
    await fs.writeFile(path.join(previewDir, `${safeName}.png`), new Uint8Array(await preview.arrayBuffer()));
  }
}

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
const errorText = String(errors.ndjson ?? "");
if (/"matchCount"\s*:\s*[1-9]/.test(errorText)) throw new Error(`Workbook error scan failed: ${errorText}`);

await fs.mkdir(path.dirname(outputPath), { recursive: true });
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(outputPath);
console.log(JSON.stringify({ output: outputPath, sheets: workbook.worksheets.items.map((sheet) => sheet.name) }, null, 2));
