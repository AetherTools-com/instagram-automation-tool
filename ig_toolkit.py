#!/usr/bin/env python3
"""Aether Content Toolkit: local editorial checks for Instagram content."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any

VERSION = "1.0.0"
FIELDS = ("scheduled_at", "format", "caption", "media", "alt_text")
FORMATS = {"photo", "reel", "story"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".mov"}
HASHTAG = re.compile(r"(?<![\w#])#(\w+)", re.UNICODE)


def positive_int(value: str) -> int:
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return result


def caption_stats(text: str, max_chars: int = 2200, max_tags: int = 5) -> dict[str, Any]:
    tags = [match.group(1).casefold() for match in HASHTAG.finditer(text)]
    duplicates = sorted(tag for tag, count in Counter(tags).items() if count > 1)
    warnings = []
    if not text.strip():
        warnings.append("empty_caption")
    if len(text) > max_chars:
        warnings.append("caption_over_budget")
    if len(tags) > max_tags:
        warnings.append("hashtag_over_budget")
    if duplicates:
        warnings.append("duplicate_hashtags")
    return {
        "characters": len(text),
        "lines": len(text.splitlines()),
        "hashtags": len(tags),
        "unique_hashtags": len(set(tags)),
        "warnings": warnings,
    }


def parse_schedule(value: str) -> datetime:
    # Explicit offsets prevent ambiguous local times and DST guesses.
    if "T" not in value:
        raise ValueError("use ISO 8601 date and time with a UTC offset")
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.tzinfo is None or when.utcoffset() is None:
        raise ValueError("include a UTC offset or Z")
    return when.astimezone(timezone.utc)


def media_path(root: Path, value: str) -> Path:
    # Treat CSV paths as portable paths. Reject absolute paths on either OS,
    # including Windows drive-relative forms, and traversal outside the root.
    if not value or Path(value).is_absolute() or PureWindowsPath(value).anchor:
        raise ValueError("media path must be relative")
    relative = Path(value.replace("\\", "/"))
    if ".." in relative.parts:
        raise ValueError("media path must not contain '..'")
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ValueError("media path leaves the selected root")
    return candidate


def inspect_plan(path: Path, max_chars: int = 2200, max_tags: int = 5,
                 media_dir: Path | None = None) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    seen_times: set[datetime] = set()
    seen_captions: set[str] = set()
    count = 0

    def add(row: int, code: str, severity: str = "warning") -> None:
        issues.append({"row": row, "code": code, "severity": severity})

    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames or []
        if not set(FIELDS).issubset(headers) or len(headers) != len(set(headers)):
            raise ValueError("CSV must have unique columns: " + ", ".join(FIELDS))
        for number, row in enumerate(reader, 2):
            count += 1
            if None in row or any(row.get(field) is None for field in FIELDS):
                add(number, "malformed_row", "error")
                continue
            fmt = row["format"].strip().lower()
            caption = row["caption"]
            media = row["media"].strip()
            alt = row["alt_text"].strip()
            try:
                when = parse_schedule(row["scheduled_at"].strip())
                if when in seen_times:
                    add(number, "duplicate_schedule")
                seen_times.add(when)
            except ValueError:
                add(number, "invalid_schedule", "error")
            if fmt not in FORMATS:
                add(number, "unknown_format", "error")
            for warning in caption_stats(caption, max_chars, max_tags)["warnings"]:
                add(number, warning)
            normalized = " ".join(caption.casefold().split())
            if normalized:
                if normalized in seen_captions:
                    add(number, "duplicate_caption")
                seen_captions.add(normalized)
            if fmt == "photo" and not alt:
                add(number, "missing_alt_text")
            if not media:
                add(number, "missing_media", "error")
                continue
            suffix = Path(media).suffix.lower()
            allowed = (IMAGE_SUFFIXES if fmt == "photo" else
                       VIDEO_SUFFIXES if fmt == "reel" else
                       IMAGE_SUFFIXES | VIDEO_SUFFIXES)
            if fmt in FORMATS and suffix not in allowed:
                add(number, "unexpected_media_extension", "error")
            try:
                candidate = media_path(media_dir or path.parent, media)
                if media_dir is not None and not candidate.is_file():
                    add(number, "media_not_found", "error")
            except (OSError, ValueError):
                add(number, "invalid_media_path", "error")

    return {
        "rows": count,
        "errors": sum(item["severity"] == "error" for item in issues),
        "warnings": sum(item["severity"] == "warning" for item in issues),
        "issues": issues,
    }


def output(result: dict[str, Any], json_mode: bool) -> None:
    if json_mode:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    elif "rows" in result:
        print(f"Checked {result['rows']} row(s): {result['errors']} error(s), "
              f"{result['warnings']} warning(s).")
        for issue in result["issues"]:
            print(f"  row {issue['row']} | {issue['severity'].upper()} | {issue['code']}")
    else:
        print(f"{result['characters']} characters | {result['lines']} lines | "
              f"{result['hashtags']} hashtags ({result['unique_hashtags']} unique)")
        for warning in result["warnings"]:
            print(f"  WARNING | {warning}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Aether Content Toolkit — offline editorial checks; no login or network requests.")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create an empty content calendar template")
    init.add_argument("calendar", type=Path)
    caption = commands.add_parser("caption", help="inspect a caption")
    source = caption.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--file", type=Path)
    check = commands.add_parser("check", help="validate a content calendar CSV")
    check.add_argument("calendar", type=Path)
    check.add_argument("--media-dir", type=Path, help="optionally check local file existence")
    for command in (caption, check):
        command.add_argument("--max-chars", type=positive_int, default=2200)
        command.add_argument("--max-tags", type=positive_int, default=5)
        command.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            with args.calendar.open("x", encoding="utf-8", newline="") as stream:
                csv.writer(stream).writerow(FIELDS)
            print("Created calendar template.")
            return 0
        if args.command == "caption":
            text = args.text if args.text is not None else args.file.read_text(encoding="utf-8-sig")
            output(caption_stats(text, args.max_chars, args.max_tags), args.json)
            return 0
        if args.media_dir is not None and not args.media_dir.is_dir():
            raise ValueError("media root must be an existing directory")
        result = inspect_plan(args.calendar, args.max_chars, args.max_tags, args.media_dir)
        output(result, args.json)
        return 1 if result["errors"] else 0
    except (OSError, ValueError, csv.Error, UnicodeError) as exc:
        # Keep report output free of caption contents and local file paths.
        print(f"Could not complete the command ({type(exc).__name__}). Check the input and --help.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
