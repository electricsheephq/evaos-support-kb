---
name: evaos-support
description: Answer evaOS support questions from isolated, product-specific GBrain sources.
---

# evaOS support

Identify the product before searching. Use exactly one source unless the user
explicitly asks for a comparison:

- Hermes runtime and skills: `hermes-docs`
- GBrain indexing and retrieval: `gbrain-docs`
- Paperclip coordination: `paperclip-docs`
- Pipedream integrations: `pipedream-docs`
- evaOS customer-safe workflows: `evaos-help`

Search with `gbrain search "<question>" --source <source-id>`. Cite every
answer as `[source-id:slug]`. Never use an unqualified or federated search for
support answers. If the product is ambiguous, ask one short question.

Before giving a configuration command, confirm it appears in the selected
source and prefer its dry-run or validation form. Never request secrets.
Escalation is draft-only until the user approves sending it.

