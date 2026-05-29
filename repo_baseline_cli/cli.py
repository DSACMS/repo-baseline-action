import subprocess
import click
import re
import requests
from pathlib import Path
from typing import Optional
from urllib.request import urlopen

from repo_baseline_cli.metrics import get_repo_metrics, determine_tier


FILE_SOURCES = {
    "LICENSE": "https://raw.githubusercontent.com/DSACMS/repo-scaffolder/main/tier0/%7B%7Bcookiecutter.project_slug%7D%7D/LICENSE",
    "SECURITY.md": "https://raw.githubusercontent.com/DSACMS/repo-scaffolder/main/tier1/%7B%7Bcookiecutter.project_slug%7D%7D/SECURITY.md",
    "COMMUNITY.md": "https://raw.githubusercontent.com/DSACMS/repo-scaffolder/main/tier0/%7B%7Bcookiecutter.project_slug%7D%7D/COMMUNITY.md",
    "README.md": "https://raw.githubusercontent.com/DSACMS/repo-scaffolder/main/tier0/%7B%7Bcookiecutter.project_slug%7D%7D/README.md",
}

def run_cmd(repo_path: Path, *args: str) -> str:
    result = subprocess.run(
        [*args],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip() or "command failed"
        raise RuntimeError(f"{' '.join(args)}: {stderr}")
    return result.stdout.strip()

def ensure_git_repo(repo_path: Path) -> None:
    run_cmd(repo_path, "git", "rev-parse", "--is-inside-work-tree")

def download_file(url: str, destination: Path) -> None:
    with urlopen(url) as response:
        content = response.read()
    destination.write_bytes(content)

class RepoBaselineGenerator:
    def __init__(self, repo_path: Path, token: Optional[str] = None):
        """A class to manage the baseline setup of a repository, including adding required files and creating pull requests."""
        self.repo_path = Path(repo_path).resolve(strict=False)
        self.token = token
    
    def add_files(self) -> None:
        """Download tier0 files, add them to the repo, and create a PR."""
        repo_path = self.repo_path

        # TODO: Make these parameters configurable via CLI options
        branch = "chore/add-tier0-required-files-test-3"
        base = "main"
        commit_message = "Add tier0 required files"
        pr_title = "Add tier0 required files"
        pr_body = "Adds LICENSE and COMMUNITY.md from DSACMS/repo-scaffolder tier0 template."
        create_pr = True
        push = True
        force = True
        dry_run = False

        # Check if the directory is a git repository
        try:
            ensure_git_repo(repo_path)
        except RuntimeError as err:
            click.secho(f"Not a git repository: {repo_path}\n{err}", fg="red")
            raise SystemExit(1)

        click.echo(f"Repository: {repo_path}")
        click.echo(f"Target branch: {branch}")

        # Download files and stage them for commit  
        for file_name, source_url in FILE_SOURCES.items():
            destination = repo_path / file_name
            if destination.exists() and not force:
                click.secho(f"Skipping existing file (use --force to overwrite): {file_name}", fg="yellow")
                continue

            click.echo(f"Downloading {file_name}...")
            if not dry_run:
                try:
                    download_file(source_url, destination)
                except Exception as err:
                    click.secho(f"Failed to download {file_name}: {err}", fg="red")
                    raise SystemExit(1)

        if dry_run:
            click.secho("Dry run complete. No files were changed.", fg="yellow")
            return
        
        # Commit and push changes
        try:
            run_cmd(repo_path, "git", "switch", "-C", "main")
            run_cmd(repo_path, "git", "switch", "-C", branch)
            run_cmd(repo_path, "git", "add", *FILE_SOURCES.keys())
        except RuntimeError as err:
            click.secho(f"Git staging failed: {err}", fg="red")
            raise SystemExit(1)

        staged_diff = run_cmd(repo_path, "git", "diff", "--cached", "--name-only")
        if not staged_diff:
            click.secho("No changes detected. Nothing to commit.", fg="yellow")
            return

        try:
            run_cmd(repo_path, "git", "commit", "-m", commit_message)
            click.secho("Committed file additions.", fg="green")
        except RuntimeError as err:
            click.secho(f"Commit failed: {err}", fg="red")
            raise SystemExit(1)

        if push:
            try:
                run_cmd(repo_path, "git", "push", "-u", "origin", branch)
                click.secho("Pushed branch to origin.", fg="green")
            except RuntimeError as err:
                click.secho(f"Push failed: {err}", fg="red")
                raise SystemExit(1)

        # Create PR using GitHub token via REST API if provided, otherwise use GitHub CLI
        if create_pr:
            try:
                if self.token:
                    gh_token = self.token

                    try:
                        remote = run_cmd(repo_path, "git", "remote", "get-url", "origin")
                    except RuntimeError as err:
                        click.secho(f"Failed to get remote URL: {err}", fg="red")
                        raise SystemExit(1)

                    m = re.search(r'[:/](?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?$', remote)
                    if not m:
                        click.secho(f"Unable to parse repo from remote URL: {remote}", fg="red")
                        raise SystemExit(1)
                    owner, repo_name = m.group("owner"), m.group("repo")

                    api_url = f"https://api.github.com/repos/{owner}/{repo_name}/pulls"
                    payload = {"title": pr_title, "body": pr_body, "head": branch, "base": base}
                    headers = {"Authorization": f"token {gh_token}", "Accept": "application/vnd.github+json"}

                    resp = requests.post(api_url, json=payload, headers=headers)
                    if resp.status_code in (200, 201):
                        click.secho("Pull request created successfully.", fg="green")
                        try:
                            click.echo(resp.json().get("html_url", ""))
                        except Exception:
                            pass
                    else:
                        click.secho(f"Failed to create PR: {resp.status_code} {resp.text}", fg="red")
                        raise SystemExit(1)
                else:
                    pr_output = run_cmd(
                        repo_path,
                        "gh",
                        "pr",
                        "create",
                        "--title",
                        pr_title,
                        "--body",
                        pr_body,
                        "--base",
                        base,
                        "--head",
                        branch,
                    )
                    click.secho("Pull request created successfully.", fg="green")
                    if pr_output:
                        click.echo(pr_output)
            except RuntimeError as err:
                click.secho(f"PR creation failed: {err}", fg="red")
                raise SystemExit(1)
    
    def get_repo_metrics(self):
        return get_repo_metrics(self.repo_path)

    def determine_tier(self, metrics=None):
        metrics = metrics or self.get_repo_metrics()
        return determine_tier(metrics)

    def create_issue_with_tier(self, tier_number: int):
        # TODO: Implement issue creation, use tier_assessment issue template contents
        pass