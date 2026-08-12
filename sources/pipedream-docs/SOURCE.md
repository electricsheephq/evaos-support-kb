---
title: Pipedream documentation source
product: Pipedream
---

Pipedream publishes its official AI documentation export at
<https://pipedream.com/docs/llms-full.txt>.

The export is fetched into the local-only Git repository
`/var/lib/evaos-support-kb/pipedream-cache` at install/update time. That
repository has no remote and its content is not redistributed here.
`scripts/doctor.sh` reports whether the last local fetch exists.
