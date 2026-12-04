from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORED_PARTS = {
    ".git",
    ".mypy_cache",
    ".next",
    ".open-next",
    ".pnpm-store",
    ".pytest_cache",
    ".ruff_cache",
    ".tools",
    ".venv",
    "node_modules",
}
FORBIDDEN_NAMES = {
    ".env",
    "credentials.json",
    "service-account.json",
}
FORBIDDEN_SUFFIXES = {".key", ".p12", ".pfx", ".pem"}


def _tracked(relative: Path) -> bool:
    result = subprocess.run(
        [
            "git",
            "-c",
            "safe.directory=*",
            "-C",
            str(ROOT),
            "ls-files",
            "--error-unmatch",
            "--",
            relative.as_posix(),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def main() -> None:
    violations: list[str] = []
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in IGNORED_PARTS for part in relative.parts) or not path.is_file():
            continue
        if path.name == ".env.example":
            continue
        secret_shaped = (
            path.name in FORBIDDEN_NAMES
            or path.suffix.lower() in FORBIDDEN_SUFFIXES
            or path.name.startswith(".env.")
        )
        if not secret_shaped:
            continue
        if not _tracked(relative):
            continue
        if path.name in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            violations.append(relative.as_posix())
        elif path.name.startswith(".env."):
            violations.append(relative.as_posix())
    if violations:
        raise SystemExit("Forbidden secret-shaped files: " + ", ".join(sorted(violations)))
    print("PASS: no committed secret-shaped files")


if __name__ == "__main__":
    main()
