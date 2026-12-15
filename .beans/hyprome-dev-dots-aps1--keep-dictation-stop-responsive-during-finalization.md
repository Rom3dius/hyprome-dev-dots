---
# hyprome-dev-dots-aps1
title: Keep dictation stop responsive during finalization
status: completed
type: bug
priority: normal
created_at: 2026-12-15T08:37:57Z
updated_at: 2026-12-15T08:39:09Z
---

## Findings

- A real 69-second session stopped capture at 2026-12-15T08:31:04Z but
  continued full-context NPU passes until 08:31:28Z. The daemon continues to
  report streaming while flushing, so repeated Stop appeared ineffective.
- The hold release helper held its flock around a 210-second transcription
  wait and typing. Later shortcut handlers could block behind that waiter.
- Voxtype's synchronous HTTP worker can also outlive graceful shutdown;
  the unit previously inherited a long systemd shutdown timeout.

## Changes

- Wait and typing children run outside the shortcut lock and are registered
  with a session token, PID and process birth time.
- A second Super+V while finishing revokes that generation, terminates its
  registered child, and restarts only Voxtype. Existing cursor text is kept;
  pending words are discarded and stale hold results never submit.
- Ordinary status/start/stop commands time out after three seconds. Recovery
  is bounded, and TimeoutStopSec=3 prevents a stuck daemon holding restart.
- Already-finished tap sessions still start a new recording normally. The
  long-recording inference optimization remains tracked separately in bmjr.

## Validation

- [x] Seventeen installer/shortcut tests pass, including a concurrent hold
  waiter and second press, actual child termination, stale PID protection,
  cancelled generations, output failure and bounded command/recovery waits.
- [x] A transient user service ignoring SIGTERM stopped in 3.41 seconds
  under TimeoutStopSec=3; no microphone or desktop keystrokes used.
- [x] Syntax, whitespace and systemd unit validation pass.
- [x] Updated helper and unit are applied; active Voxtype has a three-second
  shutdown limit, and llama-swap remains running with both models ready.
