"""Rewrite the activity section of README.md from the user's recent public GitHub events."""
import json
import os
import re
import urllib.request

USER = os.environ["GH_USERNAME"]
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MAX_LINES = int(os.environ.get("MAX_LINES", "6"))
START, END = "<!--START_SECTION:activity-->", "<!--END_SECTION:activity-->"

req = urllib.request.Request(
    f"https://api.github.com/users/{USER}/events/public?per_page=100",
    headers={"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})},
)
events = json.load(urllib.request.urlopen(req))


def repo_link(e):
    name = e["repo"]["name"]
    return f"[{name}](https://github.com/{name})"


def line(e):
    t, p = e["type"], e.get("payload", {})
    if t == "PushEvent":
        n = p.get("size") or len(p.get("commits", [])) or 1
        return f"⬆️ Pushed {n} commit{'s' if n != 1 else ''} to {repo_link(e)}"
    if t == "PullRequestEvent":
        pr = p.get("pull_request", {})
        verb = "Merged" if p.get("action") == "closed" and pr.get("merged") else p.get("action", "").capitalize()
        if verb not in ("Opened", "Merged", "Closed"):
            return None
        n = pr.get("number") or p.get("number")
        key = ("pr", e["repo"]["name"], n)
        if key in seen_keys:
            return None  # show only the latest state of each PR
        seen_keys.add(key)
        return f"🔀 {verb} PR [#{n}](https://github.com/{e['repo']['name']}/pull/{n}) in {repo_link(e)}"
    if t == "IssuesEvent" and p.get("action") in ("opened", "closed"):
        i = p["issue"]
        return f"📌 {p['action'].capitalize()} issue [#{i['number']}](https://github.com/{e['repo']['name']}/issues/{i['number']}) in {repo_link(e)}"
    if t == "IssueCommentEvent" and p.get("action") == "created":
        i = p["issue"]
        url = p.get("comment", {}).get("html_url") or f"https://github.com/{e['repo']['name']}/issues/{i['number']}"
        return f"💬 Commented on [#{i['number']}]({url}) in {repo_link(e)}"
    if t == "ReleaseEvent" and p.get("action") == "published":
        r = p["release"]
        tag = r.get("tag_name")
        return f"🚀 Released [{tag}](https://github.com/{e['repo']['name']}/releases/tag/{tag}) in {repo_link(e)}"
    if t == "CreateEvent" and p.get("ref_type") == "repository":
        return f"✨ Created {repo_link(e)}"
    if t == "WatchEvent":
        return f"⭐ Starred {repo_link(e)}"
    return None


SELF_ID = os.environ.get("GITHUB_REPOSITORY_ID", "")
lines, seen, seen_keys = [], set(), set()
for e in events:
    if str(e["repo"].get("id")) == SELF_ID or e["repo"]["name"].lower() == f"{USER}/{USER}".lower():
        continue  # skip this profile repo's own activity (survives renames)
    text = line(e)
    if text and text not in seen:
        seen.add(text)
        lines.append(f"{len(lines) + 1}. {text}")
    if len(lines) >= MAX_LINES:
        break

body = "\n".join(lines) if lines else "_No recent public activity._"
readme = open("README.md", encoding="utf-8").read()
new = re.sub(re.escape(START) + r".*?" + re.escape(END), f"{START}\n{body}\n{END}", readme, flags=re.S)
open("README.md", "w", encoding="utf-8").write(new)
print(body)
