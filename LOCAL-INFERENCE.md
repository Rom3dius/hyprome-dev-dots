# Local inference

`~/.local/bin/setup-local-inference` installs checksum-pinned upstream binaries
under `~/.local/share`, links them into `~/.local/bin`, disables the obsolete
`llama-server.service` and distrobox autostart, and enables `llama-swap.service`.
It is also called by `yadm bootstrap`. Downloads are cached and repeated installs
reuse the verified version. It needs Python 3.12+ and Linux x86-64 with AVX2.
No RPM layering, Homebrew runtime, or distrobox is required.

Pinned versions: llama-swap v282, llama.cpp b13267 (Vulkan), Voxtype 1.3.2
(container-built remote-streaming patch), and FastFlowLM 1.0.16 (portable XRT
build with audio). The first Voxtype build requires Podman or Docker; its
source commit, archive SHA256, Rust toolchain and Ubuntu image are pinned.
Voxtype also builds a checksum-pinned private wtype helper for safe live text
and revision keys in Chromium/Electron editors. Only dictation uses that
helper; `/usr/bin/wtype` remains managed by the OS.
Other binary SHA256 digests
come from each upstream GitHub release asset. Bump versions and digests together
in `install-local-inference`. Existing regular binaries are preserved as
`*.pre-local-inference` before replacement; binaries and model weights are never
committed to this dotfiles repository.

The proxy listens only on `http://127.0.0.1:1337`, with the OpenAI-compatible
API at `/v1`. Qwen's model ID is `qwen-agentworld-35b`; `qwen-agentworld` and
`agentworld` are aliases. The tracked configuration preserves the deployed
131072-token context, Vulkan offload and quantized KV cache.

Qwen's GGUF must already exist at the Hugging Face cache snapshot named in
`.config/llama-swap/config.yaml`. This is the previously downloaded model;
setup does not download its large weights. If the snapshot changes, update that
path. Run `loginctl enable-linger "$USER"` once for service persistence after
logout (already enabled on this laptop).

```sh
~/.local/bin/llama-swap -config ~/.config/llama-swap/config.yaml -validate
systemctl --user status llama-swap
curl -fsS http://127.0.0.1:1337/v1/models
journalctl --user -u llama-swap -n 50
```

Upstream references: [llama-swap configuration](https://github.com/mostlygeek/llama-swap/blob/v282/docs/config.example.yaml),
[FastFlowLM Linux installation](https://fastflowlm.com/docs/install_lin/),
[Voxtype remote backend](https://github.com/peteonrails/voxtype/blob/v1.3.2/docs/CONFIGURATION.md).

Speech uses model ID `whisper-v3:turbo` on the same proxy, via
`POST /v1/audio/transcriptions`. The proxy spawns `flm serve --asr
whisper-v3:turbo` on an assigned loopback port and checks `/health`. Qwen and
Whisper share a group with swapping disabled, so speech leaves the chat model
running. Whisper requests are serialized, the cold-start health timeout is
180 seconds. Whisper is preloaded and has no idle eviction so live dictation
can start promptly; llama-swap still owns its process lifecycle. See [DICTATION.md](DICTATION.md)
for host NPU setup, shortcut behavior and the remote-streaming build.
Live transcription retires completed audio using Whisper segment timestamps
and keeps recent speech revisable, with a 16-second buffer target. Invalid
timestamps retain the original audio safely; inference requests remain serial.
