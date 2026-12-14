---
# hyprome-dev-dots-4vqp
title: Run Voxtype transcription through llama-swap and FastFlowLM NPU
status: completed
type: feature
created_at: 2026-12-14T16:42:58Z
updated_at: 2026-12-14T16:42:58Z
parent: hyprome-dev-dots-76wt
---

## Result

The dotfiles now reproduce Voxtype 1.3.2 -> llama-swap v282 on loopback:1337
-> FastFlowLM 1.0.16 -> whisper-v3:turbo on this Framework AI 300 NPU.
Pinned, SHA256-verified upstream user-local installs avoid an OS image update.
The deployed Qwen config and proxy unit are tracked; the obsolete distrobox
llama-server unit is removed. Qwen and Whisper coexist without eviction.

## Verification (2026-12-14)

- [x] FastFlowLM validate passes in a user service: amdxdna 0.10, firmware
  1.1.2.64, memlock infinity, aie2p.
- [x] The root helper persists per-user PAM and user-manager memlock limits;
  llama-swap.service explicitly requests LimitMEMLOCK=infinity.
- [x] Voxtype and llama-swap enabled and active; Hyprland has Super+V press
  and release bindings and no config errors.
- [x] Voxtype transcribed upstream whisper.cpp's 11-second JFK WAV through
  the proxy correctly: 3.81 seconds cold, 2.06 seconds warm.
- [x] FLM process holds /dev/accel/accel0 open and loads the XDNA XRT plugin.
- [x] Qwen chat completion succeeds; /running lists Qwen and Whisper ready
  together. Explicit Whisper unload followed by transcription respawns FLM.
- [x] Eight regression tests cover checksum rejection, corrupt-cache recovery,
  nested archive layout, repeat installs/backups and safe submit behavior.
- [x] Config validation, systemd unit verification and shell syntax pass.

See DICTATION.md and LOCAL-INFERENCE.md for setup and upstream references.
Remote cursor streaming is an explicit follow-up, not claimed by this setup.
