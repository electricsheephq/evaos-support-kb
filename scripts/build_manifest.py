#!/usr/bin/env python3
"""Build a deterministic content inventory manifest."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def content_inventory(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    pages = sorted(p for p in path.rglob("*.md") if p.is_file())
    for page in pages:
        digest.update(page.relative_to(path).as_posix().encode())
        digest.update(b"\0")
        digest.update(page.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest(), len(pages)


def repo_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except subprocess.CalledProcessError:
        return "WORKTREE"


def generated_at() -> str:
    epoch = os.getenv("SOURCE_DATE_EPOCH")
    when = dt.datetime.fromtimestamp(int(epoch), dt.timezone.utc) if epoch else dt.datetime.now(dt.timezone.utc)
    return when.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def main() -> int:
    config = json.loads((ROOT / "config" / "sources.json").read_text())
    rows = []
    for source in config["sources"]:
        source_path = ROOT / "sources" / source["id"]
        pipedream_cache = Path(
            os.getenv("EVAOS_PIPEDREAM_CACHE_DIR", "/var/lib/evaos-support-kb/pipedream-cache")
        )
        if source["id"] == "pipedream-docs" and (pipedream_cache / "pages").exists():
            inventory_path = pipedream_cache / "pages"
            local_fetch = True
        else:
            inventory_path = source_path
            local_fetch = source["id"] != "pipedream-docs"
        digest, pages = content_inventory(inventory_path)
        if pages == 0:
            raise SystemExit(f"{source['id']}: no Markdown pages")
        row = {
            "id": source["id"],
            "type": source["type"],
            "upstream": source["upstream"],
            "ref": repo_commit() if source["type"] == "curated" else source["ref"],
            "contentSha256": digest,
            "pageCount": pages,
            "minimumGbrain": config["minimumGbrain"],
        }
        if source["id"] == "pipedream-docs":
            row["localFetchPresent"] = local_fetch
        if source.get("commit"):
            row["commit"] = source["commit"]
        if source.get("latestObserved"):
            row["latestObserved"] = source["latestObserved"]
        rows.append(row)
    manifest = {"schemaVersion": 1, "generatedAt": generated_at(), "sources": rows}
    (ROOT / "kb-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"kb-manifest.json: {sum(r['pageCount'] for r in rows)} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
