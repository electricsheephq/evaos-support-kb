#!/usr/bin/env bash
set -euo pipefail

repo_dir="${EVAOS_SUPPORT_KB_DIR:-${HOME}/.local/share/evaos-support-kb}"
skill_parent="${HERMES_HOME:-${HOME}/.hermes}/skills"
skill_dir="$skill_parent/evaos-support"
source_dir="$repo_dir/skills/evaos-support"
rollback_dir="$skill_parent/evaos-support.rollback"

[[ -f "$source_dir/SKILL.md" ]] || { echo "Source evaos-support SKILL.md is missing" >&2; exit 1; }
if [[ -e "$skill_dir" && ! -d "$skill_dir" ]]; then
  echo "Refusing to replace unexpected non-directory skill path: $skill_dir" >&2
  exit 1
fi
if [[ -e "$rollback_dir" && ! -d "$rollback_dir" ]]; then
  echo "Refusing unexpected non-directory managed rollback path: $rollback_dir" >&2
  exit 1
fi

mkdir -p "$skill_parent"
stage_root="$(mktemp -d "$skill_parent/.evaos-support.stage.XXXXXX")"
stage_dir="$stage_root/evaos-support"
trap 'rm -rf "$stage_root"' EXIT
cp -R "$source_dir" "$stage_dir"
[[ -s "$stage_dir/SKILL.md" ]] || { echo "Staged SKILL.md failed validation" >&2; exit 1; }

if [[ -d "$skill_dir" ]] && diff -qr "$stage_dir" "$skill_dir" >/dev/null; then
  echo "unchanged: Hermes skill"
  exit 0
fi

pending_rollback=""
if [[ -d "$skill_dir" ]]; then
  pending_rollback="$skill_parent/evaos-support.rollback.pending.$$"
  [[ ! -e "$pending_rollback" ]] || { echo "Managed pending rollback already exists: $pending_rollback" >&2; exit 1; }
  mv "$skill_dir" "$pending_rollback"
fi
if ! mv "$stage_dir" "$skill_dir"; then
  if [[ -n "$pending_rollback" ]]; then
    mv "$pending_rollback" "$skill_dir"
  fi
  echo "Failed to install staged evaos-support skill; previous install restored" >&2
  exit 1
fi
echo "installed: $skill_dir"
if [[ -n "$pending_rollback" ]]; then
  # Delete only the single exact managed rollback after the new install is live.
  if [[ -d "$rollback_dir" ]]; then
    rm -rf "$rollback_dir"
  fi
  mv "$pending_rollback" "$rollback_dir"
  echo "rollback: $rollback_dir"
fi
