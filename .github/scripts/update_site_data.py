#!/usr/bin/env python3
"""Build a public, same-origin data snapshot for the Sagar GitHub Pages site."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

OWNER = "0556sagar"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "0556sagar-github-pages-data-refresh",
}
if TOKEN:
    HEADERS["Authorization"] = "Bearer " + TOKEN


def get_json(path, attempts=3):
    url = API + path
    last_error = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
            last_error = str(exc)
            if attempt + 1 < attempts:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {path} failed: {last_error}")


def main():
    errors = []
    try:
        profile = get_json(f"/users/{OWNER}")
    except Exception as exc:
        print(exc, file=sys.stderr)
        return 1

    try:
        repositories = get_json(f"/users/{OWNER}/repos?per_page=100&sort=pushed&type=owner")
        if not isinstance(repositories, list):
            raise RuntimeError("GitHub repositories endpoint returned an unexpected response")
    except Exception as exc:
        repositories = []
        errors.append(str(exc))

    try:
        events = get_json(f"/users/{OWNER}/events/public?per_page=20")
        if not isinstance(events, list):
            events = []
    except Exception as exc:
        events = []
        errors.append(str(exc))

    # Limit release requests to the 15 most recently pushed original repositories.
    releases = {}
    targets = [repo for repo in repositories if not repo.get("fork")][:15]
    for repo in targets:
        name = repo.get("name")
        if not name:
            continue
        try:
            releases[name] = get_json(
                f"/repos/{OWNER}/{urllib.parse.quote(name, safe='')}/releases?per_page=5"
            )
        except Exception as exc:
            releases[name] = []
            errors.append(f"releases/{name}: {exc}")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profile": profile,
        "repositories": repositories,
        "events": events,
        "releases": releases,
        "errors": errors,
    }
    output = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data.json")
    with open(output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")
    print(
        f"Wrote {output}: {len(repositories)} repositories, "
        f"{len(events)} events, {len(releases)} release collections, "
        f"{len(errors)} partial errors"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
