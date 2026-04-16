import argparse
import os

from repo_baseline_cli import RepoBaselineGenerator

def main():
    parser = argparse.ArgumentParser(description="Generate baseline files for a GitHub repository.")
    parser.add_argument("repo_dir", help="Path to the root directory of the git repository")
    parser.add_argument("--token", default="", help="GitHub token for authentication")
    
    args = parser.parse_args()

    if not os.path.isdir(args.repo_dir):
        print(f"Error: The path '{args.repo_dir}' is not a valid directory.")
        raise SystemExit(1)

    generator = RepoBaselineGenerator(args.repo_dir, token=args.token)

    # Add baseline files to the repository
    try:
        generator.add_files()
        print("Baseline files generated successfully.")
    except Exception as err:
        print(f"Error: Failed to generate baseline files - {err}")

    # Add issue with recommended tier number
    try:
        tier_number = generator.determine_tier()
        print(f"Recommended tier: {tier_number}")

        generator.create_issue_with_tier(tier_number)
    except Exception as err:
        print(f"Error: Failed to determine tier - {err}")

if __name__ == "__main__":
    main()