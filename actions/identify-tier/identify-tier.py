#!/usr/bin/env python3

from github import Github
from datetime import datetime, timezone
import argparse
import re

def get_repo_metrics(repo_full_name: str, github_token: str) -> dict:
    """
    Gather metrics for a GitHub repository to determine
    its proxy maturity model tier.

    :param repo_full_name: Full name of the repository (e.g., "CMSgov/my-repo")
    :param github_token: GitHub Personal Access Token
    :return: dict of metrics
    """
    g = Github(github_token)
    repo = g.get_repo(repo_full_name)

    # Retrieve commits
    commits = list(repo.get_commits())
    total_commits = len(commits)

    # Calculate history length
    if total_commits > 0:
        oldest_commit_date = commits[-1].commit.author.date.replace(tzinfo=timezone.utc)
        newest_commit_date = commits[0].commit.author.date.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        history_days = (now - oldest_commit_date).days
        history_months = history_days / 30
    else:
        history_months = 0

    # Retrieve unique author emails and domains
    author_emails = set()
    for commit in commits:
        if commit.commit.author and commit.commit.author.email:
            author_emails.add(commit.commit.author.email.lower())

    total_authors = len(author_emails)

    email_domains = set()
    for email in author_emails:
        match = re.search(r"@([\w.\-]+)$", email)
        if match:
            email_domains.add(match.group(1))

    # Retrieve total PRs
    pulls = list(repo.get_pulls(state="all"))
    total_prs = len(pulls)

    # Check for documentation files
    doc_files = []
    doc_patterns = ["readme", "contributing", "changelog", "license",
                    "code_of_conduct", "community", "governance"]
    try:
        contents = repo.get_contents("")
        for content in contents:
            name_lower = content.name.lower()
            if any(p in name_lower for p in doc_patterns):
                doc_files.append(content.name)
    except Exception:
        pass

    total_docs = len(doc_files)

    # Compile all metrics into a dictionary
    metrics = {
        "repo": repo_full_name,
        "total_commits": total_commits,
        "total_authors": total_authors,
        "author_emails": list(author_emails),
        "email_domains": list(email_domains),
        "unique_domains_count": len(email_domains),
        "history_months": round(history_months, 2),
        "total_prs": total_prs,
        "total_docs": total_docs,
        "doc_files": doc_files,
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

    # Tier 0 (default / fallback)
    return 0


# ── Example Usage ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--token", required=True, help="GitHub token")
    parser.add_argument("--repo", required=True, help="Repository full name")
    args = parser.parse_args()

    token    = args.token
    repo_name = args.repo

    metrics = get_repo_metrics(repo_name, token)
    tier    = determine_tier(metrics)

    print(f"\n📊 Metrics for {repo_name}:")
    for k, v in metrics.items():
        print(f"  {k}: {v}")

    print(f"\n🏷️  Determined Tier: {tier}")