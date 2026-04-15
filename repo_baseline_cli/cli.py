import subprocess
import click
from pathlib import Path
from typing import Optional
from urllib.request import urlopen

FILE_SOURCES = {
    "LICENSE": "https://raw.githubusercontent.com/DSACMS/repo-scaffolder/main/tier0/%7B%7Bcookiecutter.project_slug%7D%7D/LICENSE",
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
    def __init__(self, repo_path: Path,token: Optional[str] = None):
        """A class to manage the baseline setup of a repository, including adding required files and creating pull requests."""
        self.repo_path = Path(repo_path).resolve(strict=False)
        self.token = token
    
    def add_files(self) -> None:
        """Download tier0 files, add them to the repo, and create a PR."""
        repo_path = self.repo_path

        branch = "chore/add-tier0-required-files"
        base = "main"
        commit_message = "Add tier0 required files"
        pr_title = "Add tier0 required files"
        pr_body = "Adds LICENSE and COMMUNITY.md from DSACMS/repo-scaffolder tier0 template."
        create_pr = True
        push = True
        force = False
        dry_run = True

        # Check if the directory is a git repository
        try:
            ensure_git_repo(repo_path)
        except RuntimeError as err:
            # click.secho(f"Not a git repository: {repo_path}\n{err}", fg="red")
            raise SystemExit(1)

        # click.echo(f"Repository: {repo_path}")
        # click.echo(f"Target branch: {branch}")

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

        # Create PR using GitHub CLI
        if create_pr:
            try:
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

# @click.command()
# @click.argument("repo_dir", default=".", type=click.Path(path_type=Path, file_okay=False, dir_okay=True))
# @click.option("--branch", default="chore/add-tier0-required-files", show_default=True, help="Branch name to create/use.")
# @click.option("--base", default="main", show_default=True, help="Base branch for PR creation.")
# @click.option("--commit-message", default="Add tier0 required files", show_default=True, help="Commit message for added files.")
# @click.option("--pr-title", default="Add tier0 required files", show_default=True, help="Pull request title.")
# @click.option(
#     "--pr-body",
#     default="Adds LICENSE and COMMUNITY.md from DSACMS/repo-scaffolder tier0 template.",
#     show_default=True,
#     help="Pull request body.",
# )
# @click.option("--create-pr/--no-create-pr", default=True, show_default=True, help="Create a pull request after commit.")
# @click.option("--push/--no-push", default=True, show_default=True, help="Push branch to origin before opening PR.")
# @click.option("--force", is_flag=True, default=False, help="Overwrite files if they already exist.")
# @click.option("--dry-run", is_flag=True, default=False, help="Show actions without writing files or git changes.")