#!/usr/bin/env bash
set -euo pipefail

repo_dir="${EVAOS_SUPPORT_KB_DIR:-${HOME}/.local/share/evaos-support-kb}"
skill_dir="${HERMES_HOME:-${HOME}/.hermes}/skills/evaos-support"
pipedream_cache="${EVAOS_PIPEDREAM_CACHE_DIR:-/var/lib/evaos-support-kb/pipedream-cache}"
minimum="0.42.72.1"

fail=0
check() {
  label="$1"
  shift
  if "$@" >/dev/null 2>&1; then printf 'ok: %s\n' "$label"; else printf 'FAIL: %s\n' "$label" >&2; fail=1; fi
}

resolved="$(command -v gbrain || true)"
[[ -n "$resolved" ]] || { echo "FAIL: gbrain not found" >&2; exit 1; }
resolved="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$resolved")"
if [[ "$resolved" == *"/eva-brain/"* ]]; then
  echo "FAIL: archived eva-brain executable detected at $resolved; upstream GBrain is required" >&2
  fail=1
else
  echo "ok: GBrain executable $resolved"
fi
version="$(gbrain version 2>&1 | python3 -c 'import re,sys; m=re.search(r"v?(\d+\.\d+\.\d+\.\d+)",sys.stdin.read()); print(m.group(1) if m else "")')"
python3 - "$version" "$minimum" <<'PY' || fail=1
import sys
parse = lambda value: tuple(map(int, value.split(".")))
if not sys.argv[1] or parse(sys.argv[1]) < parse(sys.argv[2]):
    print(f"FAIL: GBrain {sys.argv[1] or 'unknown'} is below {sys.argv[2]}", file=sys.stderr)
    raise SystemExit(1)
print(f"ok: upstream GBrain version {sys.argv[1]}")
PY

check manifest python3 "$repo_dir/tests/validate_manifest.py"
check skill test -f "$skill_dir/SKILL.md"
if [[ -f "$pipedream_cache/FETCH_STATE.json" ]] && git -C "$pipedream_cache" remote 2>/dev/null | grep -q .; then
  echo "FAIL: Pipedream cache must not have a Git remote" >&2
  fail=1
elif [[ -f "$pipedream_cache/FETCH_STATE.json" ]] && git -C "$pipedream_cache" rev-parse HEAD >/dev/null 2>&1; then
  if ! python3 - "$pipedream_cache" <<'PY'
import json, subprocess, sys
import datetime as dt
from pathlib import Path
root = Path(sys.argv[1])
state = json.loads((root / "FETCH_STATE.json").read_text())
commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
fetched = dt.datetime.fromisoformat(state["fetchedAt"].replace("Z", "+00:00"))
age = dt.datetime.now(dt.timezone.utc) - fetched
print(f"ok: Pipedream URL {state['officialUrl']}")
print(f"ok: Pipedream content hash {state['contentSha256']}")
print(f"ok: Pipedream fetched at {state['fetchedAt']}")
print(f"ok: Pipedream local commit {commit}")
if age > dt.timedelta(days=8):
    print(f"FAIL: Pipedream fetch is stale ({age.days} days)", file=sys.stderr)
    raise SystemExit(1)
print(f"ok: Pipedream freshness {age.days} days")
PY
  then
    fail=1
  fi
else
  echo "FAIL: Pipedream local fetch missing; run scripts/fetch.py --source pipedream-docs while online" >&2
  fail=1
fi
check sources gbrain sources list --json
for source_id in hermes-docs gbrain-docs paperclip-docs pipedream-docs evaos-help; do
  if ! gbrain sources list --json | python3 -c \
    'import json,sys; sid=sys.argv[1]; data=json.load(sys.stdin); rows=data.get("sources",data) if isinstance(data,dict) else data; raise SystemExit(0 if any(x.get("id")==sid and not x.get("federated",False) for x in rows) else 1)' \
    "$source_id"; then
    echo "FAIL: isolated source $source_id missing" >&2
    fail=1
  else
    echo "ok: isolated source $source_id"
  fi
done
exit "$fail"
