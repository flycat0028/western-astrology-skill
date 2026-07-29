#!/usr/bin/env python3
"""Create a clean, cross-platform GitHub upload folder and ZIP release."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path


ROOT_FILES = ("README.md", ".gitignore", "LICENSE", "CHANGELOG.md")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    upload = root / "github-upload"
    staging = upload / "western-astrology-skill"
    zip_path = upload / "western-astrology-skill.zip"
    if staging.parent != upload or zip_path.parent != upload:
        raise RuntimeError("release targets escaped github-upload")
    upload.mkdir(parents=True, exist_ok=True)
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    for name in ROOT_FILES:
        shutil.copy2(root / name, staging / name)
    shutil.copytree(root / "analyze-western-astrology", staging / "analyze-western-astrology",
                    ignore=shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc", "*.xlsx.inspect.ndjson"))
    workflow = root / ".github"
    if workflow.exists():
        shutil.copytree(workflow, staging / ".github")
    shutil.copytree(root / "tools", staging / "tools", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    if zip_path.exists():
        zip_path.unlink()
    files = sorted(path for path in staging.rglob("*") if path.is_file())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            relative = path.relative_to(staging.parent).as_posix()
            archive.write(path, relative)

    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        if any("\\" in name for name in names):
            raise RuntimeError("ZIP contains a non-portable backslash entry")
        if len(names) != len(files):
            raise RuntimeError("ZIP file count mismatch")
    source_skill = root / "analyze-western-astrology"
    for source in (path for path in source_skill.rglob("*") if path.is_file() and "node_modules" not in path.parts and "__pycache__" not in path.parts):
        target = staging / source.relative_to(root)
        if not target.exists() or digest(source) != digest(target):
            raise RuntimeError(f"staging mismatch: {source}")
    print(f"folder={staging}")
    print(f"zip={zip_path}")
    print(f"files={len(files)}")


if __name__ == "__main__":
    main()
