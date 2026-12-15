---
# hyprome-dev-dots-bmjr
title: Reduce long-recording latency in remote NPU live dictation
status: in-progress
type: task
priority: normal
created_at: 2026-12-14T18:10:22Z
updated_at: 2026-12-15T09:34:59Z
---

## Finding and implementation

The previous full-recording revision path grew slower as audio accumulated.
Its historical 44-second fixture finished at 73.29 seconds after start. Remote
revision mode now requests verbose_json and retires completed audio only at
valid, non-overlapping Whisper segment timestamps, once the buffer reaches a
16-second target. Several recent seconds remain revisable. It verifies the
segment words against the provisional prefix, without matching repeated text
against already committed speech. Invalid timestamps keep the audio intact.

Startup gates are 0.35 seconds per tick / 0.3 seconds minimum audio. Typing no
longer adds a 300 ms pre-delay; the private helper retains 50 ms initialization
and uses 0.5 ms per press/release. Unchanged audio reuses the last inference
result. Audio samples remain queued during synchronous HTTP inference.

## Warm NPU measurements, 2026-12-15

Real-time feeds of a public 16 kHz mono JFK fixture repeated to the requested
length, through Voxtype -> llama-swap -> FastFlowLM Whisper Turbo. These are
single runs on this laptop, not averages or latency guarantees. Exact audio
length and actual capture-end time are logged separately (100 ms chunk pacing
adds roughly 1 percent wall time). The final repetition can be partial.

| Audio seconds | First text seconds | Stop-to-final seconds | Live events | Repetitions |
| --- | --- | --- | --- | --- |
| 10 | 2.31 | 1.85 | 7 | 1 |
| 30 | 2.20 | 1.33 | 18 | 3 |
| 60 | 2.14 | 3.07 | 34 | 6 |
| 120 | 2.17 | 2.82 | 68 | 11 |

The largest request across all four runs contained 19.52 seconds of audio;
the target is a segment boundary, not an arbitrary hard cut. The two-minute
run preserved all eleven phrase occurrences and produced 53 suffix revisions.
Qwen served a concurrent 24-token generation in 2.30 seconds; both backends
remained ready. Initial text still takes about two seconds on this fixture,
and the final inference can take another one to three seconds after stopping.

The private keyboard passed actual Chromium textarea/contenteditable tests
for spaces, punctuation, repeated suffix corrections, Enter/Shift+Enter and
900-character rapid typing. A 90-character update (three trials) had median
0.17 seconds including initialization. A full-daemon 44-second test through
the actual toggle helper delivered four complete sentences into that browser,
preserving preceding text and spaces with no Escape events. First output was
2.51 seconds; stop CLI completed in 0.072 seconds, microphone capture stopped
in 0.103 seconds, and final text settled 2.66 seconds after stop. A second
44-second private-file recording returned its final transcript without typing.

Native checks: rustfmt, clippy with warnings denied, 61 focused Rust tests,
glibc <= 2.35, no AVX512/GFNI instructions. Dotfile installer/helper suite:
19 Python tests. Four new Rust cases cover repeated phrases at audio-aligned
retirement, malformed/overlapping timestamps, and unchanged final inference.

## Acceptance and remaining work

- [x] Measure warm first-word and stop-to-final latency for 10, 30, 60 and 120 seconds.
- [ ] Measure cold first-word and stop-to-final latency at the same durations.
  Ordinary operation keeps Whisper preloaded; these measurements did not unload it.
- [x] Bound the transcription window without losing repeated phrases or cutting
  at guessed text boundaries; retain audio if timestamps are unusable.
- [x] Verify full-daemon typing and file output, including multiple successive
  replacements, with the final build (46 live output calls before stop).
- [x] Verify a concurrent Qwen request during a two-minute live NPU feed.
- [ ] Add explicit slow/cancelled HTTP fault injection coverage. The existing
  enlarged capture queue and shortcut cancellation behavior remain in place.
