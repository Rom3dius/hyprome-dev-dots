---
# hyprome-dev-dots-76wt
title: Switch local LLM serving to upstream llama-swap proxy
status: completed
type: epic
priority: normal
created_at: 2026-12-14T15:33:55Z
updated_at: 2026-12-14T15:33:55Z
---

## Goal

Replace the local custom llama-swap profile-switcher + distrobox-bound llama-server user service with the upstream llama-swap proxy (github.com/mostlygeek/llama-swap) running as a persistent user systemd service, serving the Qwen-AgentWorld-35B-A3B model.

## Context (2026-12-14)

The machine (hyprome / Fedora Atomic, AMD 890M iGPU, Vulkan/RADV) previously had:
- ~/.local/bin/llama-swap — a custom Bash script that switched model profiles by writing ~/.config/llama-server/env and restarting llama-server.service.
- ~/.config/systemd/user/llama-server.service — disabled user unit that ran /home/linuxbrew/.linuxbrew/bin/llama-server inside the distrobox hyprome-dev-distrobox-quadlet (quadlet ~/.config/containers/systemd/hyprome-dev.container), bound to mcp-servers.service, listening on 0.0.0.0:1337.
- ~/.config/llama-server/{env,profiles,webui-config.json} — profile/env config.

This was decommissioned and replaced with the upstream llama-swap proxy + a native host llama-server build.

## Decisions

- Use upstream llama-swap proxy (v282) instead of the custom script (hot-swap/proxy model, OpenAI-compatible endpoint).
- Install a native host llama.cpp Vulkan build so the service does not depend on the distrobox (the distrobox quadlet was disabled from autostart per request).
- Keep the endpoint at http://127.0.0.1:1337/v1 for agent use (local-only, not 0.0.0.0).
- Enable user lingering so the service persists across logouts/boots.
- Model: Qwen-AgentWorld-35B-A3B UD-Q4_K_XL from the local HF cache (downloaded by llama.cpp).

## Acceptance criteria

- [x] Old custom llama-swap script, llama-server user unit, and ~/.config/llama-server/ config removed.
- [x] hyprome-dev.service autostart disabled (quadlet file kept).
- [x] Upstream llama-swap binary installed and configured.
- [x] llama-swap.service enabled, active, and persists (linger enabled).
- [x] Chat completion against qwen-agentworld-35b via http://127.0.0.1:1337/v1 succeeds.

## Reproducibility follow-through (2026-12-14)

The deployed llama-swap configuration and unit are now tracked in dotfiles;
`llama-server.service` is removed here too, so bootstrap cannot restore it.
`install-local-inference` installs pinned, checksum-verified upstream host
binaries for llama.cpp, llama-swap, Voxtype and FastFlowLM without an image
update. `setup-local-inference` disables the obsolete services and enables the
proxy. See LOCAL-INFERENCE.md for versions, model cache prerequisites and checks.
