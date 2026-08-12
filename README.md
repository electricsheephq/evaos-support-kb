# evaOS Support KB

Public, local-first support documentation for Hermes agents using upstream
GBrain. Five product sources are indexed independently and kept
non-federated, so a Hermes answer must name the source it searches.

## Install

Requires Git, Python 3, Hermes, and upstream GBrain `v0.42.72.1` or newer.
The managed VM install runs as an account allowed to create
`/var/lib/evaos-support-kb`.

```bash
curl -fsSL https://raw.githubusercontent.com/electricsheephq/evaos-support-kb/main/scripts/install.sh | bash
```

The installer clones this repository under
`~/.local/share/evaos-support-kb`, installs the Hermes-native skill at
`~/.hermes/skills/evaos-support`, and registers the four committed sources
against that repository root. Each committed source sync uses an explicit
`--src-subpath sources/<source-id>`. Pipedream remains a separate local cache
repository with no subpath. All five sources are non-federated and changed
sources finish with `gbrain embed --stale --source <id>`.

Pinned GBrain records the canonical `sources/<source-id>` path as the source
anchor after the first scoped sync. The updater accepts only the repository
root before that first sync or that exact canonical subdirectory afterward;
any other registered path is refused.

## Update and diagnose

```bash
~/.local/share/evaos-support-kb/scripts/update.sh
~/.local/share/evaos-support-kb/scripts/doctor.sh
```

Run the updater weekly for Pipedream's official SaaS export. Git sources stay
pinned until this repository deliberately changes their refs. The manifest
records the effective ref, content hash, page count, and minimum GBrain
version for every source.

## Source boundaries

| Source | Authority | Refresh |
| --- | --- | --- |
| `hermes-docs` | official Hermes repository, pinned release | pin change |
| `gbrain-docs` | official GBrain repository, fleet-approved release | pin change |
| `paperclip-docs` | official Paperclip repository, pinned release | pin change |
| `pipedream-docs` | official Pipedream `llms-full.txt`, fetched into a local-only no-remote Git cache and not redistributed | weekly |
| `evaos-help` | customer-safe pages curated in this repository | repository release |

Pages about retired products are excluded during fetch and forbidden by tests.
The curated source contains no private runbooks, infrastructure details,
customer identifiers, or secrets.

Pipedream pages live only in `/var/lib/evaos-support-kb/pipedream-cache`, a
separate local Git repository with no remote. If the machine is offline before
its first fetch, doctor reports the missing cache and the Pipedream source is
not ready; it does not substitute stale or unrelated content.

## Development

```bash
python3 scripts/fetch.py
SOURCE_DATE_EPOCH=0 python3 scripts/build_manifest.py
python3 -m unittest discover -s tests -v
python3 evals/run.py
python3 tests/validate_manifest.py
```

These checks prove repository structure, manifest integrity, source isolation
commands, and static source-confusion coverage. They do not prove an installed
GBrain database, embeddings, Hermes retrieval quality, a VM canary, or a
customer workflow.
