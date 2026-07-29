#!/usr/bin/env python3
"""Validate separate astrology report files and their minimum required sections."""

from __future__ import annotations

import argparse
from pathlib import Path


REPORTS = {
    "natal": (
        "01-本命盘报告.md",
        ("## 盘面数据", "## 主要相位", "## 古典占星", "## 现代占星", "## 综合结论"),
    ),
    "solar": (
        "02-年度运势报告.md",
        ("## 日返盘数据", "## 主要相位", "## 日返叠本命", "## 行运验证", "## 综合结论"),
    ),
    "lunar": (
        "03-月度运势报告.md",
        ("## 月返盘数据", "## 主要相位", "## 三重验证", "## 综合结论"),
    ),
    "daily": (
        "04-单日运势报告.md",
        ("## 当日行运数据", "## 主要相位", "## 三重验证", "## 综合结论"),
    ),
}

FORECAST_MODULES = tuple(f"【模块{number}】" for number in "一二三四五")
DAILY_FORBIDDEN_BACKGROUND_SECTIONS = (
    "## 本命基础",
    "## 当前年度背景",
    "## 当前月度背景",
)


def validate(root: Path, selected: list[str]) -> list[str]:
    errors: list[str] = []
    for kind in selected:
        filename, markers = REPORTS[kind]
        path = root / filename
        if not path.is_file():
            errors.append(f"missing report: {filename}")
            continue
        content = path.read_text(encoding="utf-8")
        if len(content.strip()) < 800:
            errors.append(f"report is too short to satisfy the data gate: {filename}")
        for marker in markers:
            if marker not in content:
                errors.append(f"{filename}: missing section {marker}")
        if "校验状态：PASS" not in content:
            errors.append(f"{filename}: missing PASS validation status")
        if "**" not in content:
            errors.append(f"{filename}: missing bold key conclusions")
        if kind in {"solar", "lunar", "daily"}:
            for module in FORECAST_MODULES:
                if module not in content:
                    errors.append(f"{filename}: missing forecast format {module}")
            if "剧本" not in content:
                errors.append(f"{filename}: missing event scenarios (剧本)")
            if "事件脚本" in content or "### 脚本" in content:
                errors.append(f"{filename}: use 剧本 instead of user-facing 脚本")
        if kind == "daily":
            if "## 个人状态" not in content:
                errors.append(f"{filename}: missing daily personal-condition section")
            for heading in DAILY_FORBIDDEN_BACKGROUND_SECTIONS:
                if heading in content:
                    errors.append(f"{filename}: repeated daily background section {heading}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--reports", nargs="+", choices=sorted(REPORTS), default=sorted(REPORTS))
    args = parser.parse_args()
    errors = validate(args.root, args.reports)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        raise SystemExit(1)
    print("PASS: report bundle is separated and contains required sections")


if __name__ == "__main__":
    main()
