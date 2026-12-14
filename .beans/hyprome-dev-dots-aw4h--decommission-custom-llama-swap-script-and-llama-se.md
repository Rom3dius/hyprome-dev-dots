---
# hyprome-dev-dots-aw4h
title: Decommission custom llama-swap script and llama-server user service
status: completed
type: task
priority: normal
created_at: 2026-12-14T15:34:04Z
updated_at: 2026-12-14T15:34:04Z
parent: hyprome-dev-dots-76wt
---

## Goal

Remove the old custom llama-swap/llama-server setup from the machine (user-level files/services only).

## What was done (2026-12-14)

- Confirmed old state: llama-server.service was a disabled/inactive user unit (~/.config/systemd/user/llama-server.service) running llama-server inside distrobox hyprome-dev-distrobox-quadlet (BindsTo=mcp-servers.service, port 1337, 0.0.0.0). ~/.local/bin/llama-swap was a custom Bash profile switcher. Config lived in ~/.config/llama-server/{env,profiles,webui-config.json}.
- `systemctl --user disable --now llama-server.service` (was already disabled/inactive).
- `systemctl --user disable hyprome-dev.service` to stop autostart (quadlet file ~/.config/containers/systemd/hyprome-dev.container intentionally kept).
- Removed: ~/.local/bin/llama-swap, ~/.config/systemd/user/llama-server.service, ~/.config/llama-server/ (env, profiles, webui-config.json).
- `systemctl --user daemon-reload`.

## Acceptance criteria

- [x] ~/.local/bin/llama-swap removed.
- [x] ~/.config/systemd/user/llama-server.service removed.
- [x] ~/.config/llama-server/ removed.
- [x] hyprome-dev.service autostart disabled; hyprome-dev.container quadlet file still present.
- [x] `systemctl --user daemon-reload` completed.

## Notes

- mcp-servers.kube/mcp-servers.yaml and other container quadlets in ~/.config/containers/systemd/ were not removed (not part of the llama-swap setup).
- The hyprome-dev distrobox container itself was not deleted; only its systemd autostart was disabled.
