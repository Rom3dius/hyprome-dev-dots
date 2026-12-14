---
# hyprome-dev-dots-7biy
title: Install native llama.cpp Vulkan build and upstream llama-swap binary
status: completed
type: task
priority: normal
created_at: 2026-12-14T15:34:14Z
updated_at: 2026-12-14T15:34:14Z
parent: hyprome-dev-dots-76wt
---

## Goal

Install a host-native llama-server (Vulkan) and the upstream llama-swap proxy binary so the setup does not depend on the distrobox.

## What was done (2026-12-14)

- Installed native llama.cpp Vulkan build (b13267, commit fe1563f36) from https://github.com/ggml-org/llama.cpp/releases/download/b13267/llama-b13267-bin-ubuntu-vulkan-x64.tar.gz.
  - Extracted to ~/.local/share/llama.cpp/llama-b13267-vulkan/
  - Symlinked ~/.local/bin/llama-server -> ~/.local/share/llama.cpp/llama-b13267-vulkan/llama-server
  - Symlinked ~/.local/bin/llama-cli -> ~/.local/share/llama.cpp/llama-b13267-vulkan/llama-cli
  - Verified: `llama-server --version` reports version 1.1.1-dev (build 13267).
- Installed upstream llama-swap proxy v282 (d7950a9) from https://github.com/mostlygeek/llama-swap/releases/download/v282/llama-swap_282_linux_amd64.tar.gz.
  - Installed to ~/.local/bin/llama-swap (mode 0755).
  - Verified: `llama-swap --version` reports v282.

## Acceptance criteria

- [x] ~/.local/bin/llama-server runs on host and reports b13267.
- [x] ~/.local/bin/llama-swap runs on host and reports v282.
- [x] No dependency on the hyprome-dev distrobox for running llama-server.

## Notes

- The distrobox brew llama-server (b10050) was not portable to host (homebrew-linked shared libs), so a native Vulkan release build was used instead.
- Machine GPU is AMD 890M (RADV Vulkan) on hyprome/Fedora Atomic; Vulkan build chosen to match.
