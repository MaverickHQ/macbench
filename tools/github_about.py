"""Preview the GitHub description and topics, or sync them to the public origin."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True, timeout=30).strip()


def sync(repo, description, topics):
    origin = output("git", "remote", "get-url", "origin")
    if origin.removesuffix(".git") not in {
        prefix + repo for prefix in ("https://github.com/", "git@github.com:", "ssh://git@github.com/")
    }:
        raise SystemExit("The origin URL does not match the configured GitHub repository.")

    def read():
        result = json.loads(output("gh", "api", "--hostname", "github.com", "repos/" + repo))
        if result["full_name"] != repo or result["private"] is not False or result.get("visibility") != "public":
            raise SystemExit("Expected the configured public GitHub repository.")
        return result["description"], set(result["topics"])

    current, existing = read()
    expected = existing.union(topics)
    if len(expected) > 20:
        raise SystemExit("Review existing topics before adding more than 20.")
    if current == description and existing == expected:
        return "Already up to date."
    args = ["gh", "repo", "edit", "github.com/" + repo, "--description", description]
    for topic in sorted(expected - existing):
        args.extend(["--add-topic", topic])
    output(*args)
    updated, actual = read()
    if updated != description or not expected.issubset(actual):
        raise SystemExit("GitHub metadata verification failed. Review the About panel.")
    return "Verified the public repository description and topics."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="update the matching public origin")
    args = parser.parse_args()
    data = json.loads((ROOT / ".github/about.json").read_text(encoding="utf-8"))
    topics = data["topics"]
    if (not 0 < len(topics) <= 20 or len(set(topics)) != len(topics)
            or not all(re.fullmatch("[a-z0-9][a-z0-9-]{0,49}", t) for t in topics)):
        parser.error("Invalid or duplicate topics")
    print(data["repository"], data["description"], " ".join(topics), sep="\n")
    if args.apply:
        try:
            print(sync(data["repository"], data["description"], topics))
        except (OSError, subprocess.SubprocessError) as exc:
            raise SystemExit("Check origin, GitHub CLI access and connectivity.") from exc
