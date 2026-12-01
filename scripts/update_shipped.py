"""Rewrite the "Recently shipped" block in README.md.

Lists the public repos that were pushed to most recently, each with its
latest commit message, so the profile shows what I am working on without
me editing it by hand. Runs daily from .github/workflows/shipped.yml.
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

USER = "Ali-Hareth"
SKIP = {USER}  # the profile repo itself
LIMIT = 5
START, END = "<!-- shipped:start -->", "<!-- shipped:end -->"


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def ago(iso):
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if days == 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    return f"{days // 30} mo ago"


def rows():
    repos = api(f"/users/{USER}/repos?type=owner&sort=pushed&per_page=30")
    out = []
    for repo in repos:
        if repo["name"] in SKIP or repo["fork"] or repo["private"]:
            continue
        # Don't trust repo["size"]: GitHub updates it lazily, so new repos read 0.
        # An empty repo answers the commits endpoint with 409 instead.
        try:
            commits = api(f"/repos/{USER}/{repo['name']}/commits?per_page=1")
        except urllib.error.HTTPError as e:
            if e.code == 409:
                continue
            raise
        if not commits:
            continue
        c = commits[0]
        msg = c["commit"]["message"].splitlines()[0].replace("|", "/")
        if len(msg) > 70:
            msg = msg[:67] + "..."
        out.append(f"| [**{repo['name']}**]({repo['html_url']}) | [{msg}]({c['html_url']}) | {ago(c['commit']['committer']['date'])} |")
        if len(out) == LIMIT:
            break
    return out


def main():
    path = os.path.join(os.path.dirname(__file__), "..", "README.md")
    readme = open(path, encoding="utf-8").read()
    table = "\n".join(["| Repo | Latest commit | When |", "| --- | --- | --- |", *rows()])
    new = re.sub(f"{re.escape(START)}.*?{re.escape(END)}", f"{START}\n{table}\n{END}", readme, flags=re.S)
    if new != readme:
        open(path, "w", encoding="utf-8").write(new)


if __name__ == "__main__":
    main()
