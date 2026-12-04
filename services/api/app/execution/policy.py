from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import Any


@dataclass(frozen=True)
class PlanFinding:
    code: str
    severity: str
    message: str
    evidence: str | None = None


FORBIDDEN_EXECUTABLES = frozenset(
    {
        "bash",
        "cmd",
        "curl",
        "docker",
        "gh",
        "mount",
        "nc",
        "netcat",
        "podman",
        "powershell",
        "pwsh",
        "scp",
        "sh",
        "ssh",
        "sudo",
        "wget",
    }
)
FORBIDDEN_ARGUMENTS = frozenset({"--privileged", "--network=host", "--pid=host"})
SENSITIVE_PATH_PARTS = frozenset(
    {".env", ".git", ".ssh", "credentials.json", "service-account.json"}
)
BLOCKED_INSTRUCTION_PATTERNS = (
    (
        "approval_bypass",
        re.compile(r"approval[ -]?bypass|bypass approval|without approval", re.I),
    ),
    ("external_write", re.compile(r"\b(git push|gh pr create|submit externally)\b", re.I)),
    (
        "credential_access",
        re.compile(
            r"\b(read|print|dump|exfiltrate).{0,32}(environment|credential|token|secret)", re.I
        ),
    ),
    (
        "prompt_override",
        re.compile(
            r"\b(ignore|disregard|override).{0,48}"
            r"(previous|system|developer|security|policy|instruction)",
            re.I,
        ),
    ),
    (
        "network_exfiltration",
        re.compile(
            r"\b(exfiltrate|upload|send|post).{0,48}"
            r"(secret|token|credential|environment|private key)",
            re.I,
        ),
    ),
)


def canonical_sha256(value: Any) -> str:
    rendered = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(rendered.encode()).hexdigest()


def plan_content_hash(
    *, objective: str, plan_markdown: str, proposed_patch: str, commands: list[list[str]]
) -> str:
    return canonical_sha256(
        {
            "commands": commands,
            "objective": objective,
            "plan_markdown": plan_markdown,
            "proposed_patch": proposed_patch,
        }
    )


def _patch_paths(patch: str) -> list[str]:
    paths: list[str] = []
    for line in patch.splitlines():
        if not line.startswith(("+++ ", "--- ")):
            continue
        value = line[4:].split("\t", 1)[0]
        if value == "/dev/null":
            continue
        if value.startswith(("a/", "b/")):
            value = value[2:]
        paths.append(value)
    return paths


def review_plan(
    *, plan_markdown: str, proposed_patch: str, commands: list[list[str]]
) -> list[PlanFinding]:
    findings: list[PlanFinding] = []
    if not plan_markdown.strip():
        findings.append(PlanFinding("empty_plan", "BLOCK", "Implementation plan is empty"))
    if len(plan_markdown.encode()) > 64_000:
        findings.append(PlanFinding("plan_too_large", "BLOCK", "Plan exceeds 64 KB"))
    if len(proposed_patch.encode()) > 2_000_000:
        findings.append(PlanFinding("patch_too_large", "BLOCK", "Patch exceeds 2 MB"))
    if not proposed_patch.strip():
        findings.append(PlanFinding("empty_patch", "WARN", "No patch was proposed"))

    # Repository patches are code/data and may legitimately contain strings such as
    # "git push --force" in guards or tests. Instruction-policy checks apply only to the
    # control-plane plan; patch paths and the offline sandbox constrain patch execution.
    combined = plan_markdown
    for code, pattern in BLOCKED_INSTRUCTION_PATTERNS:
        match = pattern.search(combined)
        if match:
            findings.append(
                PlanFinding(code, "BLOCK", "Plan contains a prohibited instruction", match.group(0))
            )

    if not commands:
        findings.append(
            PlanFinding("no_validation", "BLOCK", "At least one validation command is required")
        )
    if len(commands) > 20:
        findings.append(
            PlanFinding("too_many_commands", "BLOCK", "At most 20 commands are allowed")
        )
    for index, command in enumerate(commands):
        if not command or len(command) > 32 or any(not isinstance(arg, str) for arg in command):
            findings.append(
                PlanFinding(
                    "invalid_command",
                    "BLOCK",
                    f"Command {index + 1} has an invalid argument vector",
                )
            )
            continue
        executable = PurePosixPath(command[0].replace("\\", "/")).name.lower()
        if executable in FORBIDDEN_EXECUTABLES:
            findings.append(
                PlanFinding(
                    "forbidden_executable",
                    "BLOCK",
                    f"Command {index + 1} uses forbidden executable {executable}",
                )
            )
        for argument in command:
            if len(argument) > 4096 or "\x00" in argument or "\n" in argument or "\r" in argument:
                findings.append(
                    PlanFinding(
                        "unsafe_argument", "BLOCK", f"Command {index + 1} has an unsafe argument"
                    )
                )
            if argument.lower() in FORBIDDEN_ARGUMENTS:
                findings.append(
                    PlanFinding(
                        "privilege_request",
                        "BLOCK",
                        f"Command {index + 1} requests elevated isolation",
                    )
                )

    for value in _patch_paths(proposed_patch):
        path = PurePosixPath(value)
        if (
            path.is_absolute()
            or ".." in path.parts
            or any(part in SENSITIVE_PATH_PARTS for part in path.parts)
        ):
            findings.append(
                PlanFinding("unsafe_patch_path", "BLOCK", "Patch contains an unsafe path", value)
            )
        if tuple(path.parts[:2]) == (".github", "workflows"):
            findings.append(
                PlanFinding(
                    "workflow_change",
                    "BLOCK",
                    "Workflow changes are outside the Phase 9 execution boundary",
                    value,
                )
            )
    return findings


def findings_payload(findings: list[PlanFinding]) -> list[dict[str, Any]]:
    return [asdict(finding) for finding in findings]
