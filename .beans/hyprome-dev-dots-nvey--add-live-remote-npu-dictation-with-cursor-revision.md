---
# hyprome-dev-dots-nvey
title: Add live remote NPU dictation with cursor revisions
status: completed
type: feature
priority: normal
created_at: 2026-12-14T16:42:58Z
updated_at: 2026-12-14T18:42:03Z
---

## Result

Implemented remote NPU live dictation with a patch against Voxtype v1.3.2,
commit 7e856650c75f0a04ca3218be4c3562c85c61fa69. Tap mode sends serial HTTP
transcriptions through llama-swap to FastFlowLM while recording. Words appear
as provisional text and subsequent passes correct wording, case and punctuation.

The patch also fixes the full daemon path:
- Keep remote text provisional across multiple replacement events in cursor
  and file output; finalizing each replacement caused duplicate phrases.
- Retain recording context, bounded by the 120-second capture limit, rather
  than aligning repeated phrases against a frozen text prefix.
- Keep external Stop's typing surface until the final NPU pass is flushed,
  preventing loss of final words.
- Publish success/empty/error sidecars for streamed file output so
  `record stop --wait --json` works; partial or failed results never report
  success to the hold-mode submit helper.
- Increase the audio tap queue to preserve capture during slower remote passes.

llama-swap preloads Whisper and keeps it resident to avoid recurring NPU startup
latency. Qwen remains separately available on Vulkan. Installer builds the
checksum-pinned source plus tracked patch inside a pinned Ubuntu/Rust container;
bootstrap cannot revert the active symlink to stock Voxtype.

## Validation

- [x] Formatting, clippy with warnings denied, 57 focused Rust tests and
  eight Python installer/submit-safety tests pass.
- [x] Real-time NPU transcriber test emits text before Stop, including real
  replacements; a 44-second repeated-speech test finishes with the correct
  four repetitions rather than duplicated phrases (16 live events, 13 revisions).
- [x] Full daemon test uses a verified virtual microphone and a wtype recorder:
  live text arrives before Stop, the complete final sentence is retained,
  preceding text survives corrections, and tap mode never sends Enter.
- [x] Full daemon hold-mode file output remains silent and returns a complete
  successful `record stop --wait --json` result.
- [x] Current proxy configuration validates; Whisper preloads with no idle
  eviction and a Qwen completion succeeds while both models remain ready.
- [x] Source, patch, build and smoke-test resources are tracked in dotfiles.

Long-recording latency remains a separate optimization, tracked in bmjr.
See DICTATION.md and LOCAL-INFERENCE.md for setup, controls and limitations.
