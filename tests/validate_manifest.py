#!/usr/bin/env python3
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "kb-manifest.json").read_text())
assert manifest["schemaVersion"] == 1
assert manifest["generatedAt"].endswith("Z")
assert len(manifest["sources"]) == 5
assert {s["id"] for s in manifest["sources"]} == {
    "hermes-docs", "gbrain-docs", "paperclip-docs", "pipedream-docs", "evaos-help"
}
for source in manifest["sources"]:
    path = ROOT / "sources" / source["id"]
    cache = Path(os.getenv("EVAOS_PIPEDREAM_CACHE_DIR", "/var/lib/evaos-support-kb/pipedream-cache"))
    if source["id"] == "pipedream-docs" and (cache / "pages").exists():
        path = cache / "pages"
    elif source["id"] == "pipedream-docs" and source["localFetchPresent"]:
        # A published manifest can describe the builder's local-only cache.
        # Fresh clones intentionally do not receive that non-redistributed corpus.
        assert source["pageCount"] > 0
        assert len(source["contentSha256"]) == 64
        continue
    pages = sorted(path.rglob("*.md"))
    digest = hashlib.sha256()
    for page in pages:
        digest.update(page.relative_to(path).as_posix().encode())
        digest.update(b"\0")
        digest.update(page.read_bytes())
        digest.update(b"\0")
    assert source["pageCount"] == len(pages) > 0
    assert source["contentSha256"] == digest.hexdigest()
    assert source["minimumGbrain"] == "0.42.72.1"
assert next(s for s in manifest["sources"] if s["id"] == "gbrain-docs")["ref"] == "v0.42.72.1"
assert next(s for s in manifest["sources"] if s["id"] == "evaos-help")["type"] == "curated"
pipedream = next(s for s in manifest["sources"] if s["id"] == "pipedream-docs")
assert isinstance(pipedream["localFetchPresent"], bool)
print("manifest valid")
