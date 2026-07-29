# Changelog

## 1.4.0 - 2026-07-29

- Added a session-level `chart-data.json` contract with field provenance, validity windows, conflict records, and deterministic downgrade rules.
- Separated user experiences and feedback into an optional `user-context.md` so they cannot overwrite chart facts.
- Added follow-up Q&A routing, target-date freshness checks, and reuse of existing reports without unnecessary full reruns.
- Added weighted support-and-constraint auditing and a session-data validator with regression tests.

## 1.3.2 - 2026-07-29

- Renamed user-facing forecast “scripts” to event “scenarios” (`剧本`).
- Removed repeated standalone natal, annual, and monthly background sections from daily reports; they are now summarized in multi-layer validation.
- Added a required daily personal-condition section covering physical energy, psychological state, emotion/attention, and recovery guidance without diagnosis.

## 1.3.1 - 2026-07-29

- Added a five-module forecast presentation format based on a user-provided structural reference.
- Required orb-sorted aspects, domain strength ratings, energy maps, practical actions, and calibrated event scripts.
- Added validation for all five forecast modules without copying reference-chart data or methods.

## 1.3.0 - 2026-07-29

- Changed onboarding to user-facing natal, annual, monthly, daily, and custom-period services without asking users to choose return-chart techniques.
- Fixed evidence stacks: annual uses natal + solar return + transits; monthly and daily also use the active lunar return.
- Renamed annual and monthly deliverables to user-facing filenames.
- Required bold emphasis for key conclusions and added validation coverage.

## 1.2.1 - 2026-07-29

- Changed report delivery to exactly match the report types selected by the user.
- Added standalone custom-period and topic report guidance.
- Added tailored post-report follow-up prompts for timing, domain deep dives, and practical decisions.
- Added a test confirming that unselected report files are not required.

## 1.2.0 - 2026-07-29

- Enforced separate natal, solar-return, lunar-return, and daily report files.
- Added per-report data gates covering positions, houses/angles, major aspects, missing fields, and validation status.
- Added cross-birthday solar-return handling and next-lunar-return period validation.
- Expanded the natal depth requirements and added `validate_report_bundle.py` with tests.

## 1.1.0 - 2026-07-29

- 增加多截图星盘数据读取、置信度记录和结构化校验。
- 扩展星历完整性检查，并默认在校验失败时停止输出。
- 增加保留用户工作簿格式的模板字段映射模式。
- 增加标准库回归测试、跨平台发布检查和MIT许可证。

## 1.0.0 - 2026-07-28

- 初始公开版本：本命、返照、行运、生时校正、年度星历和定时报告流程。
