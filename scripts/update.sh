#!/usr/bin/env bash
set -euo pipefail

repo_dir="${EVAOS_SUPPORT_KB_DIR:-${HOME}/.local/share/evaos-support-kb}"
pipedream_cache="${EVAOS_PIPEDREAM_CACHE_DIR:-/var/lib/evaos-support-kb/pipedream-cache}"
state_dir="${EVAOS_SUPPORT_KB_STATE_DIR:-/var/lib/evaos-support-kb}"
state_file="$state_dir/update-state.json"
cd "$repo_dir"

if [[ "${EVAOS_SUPPORT_KB_SKIP_PULL:-0}" != "1" ]]; then
  git pull --ff-only
fi

# Client updates never regenerate tracked corpora or kb-manifest.json.
if [[ "${EVAOS_SUPPORT_KB_SKIP_PIPEDREAM_FETCH:-0}" != "1" ]]; then
  python3 scripts/fetch.py --source pipedream-docs
fi
scripts/install-skill.sh

mkdir -p "$state_dir"
desired_state="$(mktemp "$state_dir/.update-state.XXXXXX")"
sources_json="$(mktemp "$state_dir/.sources.XXXXXX")"
trap 'rm -f "$desired_state" "$sources_json"' EXIT
gbrain sources list --json >"$sources_json"

python3 - "$repo_dir/kb-manifest.json" "$pipedream_cache" >"$desired_state" <<'PY'
import json, subprocess, sys
from pathlib import Path
manifest = json.loads(Path(sys.argv[1]).read_text())
state = {row["id"]: row["contentSha256"] for row in manifest["sources"] if row["id"] != "pipedream-docs"}
state["pipedream-docs"] = subprocess.check_output(
    ["git", "-C", sys.argv[2], "rev-parse", "HEAD"], text=True
).strip()
print(json.dumps(state, sort_keys=True))
PY

for source_id in hermes-docs gbrain-docs paperclip-docs pipedream-docs evaos-help; do
  if [[ "$source_id" == "pipedream-docs" ]]; then
    source_path="$pipedream_cache"
    anchored_path="$pipedream_cache"
  else
    source_path="$repo_dir"
    anchored_path="$repo_dir/sources/$source_id"
  fi

  source_status="$(python3 - "$sources_json" "$source_id" "$source_path" "$anchored_path" <<'PY'
import json, os, sys
data = json.loads(open(sys.argv[1]).read())
rows = data.get("sources", data) if isinstance(data, dict) else data
row = next((item for item in rows if item.get("id") == sys.argv[2]), None)
if row is None:
    print("missing")
elif os.path.realpath(row.get("local_path") or "") not in {
    os.path.realpath(sys.argv[3]), os.path.realpath(sys.argv[4])
}:
    print("wrong-path")
elif row.get("federated", False):
    print("federated")
else:
    print("ready")
PY
)"

  needs_sync=0
  case "$source_status" in
    missing)
      gbrain sources add "$source_id" --path "$source_path" --no-federated
      needs_sync=1
      ;;
    wrong-path)
      echo "Source $source_id is registered to an unexpected path; refusing to rewrite it" >&2
      exit 1
      ;;
    federated)
      gbrain sources unfederate "$source_id"
      ;;
  esac

  previous=""
  if [[ -f "$state_file" ]]; then
    previous="$(python3 - "$state_file" "$source_id" <<'PY'
import json, sys
try:
    print(json.loads(open(sys.argv[1]).read()).get(sys.argv[2], ""))
except (OSError, json.JSONDecodeError):
    print("")
PY
)"
  fi
  current="$(python3 - "$desired_state" "$source_id" <<'PY'
import json, sys
print(json.loads(open(sys.argv[1]).read())[sys.argv[2]])
PY
)"
  [[ "$previous" == "$current" ]] || needs_sync=1

  if [[ "$needs_sync" == "1" ]]; then
    if [[ "$source_id" == "pipedream-docs" ]]; then
      gbrain sync --repo "$pipedream_cache" --source "$source_id"
    else
      gbrain sync --repo "$repo_dir" --src-subpath "sources/$source_id" --source "$source_id"
    fi
    gbrain embed --stale --source "$source_id"
  else
    echo "unchanged: $source_id (sync/embed skipped)"
  fi
done

state_tmp="${state_file}.tmp.$$"
cp "$desired_state" "$state_tmp"
mv "$state_tmp" "$state_file"

if [[ "${EVAOS_SUPPORT_KB_SKIP_DOCTOR:-0}" != "1" ]]; then
  scripts/doctor.sh
fi
