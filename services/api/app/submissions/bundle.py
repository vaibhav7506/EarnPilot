from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass

from app.core.errors import ConflictError


@dataclass(frozen=True)
class FilePatch:
    old_path: str | None
    new_path: str | None
    hunks: tuple[tuple[str, ...], ...]


def read_review_bundle(content: bytes) -> tuple[list[FilePatch], str, dict[str, object]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())
            required = {"changes.diff", "pr-draft.md", "manifest.json"}
            if not required.issubset(names):
                raise ConflictError(
                    "artifact_incomplete", "review artifact lacks submission evidence"
                )
            diff = archive.read("changes.diff").decode("utf-8")
            draft = archive.read("pr-draft.md").decode("utf-8")
            manifest = json.loads(archive.read("manifest.json"))
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ConflictError("artifact_invalid", "review artifact is not a valid bundle") from exc
    return parse_unified_diff(diff), draft, manifest


def parse_unified_diff(value: str) -> list[FilePatch]:
    lines = value.splitlines(keepends=True)
    patches: list[FilePatch] = []
    index = 0
    while index < len(lines):
        if not lines[index].startswith("diff --git "):
            index += 1
            continue
        index += 1
        old_path: str | None = None
        new_path: str | None = None
        while index < len(lines) and not lines[index].startswith("@@ "):
            line = lines[index].rstrip("\r\n")
            if line.startswith("--- "):
                old_path = _path(line[4:])
            elif line.startswith("+++ "):
                new_path = _path(line[4:])
            elif line.startswith("Binary files") or line.startswith("GIT binary patch"):
                raise ConflictError(
                    "binary_patch_unsupported", "binary changes require manual submission"
                )
            if index + 1 < len(lines) and lines[index + 1].startswith("diff --git "):
                break
            index += 1
        hunks: list[tuple[str, ...]] = []
        while index < len(lines) and lines[index].startswith("@@ "):
            hunk = [lines[index]]
            index += 1
            while index < len(lines) and not lines[index].startswith(("@@ ", "diff --git ")):
                hunk.append(lines[index])
                index += 1
            hunks.append(tuple(hunk))
        if old_path is None and new_path is None:
            raise ConflictError("patch_paths_missing", "artifact patch has no file paths")
        patches.append(FilePatch(old_path, new_path, tuple(hunks)))
    if not patches:
        raise ConflictError("patch_empty", "artifact contains no reviewable patch")
    return patches


def apply_patch(original: bytes, patch: FilePatch) -> bytes:
    if patch.new_path is None:
        return b""
    try:
        source = original.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError as exc:
        raise ConflictError("non_text_patch", "non-text changes require manual submission") from exc
    result: list[str] = []
    cursor = 0
    for hunk in patch.hunks:
        match = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", hunk[0])
        if match is None:
            raise ConflictError("patch_hunk_invalid", "artifact patch hunk is invalid")
        start = max(0, int(match.group(1)) - 1)
        result.extend(source[cursor:start])
        cursor = start
        for raw in hunk[1:]:
            if raw.startswith("\\ No newline"):
                continue
            marker, text = raw[0], raw[1:]
            if marker in {" ", "-"}:
                if cursor >= len(source) or source[cursor].rstrip("\r\n") != text.rstrip("\r\n"):
                    raise ConflictError(
                        "patch_context_mismatch", "base commit no longer matches artifact"
                    )
                if marker == " ":
                    result.append(source[cursor])
                cursor += 1
            elif marker == "+":
                result.append(text)
            else:
                raise ConflictError("patch_line_invalid", "artifact patch contains an invalid line")
    result.extend(source[cursor:])
    return "".join(result).encode()


def _path(value: str) -> str | None:
    value = value.split("\t", 1)[0]
    if value == "/dev/null":
        return None
    if value.startswith(("a/", "b/")):
        value = value[2:]
    if not value or value.startswith("/") or ".." in value.split("/") or "\\" in value:
        raise ConflictError("unsafe_artifact_path", "artifact contains an unsafe path")
    return value
