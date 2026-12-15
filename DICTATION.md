# Voice dictation

Voxtype records the default microphone and types the transcript in the focused
application. It sends audio only to `http://127.0.0.1:1337/v1/audio/transcriptions`:
llama-swap starts and manages FastFlowLM, which runs `whisper-v3:turbo` on
the AMD XDNA2 NPU. There is no cloud transcription or local CPU Whisper model.
Qwen continues using the Vulkan GPU and is not evicted when dictating.

Apply these dotfiles with yadm, then run:

```sh
~/.local/bin/install-local-inference
sudo ~/.local/bin/setup-npu-memlock  # once, if the NPU memory limit is too low
~/.local/bin/setup-local-inference
systemctl --user restart llama-swap
~/.local/bin/setup-voxtype
hyprctl reload
```

The installer builds pinned Voxtype 1.3.2 with the tracked remote-streaming
patch and installs upstream FastFlowLM 1.0.16 under `~/.local/share`, with
explicit symlinks in `~/.local/bin`. The first Voxtype build requires Podman
or Docker and downloads a Rust toolchain and build dependencies in an Ubuntu
22.04 container. Subsequent installs reuse the build while its inputs match.
It also builds a private keyboard helper under `~/.local/libexec/voxtype`;
Voxtype's service and hold-to-submit helper use it without replacing the
system's `wtype` command.
It works on
Fedora Atomic without waiting for a new image or layering an RPM. FastFlowLM's
portable archive includes XRT and its XDNA plugin. The host still needs an
XDNA2 NPU, working `amdxdna` driver and firmware 1.1.0.0 or later. This laptop
has kernel 7.2.9, driver 0.10 and firmware 1.1.2.64.

`setup-npu-memlock` changes only the invoking user's PAM limits and systemd user
manager allowance, and raises the running manager's limit. Restart llama-swap
afterwards so new backend processes inherit it. A shell opened before setup
may still report the old limit; validate in a new user service:

```sh
systemd-run --user --wait --pipe -p LimitMEMLOCK=infinity ~/.local/bin/flm validate
```

`setup-voxtype` downloads roughly 653 MB of Whisper model files into
`~/.config/flm/models/Whisper-V3-Turbo-NPU2`, disables legacy hyprvoice units,
and enables the graphical-session Voxtype service. It does not launch a
separate FLM service: llama-swap owns startup, health checks and shutdown.
llama-swap preloads Whisper and keeps it resident so ordinary dictation does
not wait for NPU model startup. The first session immediately after starting
the proxy may still include initialization time.

Tap **Super+V** to record: text appears while you speak, and later passes
correct provisional words. Tap again to finish without sending, and wait for
the final words before moving the cursor or changing focus.
Super+V starts on key press and always toggles live dictation, even if held.
Releasing the keys does not select a different mode or submit text.
Open settings with `~/.local/bin/voxtype configure` or the tray menu.

Stopping the microphone and finishing transcription are separate steps.
Long recordings may keep revising text after the first stop tap. If you
want to stop waiting, tap **Super+V again**: this resets dictation, keeps text
already typed, and discards pending words. Once finalization finishes normally, Super+V starts
a new recording as usual. Recovery restarts only Voxtype and has a three-second
service shutdown limit; the chat and NPU model services stay running.

Live words and revisions use a small patch against upstream commit
`7e856650c75f0a04ca3218be4c3562c85c61fa69`. It enables Voxtype's existing
sliding-window engine for the remote backend. It checks for new audio every
0.35 seconds, beginning after at least 0.3 seconds of audio. Requests run
serially, so inference speed still determines how quickly words appear.
Remote revisions retain recent speech and use Whisper's segment timestamps
to retire completed utterances when the buffer reaches a 16-second target.
The latest several seconds remain revisable. Completed segments become
stable without matching text against earlier phrases, which avoids duplication
when speech repeats. A long unbroken segment can exceed the target; missing,
overlapping or mismatched timestamps retain audio rather than discard words.
Stopping reuses the last inference when there is no new audio to transcribe.
The private keyboard helper keeps its 50 ms initialization wait, but the extra
300 ms per-update delay is disabled and key events use shorter spacing.
Measurements and remaining performance work are tracked in
[bean bmjr](.beans/hyprome-dev-dots-bmjr--reduce-long-recording-latency-in-remote-npu-live-d.md).
Keep the cursor and focus in place while dictating.
The helper retains its legacy `press`/`release` actions for custom
hold-to-submit bindings, but they are not assigned to Super+V. Automatically
choosing tap or hold after 300 ms proved unreliable: a tap could become a
silent private-file recording if release arrived late or was missed.

If live words run together, check that the service's PATH starts with
`~/.local/libexec/voxtype` and run `~/.local/bin/install-local-inference voxtype`
followed by `systemctl --user daemon-reload` and `systemctl --user restart voxtype`.
The system's wtype 0.4 maps the first distinct character to physical Escape;
live suffixes usually start with a space, which editors handling Escape can
swallow. Its generated keycodes can also turn punctuation into Backspace.
The private helper pins upstream's printable-keycode fix at commit
`4b9cc29664f178cf380ccfe7f98405d38dffda3c`, with a small patch preserving real
Backspace/Enter/Shift keycodes and allowing the new keyboard to initialize.
See [the upstream report](https://github.com/atx/wtype/issues/71) and the
actual-browser regression fixture under
`.local/share/local-inference/voxtype-keyboard`.

The patch, container definition and real-time speech smoke test are tracked
under `.local/share/local-inference/voxtype-streaming`. Run
`~/.local/bin/build-voxtype-streaming` to build/install it separately. The
source archive is checksum-pinned, Cargo uses its lockfile, and the installed
directory includes a fingerprint of the source revision, patch and build
inputs. Bootstrap installs this build so it cannot silently revert to stock
Voxtype, whose remote backend does not support streaming.

Voxtype follows the system default microphone. On Framework Laptop 13 AMD
Ryzen AI 300 machines, setup installs a user WirePlumber rule disabling UCM for
the HDA card: the analog profiles expose the internal microphone independently
of headphone presence. WirePlumber restarts only when this rule changes.
See the [Framework microphone report](https://community.frame.work/t/internal-dmic-silent-on-framework-13-amd-ryzen-ai-9-hx-370-confirmed-kernel-level-bug-filed-upstream/84983).
To undo it, remove
`~/.config/wireplumber/wireplumber.conf.d/51-framework-ai300-microphone.conf`
and restart WirePlumber.

Diagnostics (see also [LOCAL-INFERENCE.md](LOCAL-INFERENCE.md)):

```sh
systemctl --user status voxtype llama-swap
journalctl --user -u voxtype -u llama-swap -n 60
~/.local/bin/voxtype status
pactl get-default-source
curl -fsS http://127.0.0.1:1337/v1/models
# Exercise Voxtype -> llama-swap -> FLM using a known 16 kHz mono WAV:
~/.local/bin/voxtype transcribe /path/to/speech.wav
```

Upstream contracts: [Voxtype remote configuration](https://github.com/peteonrails/voxtype/blob/v1.3.2/docs/CONFIGURATION.md),
[Voxtype's local-only streaming guard](https://github.com/peteonrails/voxtype/blob/v1.3.2/src/transcribe/mod.rs),
[FastFlowLM Linux requirements](https://fastflowlm.com/docs/install_lin/),
[FastFlowLM CLI](https://fastflowlm.com/docs/instructions/cli/).
