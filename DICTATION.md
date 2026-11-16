# Voice dictation

Hyprome installs Voxtype 1.2.2 as a native RPM built from the checksum-pinned upstream
AVX2 binary at image build time. It also provides `wtype` and `pipewire-alsa`. No Homebrew package
or runtime binary download is needed.

After updating the image and applying these dotfiles, run
`~/.local/bin/setup-voxtype` (also run by `yadm bootstrap`). This downloads the
local Whisper `small.en` model if missing, disables legacy hyprvoice units,
and enables the Voxtype graphical-session service.

Tap **Super+V** to record, speak, then tap again to insert the completed transcript without sending.
Alternatively, hold **Super+V** for 300 ms, then speak; releasing it inserts the completed transcript
and presses Enter in the focused application. If already recording in toggle
mode, the next press stops that recording without submitting. The press is
consumed so V does not leak into the text field. Open settings with `voxtype configure` or the tray menu.

Voxtype follows the system default microphone. Change inputs in audio settings.
On Framework Laptop 13 AMD Ryzen AI 300 machines, setup installs a user-scoped
WirePlumber rule disabling UCM for the HDA card: the stock profiles can select
a broken digital microphone when headphones are unplugged. The analog profiles
expose the internal mic without depending on headphone presence. Setup restarts
WirePlumber once when the rule changes, briefly interrupting audio.

This workaround follows the [Framework microphone report](https://community.frame.work/t/internal-dmic-silent-on-framework-13-amd-ryzen-ai-9-hx-370-confirmed-kernel-level-bug-filed-upstream/84983).
To undo it, remove
`~/.config/wireplumber/wireplumber.conf.d/51-framework-ai300-microphone.conf`
and restart `wireplumber` with `systemctl --user restart wireplumber`.

Diagnostics:

```sh
systemctl --user status voxtype
journalctl --user -u voxtype -n 40
voxtype status
pactl get-default-source
```

Models remain under `~/.local/share/voxtype/models`; these are not tracked.
The service uses `/usr/bin/voxtype` explicitly so a leftover trial binary in
`~/.local/bin` cannot shadow the packaged version.

Live Whisper streaming is currently disabled: testing with `small.en` on the
laptop CPU produced excessive delay and missing spaces. Toggle mode inserts
the completed transcript after the second tap. Hold mode routes output to a
private runtime file so nothing is typed while the keys are down; on release, a successful nonempty
transcript is inserted and submitted. Failed/empty recordings never submit.
