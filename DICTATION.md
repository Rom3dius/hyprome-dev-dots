# Voice dictation

Voxtype records the default microphone and types the transcript in the focused
application. It sends audio only to `http://127.0.0.1:1337/v1/audio/transcriptions`:
llama-swap starts FastFlowLM on demand, and FastFlowLM runs `whisper-v3:turbo` on
the AMD XDNA2 NPU. There is no cloud transcription or local CPU Whisper model.
Qwen continues using the Vulkan GPU and is not evicted when dictating.

Apply these dotfiles with yadm, then run:

```sh
~/.local/bin/setup-local-inference
sudo ~/.local/bin/setup-npu-memlock  # once, if the NPU memory limit is too low
systemctl --user restart llama-swap
~/.local/bin/setup-voxtype
hyprctl reload
```

The installer uses pinned upstream Voxtype 1.3.2 and FastFlowLM 1.0.16 binaries
under `~/.local/share`, with explicit symlinks in `~/.local/bin`. It works on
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
After five minutes idle the Whisper backend unloads; the next transcription
starts it again. The first request includes model startup time.

Tap **Super+V** to record, speak, then tap again to insert text without sending.
Hold **Super+V** for 300 ms, then speak; releasing inserts the successful,
nonempty transcript and presses Enter. Starting hold mode writes to a private
runtime file; no synthetic keys are sent while the shortcut is held.
Failed or empty recordings never submit. Stopping a tap recording never
submits. Open settings with `~/.local/bin/voxtype configure` or the tray menu.

**Live words and revisions are not enabled in this path.** Voxtype 1.3.2's remote
Whisper backend transcribes after recording stops. Its `streaming` setting is
restricted to local backends, so setting it to true cannot provide live NPU
transcription through HTTP. A follow-up bean records the required remote
sliding-window streaming support in [bean nvey](.beans/hyprome-dev-dots-nvey--add-live-remote-npu-dictation-with-cursor-revision.md); that work must preserve tap-mode revisions
and keep hold-mode typing deferred until release.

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
