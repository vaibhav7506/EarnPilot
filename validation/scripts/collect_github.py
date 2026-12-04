#!/usr/bin/env python3
"""Collect a conservative snapshot of public GitHub issues labelled `bounty`."""
from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HEADERS = """record_id collected_at last_verified_at platform source_type organization repository issue_number issue_title opportunity_url reward_amount reward_currency reward_inr_estimate reward_evidence_url technology_stack required_skills deadline status already_claimed assigned_to existing_pr_count existing_pr_urls issue_created_at issue_updated_at task_clarity_1_to_5 skill_match_1_to_5 competition_1_to_5 estimated_hours_low estimated_hours_likely estimated_hours_high maintainer_last_active_at maintainer_responsiveness_1_to_5 payment_confidence_1_to_5 platform_eligibility_verified payout_method would_attempt rejection_reason attempt_started_at attempt_url actual_outcome actual_payout_original_currency actual_payout_inr human_hours notes""".split()

USD = re.compile(r"\$\s*([0-9][0-9,]*(?:\.\d{1,2})?)")
TOKEN = re.compile(r"(?i)^\[(?:bounty\s*:\s*)?([0-9][0-9,]*(?:\.\d+)?)\s+(USDC|MRG|RTC)\]")
SKILLS = {
    "python": "Python", "typescript": "TypeScript", "javascript": "JavaScript",
    "react": "React", "rust": "Rust", "golang": "Go", " go ": "Go",
    "solidity": "Solidity", "java": "Java", "kotlin": "Kotlin",
    "docker": "Docker", "kubernetes": "Kubernetes", "css": "CSS",
    "documentation": "Documentation", "docs": "Documentation", "test": "Testing",
}

def api_get(url: str) -> dict:
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "EarnPilot-Phase1-Validation",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

def inferred_skills(text: str) -> str:
    lower = f" {text.lower()} "
    return ";".join(sorted({label for token, label in SKILLS.items() if token in lower})) or "unknown"

def reward(item: dict) -> tuple[str, str, str]:
    text = f"{item.get('title') or ''}\n{item.get('body') or ''}"
    match = USD.search(text)
    if match:
        return match.group(1).replace(",", ""), "USD", item["html_url"]
    match = TOKEN.search(item.get("title") or "")
    if match:
        return match.group(1).replace(",", ""), match.group(2).upper(), item["html_url"]
    return "unknown", "unknown", "unknown"

def row(item: dict, timestamp: str, index: int) -> dict:
    repo = item["repository_url"].split("/repos/", 1)[1]
    organization, repository = repo.split("/", 1)
    assignees = [a["login"] for a in item.get("assignees") or []]
    amount, currency, reward_url = reward(item)
    body = item.get("body") or ""
    clarity = "unknown"
    if len(body.strip()) >= 800:
        clarity = "4"
    elif len(body.strip()) >= 300:
        clarity = "3"
    elif len(body.strip()) >= 80:
        clarity = "2"
    elif body.strip():
        clarity = "1"
    values = {h: "unknown" for h in HEADERS}
    values.update({
        "record_id": f"github-{organization}-{repository}-{item['number']}",
        "collected_at": timestamp,
        "last_verified_at": timestamp,
        "platform": "GitHub",
        "source_type": "github_labelled_issue",
        "organization": organization,
        "repository": repository,
        "issue_number": str(item["number"]),
        "issue_title": item["title"],
        "opportunity_url": item["html_url"],
        "reward_amount": amount,
        "reward_currency": currency,
        "reward_evidence_url": reward_url,
        "technology_stack": inferred_skills(item["title"] + "\n" + body),
        "required_skills": inferred_skills(item["title"] + "\n" + body),
        "status": item["state"],
        "already_claimed": "true" if assignees else "unverified",
        "assigned_to": ";".join(assignees) or "unknown",
        "issue_created_at": item["created_at"],
        "issue_updated_at": item["updated_at"],
        "task_clarity_1_to_5": clarity,
        "platform_eligibility_verified": "unverified",
        "would_attempt": "unknown",
        "actual_outcome": "unknown",
        "notes": "Public API snapshot; bounty label alone does not prove availability or payment.",
    })
    return values

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--output", type=Path, default=Path(__file__).parents[1] / "opportunities.csv")
    parser.add_argument("--evidence", type=Path, default=Path(__file__).parents[1] / "evidence" / "github-search.json")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    query = urllib.parse.quote("is:issue is:open label:bounty")
    url = f"https://api.github.com/search/issues?q={query}&sort=updated&order=desc&per_page={args.limit}"
    payload = api_get(url)
    items = payload.get("items", [])
    if len(items) < args.limit:
        raise SystemExit(f"GitHub returned only {len(items)} items; requested {args.limit}")
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps({"query_url": url, "retrieved_at": timestamp, "response": payload}, indent=2), encoding="utf-8")
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADERS)
        writer.writeheader()
        writer.writerows(row(item, timestamp, i) for i, item in enumerate(items, 1))
    print(f"Wrote {len(items)} unique public issues to {args.output}")
    print(f"Evidence snapshot: {args.evidence}")

if __name__ == "__main__":
    main()
