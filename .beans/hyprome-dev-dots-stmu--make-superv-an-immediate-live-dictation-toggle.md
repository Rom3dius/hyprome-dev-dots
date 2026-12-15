---
# hyprome-dev-dots-stmu
title: Make Super+V an immediate live dictation toggle
status: completed
type: bug
priority: normal
created_at: 2026-12-15T08:57:54Z
updated_at: 2026-12-15T08:58:26Z
---

## Finding

After the stop-path fix, the user reported tap-to-toggle no longer producing
text. The service and both models were healthy, but the latest real sessions
at 08:48 and 08:54 UTC selected private hold-mode file output. Transcripts
were written successfully without live typing. Their release handlers did
not complete the hold delivery; a later press stopped them as toggle sessions.
The 300 ms press/release heuristic can misclassify a slow or missed release.

## Fix

Super+V now invokes `voxtype-key toggle` on press only. It starts live output
immediately, never waits to classify a release, and never selects file output
or Enter submission. A further press stops capture; another while finishing
retains the bounded recovery from aps1. Legacy press/release actions remain
available for custom bindings, but are not bound to Super+V. Existing private
transcripts were preserved rather than replayed into the focused app.

## Validation

- [x] Nineteen installer/shortcut tests pass, including immediate start and
  stop without any release event and no submit/output calls from toggle.
- [x] Full daemon smoke test invokes the actual installed shortcut helper's
  toggle action for start and stop with a verified virtual microphone:
  first typing at 2.56 seconds, 12 output calls before stop, complete correct
  final sentence, preceding text preserved, and no Enter. No desktop keys
  or physical microphone used. The existing private file-output test passes.
- [x] Active Hyprland has exactly one Super+V binding, on press only;
  configuration reload has no errors. Updated helper and binding are applied.
