---
# hyprome-dev-dots-cla0
title: Configure llama-swap for Qwen-AgentWorld and enable persistent user service
status: completed
type: task
priority: normal
created_at: 2026-12-14T15:34:29Z
updated_at: 2026-12-14T15:34:29Z
parent: hyprome-dev-dots-76wt
---

## Goal

Configure upstream llama-swap to serve the Qwen-AgentWorld model and run it as a persistent user systemd service.

## What was done (2026-12-14)

- Created ~/.config/llama-swap/config.yaml (validated with `llama-swap -config ... -validate` => 1 model).
  - Model id: qwen-agentworld-35b (aliases: qwen-agentworld, agentworld)
  - Model path (HF cache, downloaded by llama.cpp): /home/romedius/.cache/huggingface/hub/models--unsloth--Qwen-AgentWorld-35B-A3B-GGUF/snapshots/3a305abf5cfd119ee999dfe929c433746edd8d63/Qwen-AgentWorld-35B-A3B-UD-Q4_K_XL.gguf
  - cmd: /home/romedius/.local/bin/llama-server --host 127.0.0.1 --port ${PORT} --model <path> --ctx-size 131072 --n-gpu-layers 999 -fa on --cache-type-k q4_0 --cache-type-v q4_0
- Created ~/.config/systemd/user/llama-swap.service:
  - ExecStart=%h/.local/bin/llama-swap -config %h/.config/llama-swap/config.yaml -listen 127.0.0.1:1337 -watch-config
  - Restart=on-failure, WantedBy=default.target
- `systemctl --user daemon-reload && systemctl --user enable --now llama-swap.service`
- Enabled linger: `loginctl enable-linger romedius` (was no; now yes) for persistence across logouts/boots.

## Verification

- [x] `llama-swap -config ... -validate` => config valid (1 model).
- [x] `systemctl --user status llama-swap.service` => active (running), enabled.
- [x] `GET http://127.0.0.1:1337/v1/models` lists qwen-agentworld-35b (unloaded until requested).
- [x] `POST http://127.0.0.1:1337/v1/chat/completions` (model qwen-agentworld-35b) triggered on-demand load and returned a valid OpenAI-compatible response (model b13267-fe1563f36). Response included reasoning_content tokens (thinking model); test used small max_tokens so visible content was empty but completion was successful.

## Notes

- Endpoint for agents: http://127.0.0.1:1337/v1 (OpenAI-compatible). Default listen is local-only (127.0.0.1), unlike the old 0.0.0.0 binding.
- The model path points at a specific HF cache snapshot hash; if the cache is cleaned/re-downloaded, update the path in config.yaml (watch-config will reload).
- The old model-specific --spec-type draft-mtp flag was not carried over (it was noted as specific to the previous qwen3.8 GGUF); re-evaluate if AgentWorld GGUF ships an MTP draft head.
