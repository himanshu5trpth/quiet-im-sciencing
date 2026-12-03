# Coordination and graph contract

## Shared state

Keep one canonical JSON-LD document per run. Use inline context definitions so offline use needs no context download.
Represent agents, tasks, checks, evidence, claims, sources, messages, decisions, and hyperedges with stable IDs.
Keep ontology definitions separate from instance records. Distinguish unknown, not collected, empty, and not applicable.
Treat JSON-LD as a serialization format. It does not supply locking, scheduling, notifications, or distributed consensus.
Use the bundled CLI for atomic, locked writes. Back up state before manual maintenance.
Use local filesystem coordination only. Network filesystems and multi-machine scheduling need a transactional service.

## Mailbox delivery

Use the live JSON-LD workspace as the shared communication record. Check it before asking another agent for status. For example, read a task's status and acceptance checks to see whether it is complete. Read a hyperedge's member IDs to see whether a source and finding belong to the same group. Read request and reply IDs to find the latest answer.

Recorded status still needs evidence. A task marked completed is a claim to inspect, not a substitute for checking its outputs. Missing records mean unknown, not disconnected or unfinished by default.

Native notifications carry the workspace path and message ID. Keep substantive requests and replies in JSON-LD so a later agent can resume without relying on transient chat.

Store sender, recipient, request ID, task, creation time, status, and reply reference.
Use unread, acknowledged, working, completed, or blocked states.
Write the message and notification record together. Dispatch through a supported host API.
Record attempts and outcome. Retry only to the configured limit. Flag undelivered or unacknowledged messages.
At-least-once notification may duplicate delivery. Use stable message IDs to make acknowledgement idempotent.
A delivered notification does not establish that an agent read or accepted the task.
Require the coordinator to inspect pending notifications after each work batch.
An adapter cannot bypass host limitations. Report polling-only mode when no push API exists.
Detect circular requests and dependency cycles. Escalate or block repeated task ping-pong.

## Human checkpoints

Expose an on/off setting. When on, ask for consequential decisions the user reserved.
When off, follow pre-agreed defaults and record the decision and uncertainty.
Required permission and essential missing information still block work. Do not fabricate approval.

## Graph semantics

Keep project history and literature evidence as distinct record sets.
Build current-task and current-project views from those records. Do not duplicate facts without provenance.
A hyperedge is an explicit member set that can include more than two agents, tasks, concepts, or findings.
Render each set as a region or lattice mesh spanning its members. Retain the exact membership list.
Pairwise lines may show task dependencies in a separate view. They do not replace hyperedges.
Use click details, membership highlighting, filters, stable positions, and a readable alternate table to reduce overlap ambiguity.
Show recorded history in replay. Do not invent intermediate states or animate unrecorded activity.
Display snapshot time, last recorded event, and missing data. Exported HTML cannot observe future events by itself.

## Host adapter sequence

1. Register the actual host agent ID in the run.
2. Assign bounded tasks through the host delegation API when available.
3. Persist requests through the CLI.
4. Read notification records and send the message ID and task through the host messaging API.
5. Record the attempt outcome. Let the recipient acknowledge through the CLI.
6. Inspect pending requests before closing the run.

No autonomous model scheduler or credential handling is bundled. The host agent performs these steps.
