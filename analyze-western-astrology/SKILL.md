---
name: analyze-western-astrology
description: Analyze Western astrology natal charts, chart screenshots, solar returns, lunar returns, transits, annual/monthly/daily forecasts, birth-time uncertainty and optional rectification, ephemeris workbooks, and recurring astrology reports. Use when a user uploads astrology chart screenshots or requests a natal reading, career/wealth/relationship analysis, forecast for a year/month/day or custom period, cross-validation of timing techniques, birth-time rectification, or an astrology reminder/report automation.
---

# Analyze Western Astrology

## Introduce the service

On first use, briefly explain that the skill can provide natal analysis, annual analysis, monthly analysis, daily forecasts, birth-time rectification, and recurring reports when the environment supports automations.

Present user-facing services by purpose and time range. Ask whether the user wants natal, annual, monthly, daily, or a custom-period analysis. Do not ask whether the user wants solar-return data or lunar-return data, and do not require the user to understand forecasting techniques. Select the required return charts automatically from the requested service.

Do not volunteer the chart website, retrieval implementation, cookies, endpoints, or internal validation tools. Discuss them only if the user asks about data provenance, a technical failure must be explained, or manual help is required.

## Collect the minimum information

Request:

- Gregorian birth date.
- Birth time or the narrowest known time range.
- Birthplace at city/county level and country.
- Source and estimated accuracy of the birth time.
- The topic and period the user wants analyzed.
- Location during a solar or lunar return when a forecast requires it.

Ask for sex or a display name only when a chart form requires it; do not treat sex as an astronomical input. Never embed a real user's personal data in the skill, examples, scripts, or repository documentation.

Read [references/intake-and-rectification.md](references/intake-and-rectification.md) whenever the birth time is uncertain or the user requests rectification.

## Confirm the analysis framework

Before every substantive reading, summarize the proposed framework and requested focus, then obtain confirmation. Offer a sensible default instead of making the user design the report. Allow the user to add, remove, or separate a special question from the formal report.

User-facing examples:

- Natal: personality, strengths and weaknesses, career, achievement potential, wealth, marriage and partner profile.
- Annual: overall annual direction, key periods, major opportunities and risks, plus selected life domains.
- Monthly: the month's main theme, career, relationships, wealth, key dates and practical actions.
- Daily: the day's overall tone, career, relationships, money, timing and practical actions.

Internally apply these fixed evidence stacks without asking the user to choose techniques:

- Annual = natal chart + solar return covering the requested year + transits.
- Monthly = natal chart + active solar return + lunar return covering the requested month/cycle + transits.
- Daily = natal chart + active solar return + active lunar return + transits for the requested date.

## Acquire chart data

For every chart task, read [references/chart-data-contract.md](references/chart-data-contract.md). Maintain a session-level `chart-data.json` containing verified chart facts, provenance, validity windows, missing fields, and conflicts. Keep the user's real-world experiences, preferences, and feedback in a separate `user-context.md` only when needed; never use that context file to rewrite chart facts.

Use the existing software-generated chart data rather than calculating a substitute chart. Internally prefer:

- Main entry: `https://xp.ixingpan.com/`
- Forecast entry: `https://xp.ixingpan.com/luck.php`

Use available browser or web-interaction tools to enter the user's data and read the resulting tables. If the site cannot be accessed, ask the user for the chart's exported tables or clear screenshots. Do not silently switch to a self-calculated chart or invent missing placements.

When the user uploads chart screenshots, read [references/screenshot-intake.md](references/screenshot-intake.md). Inspect every original image, transcribe visible values into a structured snapshot, validate it with `scripts/validate_chart_snapshot.py`, and summarize recognized, ambiguous, and missing fields before interpretation. Never estimate an unreadable minute or aspect from the wheel alone.

For natal data, enable all available additional planets, asteroids, and calculated points. Preserve them in the data snapshot, but apply the weighting rules in [references/chart-data-and-validation.md](references/chart-data-and-validation.md).

For solar returns, lunar returns, and transits, do not enable every asteroid by default. Collect the main planets, angles, lunar nodes, relevant calculated points, houses, and all major aspects. Add an asteroid only when the natal analysis established it as unusually important or the user explicitly requests it.

## Validate before interpreting

Read [references/chart-data-and-validation.md](references/chart-data-and-validation.md). Check dates, clock time, time zone, daylight-saving setting, place identifiers, coordinates when visible, house system, return location, chart type, and return timestamp.

Never infer a missing table as if it had been read. State exactly which field is missing and which conclusions become unavailable or less certain.

When double-checking a forecast, compare the same birth data, location, time zone, chart type, house system, and timestamp. Use an astronomical ephemeris as an independent check of planetary timing, not as a hidden replacement for the requested chart.

Run `scripts/validate_session_data.py` on `chart-data.json` before interpretation. Recheck freshness whenever the user asks about “today,” “now,” or a new time range, changes location, or corrects birth data. A recent retrieval timestamp does not make data valid when the chart does not cover the requested moment or location.

