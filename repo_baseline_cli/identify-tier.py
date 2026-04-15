#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


DOC_PATTERNS = [
    "readme",
    "contributing",
    "changelog",
    "license",
    "code_of_conduct",
    "community",
    "governance",
]


def run_git(repo_path: Path, *args: str) -> str:
    """Execute a git command in repo_path and return stdout."""
    cmd = ["git", "-C", str(repo_path), *args]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git command failed")
    return result.stdout.strip()


def is_git_repo(repo_path: Path) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def get_repo_metrics(repo_path: Path) -> dict:
    """Gather local repository metrics used to determine maturity tier."""
    commit_count_out = run_git(repo_path, "rev-list", "--count", "HEAD")
    total_commits = int(commit_count_out) if commit_count_out else 0

    if total_commits > 0:
        oldest_ts = int(run_git(repo_path, "log", "--reverse", "--format=%ct", "-n", "1", "HEAD"))
        newest_ts = int(run_git(repo_path, "log", "--format=%ct", "-n", "1", "HEAD"))
        history_days = max(0, (newest_ts - oldest_ts) // 86400)
        history_months = round(history_days / 30, 2)
    else:
        history_months = 0

    email_lines = run_git(repo_path, "log", "--format=%ae").splitlines()
    author_emails = sorted({line.strip().lower() for line in email_lines if line.strip()})
    total_authors = len(author_emails)

    email_domains = sorted(
        {
            match.group(1)
            for email in author_emails
            for match in [re.search(r"@([\w.\-]+)$", email)]
            if match
        }
    )

    # Local git does not expose all PRs directly. We use merged PR commit messages
    # as a conservative local proxy.
    pr_merge_lines = run_git(repo_path, "log", "--merges", "--format=%s").splitlines()
    total_prs = sum(1 for line in pr_merge_lines if re.search(r"merge pull request|\(#\d+\)", line, re.IGNORECASE))

    doc_files = []
    for item in repo_path.iterdir():
        if not item.is_file():
            continue
        name_lower = item.name.lower()
        if any(pattern in name_lower for pattern in DOC_PATTERNS):
            doc_files.append(item.name)

    metrics = {
        "repo_path": str(repo_path.resolve()),
        "total_commits": total_commits,
        "total_authors": total_authors,
        "author_emails": author_emails,
        "email_domains": email_domains,
        "unique_domains_count": len(email_domains),
        "history_months": history_months,
        "total_prs": total_prs,
        "total_docs": len(doc_files),
        "doc_files": sorted(doc_files),
    }

    return metrics


def determine_tier(metrics: dict) -> int:
    """
    Determine the proxy maturity model tier based on collected metrics.

    :param metrics: Dictionary of repository metrics
    :return: Maturity model tier as an integer
    """
    commits       = metrics["total_commits"]
    authors       = metrics["total_authors"]
    domains       = metrics["unique_domains_count"]
    months        = metrics["history_months"]
    prs           = metrics["total_prs"]
    docs          = metrics["total_docs"]

    # Tier 4
    if (domains > 1 and authors > 3
            and commits >= 200
            and prs >= 100
            and months >= 12):
        return 4

    # Tier 3
    if (authors > 2
            and domains >= 1
            and commits >= 100
            and months >= 6):
        return 3

    # Tier 2
    if (authors > 2
            and domains == 1
            and commits > 10
            and months >= 3):
        return 2

    # Tier 1
    if (authors >= 1
            and (commits < 10 or months < 1)
            and docs <= 1):
        return 1

    # Tier 0
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Determine maturity model tier for a local git repository."
    )
    parser.add_argument(
        "--path",
        default=".",
        help="Path to the repository root directory (default: current directory)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output JSON with metrics and tier",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print human-readable metrics before the tier",
    )
    args = parser.parse_args()

    repo_path = Path(args.path).resolve()
    if not repo_path.exists() or not repo_path.is_dir():
        print(f"Error: path does not exist or is not a directory: {repo_path}", file=sys.stderr)
        sys.exit(2)

    if not is_git_repo(repo_path):
        print(f"Error: not a git repository: {repo_path}", file=sys.stderr)
        sys.exit(2)

    try:
        metrics = get_repo_metrics(repo_path)
    except RuntimeError as err:
        print(f"Error collecting repository metrics: {err}", file=sys.stderr)
        sys.exit(1)

    tier = determine_tier(metrics)

    if args.json:
        print(json.dumps({"tier": tier, "metrics": metrics}, indent=2, sort_keys=True))
    elif args.verbose:
        print(f"Repository: {metrics['repo_path']}")
        for key, value in metrics.items():
            if key == "repo_path":
                continue
            print(f"{key}: {value}")
        print(f"tier: {tier}")
    else:
        # Default output is only the numeric tier for scripting.
        print(tier)