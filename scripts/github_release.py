#!/usr/bin/env python3
"""Create (or update) the GitHub release for a tag and attach the MKP.

Usage: github_release.py <tag> <mkp file>
Environment: GITHUB_TOKEN, optional GITHUB_REPO (default doctore74/checkmk_homeassistant_agent).
The release text is the CHANGELOG section of the version.
"""
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

tag, mkp = sys.argv[1], pathlib.Path(sys.argv[2])
repo = os.environ.get("GITHUB_REPO", "doctore74/checkmk_homeassistant_agent")
token = os.environ["GITHUB_TOKEN"]
version = tag.removeprefix("v")


def call(url, method="GET", data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": ctype,
    })
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read() or b"null")


notes, active = [], False
for line in pathlib.Path("CHANGELOG.md").read_text().splitlines():
    if line.startswith("## ["):
        active = line.startswith(f"## [{version}]")
        continue
    if active:
        notes.append(line)
body = "\n".join(notes).strip()
if not body:
    sys.exit(f"no CHANGELOG section for {version}")

api = f"https://api.github.com/repos/{repo}"
payload = {"tag_name": tag, "name": f"Checkmk Agent for Home Assistant {tag}", "body": body}
try:
    rel = call(f"{api}/releases/tags/{tag}")
    rel = call(f"{api}/releases/{rel['id']}", "PATCH", json.dumps(payload).encode())
    print(f"updated release {tag}")
except urllib.error.HTTPError as err:
    if err.code != 404:
        raise
    rel = call(f"{api}/releases", "POST", json.dumps(payload).encode())
    print(f"created release {tag}")

for asset in rel.get("assets", []):
    if asset["name"] == mkp.name:
        call(f"{api}/releases/assets/{asset['id']}", "DELETE")
upload = rel["upload_url"].split("{")[0] + "?name=" + urllib.parse.quote(mkp.name)
call(upload, "POST", mkp.read_bytes(), "application/octet-stream")
print(f"attached {mkp.name}")
