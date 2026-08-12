#!/usr/bin/env python3
"""Fetch pinned public documentation into isolated source subpaths."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from pathlib import PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "sources.json"
UA = {"User-Agent": "evaos-support-kb/1.0"}
RETIRED = re.compile(rb"\bopenclaw\b", re.I)


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def safe_markdown(data: bytes) -> bool:
    return not RETIRED.search(data)


def fetch_git(source: dict, target: Path) -> int:
    owner_repo = source["upstream"].removeprefix("https://github.com/")
    url = f"https://github.com/{owner_repo}/archive/{source['commit']}.tar.gz"
    payload = download(url)
    count = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        prefix = archive.getmembers()[0].name.split("/", 1)[0] + "/"
        allowed = tuple(p.rstrip("/") for p in source["paths"])
        for member in archive.getmembers():
            if not member.isfile():
                continue
            relative = member.name.removeprefix(prefix)
            relative_path = PurePosixPath(relative)
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise SystemExit(f"{source['id']}: unsafe archive path")
            if not any(relative == p or relative.startswith(p + "/") for p in allowed):
                continue
            if not relative.lower().endswith(".md"):
                continue
            content = archive.extractfile(member).read()
            if not safe_markdown(content):
                continue
            out = target / relative_path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(content)
            count += 1
    return count


def split_saas(payload: bytes, target: Path) -> int:
    text = payload.decode("utf-8", errors="replace")
    # Mintlify exports use repeated Markdown H1 headings. Stable numbered files
    # avoid trusting page titles as filesystem paths.
    sections = re.split(r"(?m)(?=^# )", text)
    count = 0
    for section in sections:
        data = section.strip().encode()
        if not data or not safe_markdown(data):
            continue
        count += 1
        (target / f"page-{count:04d}.md").write_bytes(data + b"\n")
    return count


def fetch_pipedream(source: dict) -> int:
    cache = Path(
        os.getenv("EVAOS_PIPEDREAM_CACHE_DIR", "/var/lib/evaos-support-kb/pipedream-cache")
    )
    payload = download(source["upstream"])
    if len(payload) < 10_000 or b"Pipedream" not in payload:
        raise SystemExit("pipedream-docs: official export failed content validation")
    content_hash = hashlib.sha256(payload).hexdigest()
    state_path = cache / "FETCH_STATE.json"
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state.get("contentSha256") == content_hash:
            print(f"pipedream-docs: unchanged {content_hash}")
            return int(state["pageCount"])

    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as raw_tmp:
        staging = Path(raw_tmp) / "pages"
        staging.mkdir()
        count = split_saas(payload, staging)
        if count == 0:
            raise SystemExit("pipedream-docs: export produced zero safe pages")
        state = {
            "officialUrl": source["upstream"],
            "contentSha256": content_hash,
            "fetchedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "pageCount": count,
        }
        if not cache.exists():
            cache.mkdir()
            subprocess.run(["git", "init", "-q", str(cache)], check=True)
            subprocess.run(["git", "-C", str(cache), "config", "user.name", "evaOS Support KB"], check=True)
            subprocess.run(["git", "-C", str(cache), "config", "user.email", "support-kb@localhost"], check=True)
        subprocess.run(
            ["git", "-C", str(cache), "remote", "remove", "origin"], check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        destination = cache / "pages"
        backup = cache / ".pages.previous"
        if backup.exists():
            shutil.rmtree(backup)
        if destination.exists():
            destination.replace(backup)
        staging.replace(destination)
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        subprocess.run(["git", "-C", str(cache), "add", "pages", "FETCH_STATE.json"], check=True)
        subprocess.run(
            ["git", "-C", str(cache), "commit", "-q", "-m", f"Pipedream docs {content_hash[:12]}"],
            check=True,
        )
        if backup.exists():
            shutil.rmtree(backup)
    print(f"pipedream-docs: {count} pages, local snapshot {content_hash}")
    return count


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", action="append", help="fetch only this source id")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text())
    selected = set(args.source or [])
    for source in config["sources"]:
        if selected and source["id"] not in selected:
            continue
        if source["type"] == "curated":
            continue
        if source["id"] == "pipedream-docs":
            fetch_pipedream(source)
            continue
        target = ROOT / "sources" / source["id"]
        content_target = target
        with tempfile.TemporaryDirectory(dir=ROOT) as raw_tmp:
            staging = Path(raw_tmp) / source["id"]
            staging.mkdir()
            count = (
                fetch_git(source, staging)
                if source["type"] == "git"
                else split_saas(download(source["upstream"]), staging)
            )
            if count == 0:
                raise SystemExit(f"{source['id']}: fetch produced zero safe pages")
            # SOURCE.md remains a stable local provenance page.
            provenance = target / "SOURCE.md"
            preserved = provenance.read_bytes() if provenance.exists() else None
            if content_target.exists():
                shutil.rmtree(content_target)
            content_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(staging, content_target)
            if preserved and not provenance.exists():
                provenance.write_bytes(preserved)
            print(f"{source['id']}: {count} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
