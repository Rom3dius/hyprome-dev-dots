---
# hyprome-dev-dots-hyl1
title: Preserve spaces in live dictation keyboard output
status: completed
type: bug
priority: normal
created_at: 2026-12-14T19:46:18Z
updated_at: 2026-12-14T19:47:21Z
---

## Problem

Live transcription preserves spaces in its text and command arguments, but
stock wtype 0.4 maps the first distinct character to physical Escape. Live
suffixes usually start with a space, so editor Escape handlers swallow it.
The 14th distinct punctuation character also lands on physical Backspace.
The earlier recorder-only daemon test could not detect this delivery failure.

## Fix

- Build checksum-pinned upstream wtype commit
  4b9cc29664f178cf380ccfe7f98405d38dffda3c with its printable text keycodes.
- Keep real Backspace/Enter/Shift codes for dictation controls and allow the
  new virtual keyboard to initialize before its first key.
- Install a private helper, used only by the Voxtype service and hold helper;
  bootstrap builds/caches it independently of the existing Rust binary.
- Add an actual-browser fixture/test for spaces, punctuation, corrections,
  Enter and Shift+Enter, plus optional real output forwarding in the daemon
  speech smoke test restricted to an isolated compositor.

## Validation

- [x] Actual Chromium textarea and contenteditable: stock tool reproduces
  `elloworldagain.` for `hello world again.` with Escape handling;
  private build preserves spaces/punctuation and emits no control scancodes
  for literal text.
- [x] Two successive suffix corrections delete exactly 11 characters;
  Enter/Shift+Enter retain their physical keycodes and expected behavior.
- [x] Eight existing installer/submit-policy Python tests pass.
- [x] Full daemon speech test forwards real keys into the isolated browser
  and preserves the complete spaced sentence and pre-existing text.
- [x] Active service uses the private helper; cached installation preserves
  the existing patched Voxtype binary.

Full-daemon speech reached the actual browser at 2.68 seconds, with 13 output
calls before Stop. Browser text kept the pre-existing prefix and complete
spaced sentence; spaces never used Escape and corrections used Backspace.
Hold mode stayed silent and returned the complete successful transcript.
