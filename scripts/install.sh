#!/usr/bin/env bash
set -euo pipefail

repo_url="${EVAOS_SUPPORT_KB_REPO:-https://github.com/electricsheephq/evaos-support-kb.git}"
repo_dir="${EVAOS_SUPPORT_KB_DIR:-${HOME}/.local/share/evaos-support-kb}"

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 1; }
command -v gbrain >/dev/null || { echo "upstream GBrain is required" >&2; exit 1; }

if [[ ! -d "$repo_dir/.git" ]]; then
  git clone --depth 1 "$repo_url" "$repo_dir"
fi
EVAOS_SUPPORT_KB_DIR="$repo_dir" "$repo_dir/scripts/update.sh"
