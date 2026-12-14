---
# hyprome-dev-dots-nvey
title: Add live remote NPU dictation with cursor revisions
status: todo
type: feature
priority: normal
created_at: 2026-12-14T16:42:58Z
updated_at: 2026-12-14T16:42:58Z
---

## Goal

Provide iOS-style live words and revisions while using Voxtype -> llama-swap
-> FastFlowLM Whisper Turbo on the NPU.

## Verified constraint

Voxtype v1.3.2 src/transcribe/mod.rs create_transcriber wraps Whisper with
SlidingWindowStreamingTranscriber only when effective_mode() is Local. It
warns and ignores whisper.streaming=true in Remote mode. RemoteTranscriber
currently performs one multipart HTTP transcription per complete recording.
Simply enabling streaming in the dotfile cannot provide this experience.

## Next implementation

Evaluate adding remote HTTP support to Voxtype's sliding-window adapter,
preferably upstream, using the existing transcriber interface and FLM API.
Bound overlapping requests, reuse the warm backend, and measure latency and
revision quality. Keep the existing tap/hold distinction: tap mode may type
and revise live, while hold mode must defer typing until keys are released
because synthetic typing disrupts Wayland held-key tracking.

## Acceptance criteria

- [ ] Words appear during tap-mode recording through the NPU proxy path.
- [ ] Revisions retain spaces and do not damage text preceding dictation.
- [ ] Stop flushes the final buffer and avoids duplicated or missing words.
- [ ] Hold-mode release remains reliable and submits only a successful,
  nonempty final transcript; empty/failed requests never press Enter.
- [ ] Cold/warm latency, long utterances, cancellation and concurrent Qwen
  requests are measured on this laptop.
- [ ] Any source build or patch is pinned and reproducible in this codebase;
  documentation accurately states supported streaming behavior.
