import argparse
import os

from repo_baseline_cli import RepoBaselineGenerator

def main():
    parser = argparse.ArgumentParser(description="Generate baseline files for a GitHub repository.")
    parser.add_argument("repo_dir", help="Path to the root directory of the git repository")
    
    args = parser.parse_args()

    if not os.path.isdir(args.repo_dir):
        print(f"Error: The path '{args.repo_dir}' is not a valid directory.")
        raise SystemExit(1)
    
    # parser.add_argument("--config", default="config.json", help="Path to the configuration JSON file")
    # if not os.path.isfile(args.config):
    #     print(f"Error: The configuration file '{args.config}' does not exist.")
    #     raise SystemExit(1)

    # try:
    #     with open(args.config, "r") as config_file:
    #         config = json.load(config_file)
    # except json.JSONDecodeError as err:
    #     print(f"Error: Failed to parse configuration file - {err}")
    #     raise SystemExit(1)

    generator = RepoBaselineGenerator(args.repo_dir)
    try:
        generator.add_files()
        print("Baseline files generated successfully.")
    except Exception as err:
        print(f"Error: Failed to generate baseline files - {err}")

if __name__ == "__main__":
    main()