## Apply house systems consistently

Use whole-sign houses for the classical astrology section of a natal reading. Use Placidus for the modern astrology section unless the user requests another system.

Use Placidus by default for transits, solar returns, lunar returns, and integrated forecasting. Do not split a forecast into separate classical and modern reports unless the user asks. Combine useful timing testimony into one forecast.

For minute-level birth-time rectification, prioritize the Ascendant, Midheaven, other angles, and time-sensitive quadrant cusps. Use whole-sign houses to check topics and rulers, not to claim minute-level precision while the rising sign remains unchanged.

## Produce the requested analysis

- For natal readings, read [references/natal-report.md](references/natal-report.md).
- For annual, monthly, daily, or custom-period forecasts, read [references/forecasting.md](references/forecasting.md).
- When writing a forecast report, also read [references/forecast-report-format.md](references/forecast-report-format.md) and use its five-module presentation unless the user requests another format.
- For recurring reports or reminders, read [references/automations.md](references/automations.md).
- For spreadsheet completeness checks or a new year's ephemeris, read [references/ephemeris.md](references/ephemeris.md).
- For a follow-up based on an existing report, read [references/follow-up-qa.md](references/follow-up-qa.md). Reuse valid structured data and reports; retrieve only missing, stale, or newly required charts.

When the user requests more than one of natal, annual, monthly, and daily analysis, create one separate report file for each requested type. Never merge the four deliverables into one summary. Use the user-facing bundle names and completion gates in [references/report-delivery.md](references/report-delivery.md). A chat summary is only a handoff; it does not replace the files.

Generate exactly the report types the user selected: one selected type means one file, two types mean two files, and so on. Do not generate unrequested reports merely to fill a four-file bundle. Treat a custom-period request such as “the next three months” as its own forecast file; keep multiple life domains for the same period in that file unless the user asks to split them.

Do not start interpretation until the selected report's own data gate passes. Every report must show its chart metadata, positions, houses/angles, major aspects, missing fields, and validation status before interpretation. A forecast must additionally show the relevant natal baseline and the cross-chart evidence it actually used. If a return or aspect table is missing, label that report incomplete and retrieve the missing data instead of omitting the section.

For a daily report, do not repeat standalone natal, annual-background, or monthly-background sections. Summarize those three layers concisely inside the multi-layer validation section, then show the day's transits and aspects in full. Always add a personal-condition section covering physical energy and pacing, psychological state, emotion and attention, and recovery suggestions; keep it non-diagnostic.

After delivering the requested files, briefly invite further questions and offer three to five tailored examples. Base the suggestions on the charts and topics already completed; do not claim that astrology can answer with certainty. Include at least one timing question, one domain-specific deep dive, and one practical decision question when relevant. See the follow-up rules in [references/report-delivery.md](references/report-delivery.md).

Bold the key conclusions in every generated report. At minimum, bold the main theme, relative strength/level, primary versus secondary topic, strongest and most cautious windows, principal condition, and final action recommendation. Do not bold entire paragraphs or raw data tables; emphasis must make the report easier to scan.

When generating or completing an ephemeris, use the bundled fetch, analysis, workbook, template-fill, and verification scripts described in the reference. Keep HTTPS verification enabled by default, preserve the JPL API signature and request URLs, stop on failed validation unless the user explicitly authorizes a diagnostic export, and never label a geometric eclipse candidate as a verified eclipse.

Always establish the natal baseline for the requested domain before interpreting forecast activations. Treat a transit or return as an activation of natal potential, not as proof that an unsupported outcome must occur.

For forecasts, distinguish:

- Activation strength: how strongly a topic is triggered.
- Opportunity: whether usable openings are present.
- Ease: how much friction or support accompanies the period.
- Durability: whether results are likely to persist.

For judgment calls, perform a weighted support-and-constraint audit. Let natal rulers, luminaries, angles, tight major aspects, return-chart structure, and exact slow-planet triggers carry more weight than quick lunar contacts, wide aspects, or isolated asteroids. High-weight evidence sets the direction; lower-weight evidence describes ease, timing, or expression. Do not decide by counting aspect totals.

Do not equate strong activation with good fortune. Compare the period with the person's own baseline and explain whether it is below, near, or above their usual level; do not imply that every user receives the same positive forecast.

## Write with calibrated certainty

Use clear, concise, specific sentences and fewer bullets in the actual reading. Connect every conclusion to its principal chart evidence, but avoid dumping raw placements without interpretation.

Label inference and uncertainty. Prefer “更容易出现”“倾向于”“条件具备时” over deterministic claims. Describe career ceiling, wealth level, partner quality, health themes, and timing as conditional potential rather than guaranteed rank, income, diagnosis, or event.

Do not present astrology as scientific proof or replace medical, legal, financial, or mental-health professionals. Keep sensitive questions optional and avoid requesting unnecessary identifying details.
