# Dictation keyboard delivery

`build-voxtype-keyboard` builds checksum-pinned upstream wtype commit
`4b9cc29664f178cf380ccfe7f98405d38dffda3c` in Ubuntu 22.04. Upstream's
printable-keycode fix prevents literal text from arriving on Escape,
Backspace, Tab or modifier scancodes. `controls.patch` also gives dictation's
Backspace/Enter/Shift commands their proper physical codes and waits 50 ms
after keyboard initialization to avoid losing the first correction key.
Key press/release spacing is 0.5 ms each; Voxtype adds no separate typing
delay. The browser regression checks a 900-character paragraph for lost keys.

The binary and upstream MIT license live in a fingerprinted directory under
`~/.local/share/voxtype-keyboard`. Its private symlink is
`~/.local/libexec/voxtype/wtype`; only the Voxtype service PATH and
`voxtype-key` use it. The Voxtype Rust build does not need recompiling when
keyboard delivery changes.

## Actual-browser regression

Use a **separate Chromium profile on an isolated compositor**, with local
remote debugging enabled (default test endpoint `127.0.0.1:9227`). Open
`browser-fixture.html` in that browser. Pass the isolated compositor's
absolute Wayland socket when running:

```sh
WAYLAND_DISPLAY=/path/to/isolated/socket node browser_smoke.mjs \
  ~/.local/libexec/voxtype/wtype
```

The fixture consumes physical Escape like an application keyboard handler.
Stock wtype reproduces `hello world again.` as `elloworldagain.`; its 14th
distinct punctuation character can also delete the preceding character.
The check uses real browser DOM text and keyboard events, covers textarea
and contenteditable surfaces, successive suffix corrections, Enter and
Shift+Enter. It does not rely only on recorded wtype arguments.

For the full speech test, focus an empty fixture input containing
`PREEXISTING: `, then run `../voxtype-streaming/daemon_smoke.py` with
`WAYLAND_DISPLAY` pointing to that same isolated socket and
`VOXTYPE_TEST_REAL_WTYPE=~/.local/libexec/voxtype/wtype` (expand `~` when
setting the environment). The normal smoke test records commands only;
this optional mode forwards them to the private compositor. It rejects the
desktop's runtime socket directory. Verify the browser's final input as
well as the smoke test's output.
