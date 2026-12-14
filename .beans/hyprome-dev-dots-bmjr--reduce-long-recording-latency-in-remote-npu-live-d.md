---
# hyprome-dev-dots-bmjr
title: Reduce long-recording latency in remote NPU live dictation
status: todo
type: task
priority: normal
created_at: 2026-12-14T18:10:22Z
updated_at: 2026-12-14T18:10:22Z
---

## Finding

Remote live revisions now retain full recording context so later passes can
correct earlier wording without duplicating phrases. This makes NPU latency
grow with recording length. A 44-second real-time JFK fixture test produced
16 live updates and 13 revisions, with the correct four repetitions, but its
last flush finished 73.29 seconds after start (about 29 seconds after capture).
The direct FastFlowLM whole-file reference also contains four repetitions.

## Follow-up

Bound latency using timestamped/stable utterance segments or a server-side
incremental audio API, while keeping only a recent suffix revisable. Do not
reintroduce text-only suffix matching against a frozen prefix: repeated
phrases and earlier punctuation changes caused literal duplication in the
previous sliding-window algorithm. Preserve provisional output until stop
and maintain hold-mode silence. The current capture queue has been expanded
to cover the two-minute recording limit during slow HTTP inference.

## Acceptance criteria

- [ ] Measure cold/warm first-word latency and stop-to-final latency at
  10, 30, 60 and 120 seconds on the NPU.
- [ ] Bound transcription window length without dropping or duplicating
  words when the model revises text or speech contains repeated phrases.
- [ ] Verify full-daemon typing and file output, including multiple successive
  replacements; transcriber-only events are insufficient to validate output.
- [ ] Preserve recording audio during slow/cancelled inference and concurrent
  Qwen requests, and document the measured latency trade-offs.
