# mughwI' — QMK + Vial as a Linux Process

mughwI' (Klingon: *warrior*) runs [Vial](https://get.vial.today/)-enabled QMK
firmware as a Linux userspace process. It grabs your physical keyboard via
evdev, processes keystrokes through QMK's full feature set, and outputs via a
virtual keyboard — making any USB keyboard fully programmable with live Vial
GUI remapping.

This is the Vial-native variant built on [vial-qmk](https://github.com/vial-kb/vial-qmk).
For the upstream QMK version (with Windows/macOS support), see
[QAP'LA](https://github.com/marfrit/qmk_firmware/tree/qapla).

```
┌──────────────┐     ┌──────────┐     ┌──────────────┐
│ Physical KB   │────▶│ mughwI'  │────▶│ Virtual KB    │
│ (evdev grab)  │     │ (QMK +   │     │ (uinput)      │
└──────────────┘     │  Vial)   │     └──────────────┘
                     └────┬─────┘
                          │
                     ┌────▼────┐
                     │  Vial   │
                     │  GUI    │
                     │ (UHID)  │
                     └─────────┘
```

## Quick Start

```sh
# Build (uses vial-qmk build system)
make qapla_vial:default

# Run (auto-detects keyboards)
sudo ./qapla_vial_default.elf

# Run with a specific device
sudo QAPLA_EVDEV=/dev/input/event3 ./qapla_vial_default.elf

# Open Vial GUI — your keyboard appears automatically
```

## Building

mughwI' uses the vial-qmk build system with `MCU = linux`:

```sh
# Build
make qapla_vial:default

# The output is an ELF binary: qapla_vial_default.elf
```

### Cross-compilation

```sh
make qapla_vial:default CC=aarch64-linux-gnu-gcc
```

## Running

### Permissions

mughwI' needs access to:

| Device | Access | Purpose |
|--------|--------|---------|
| `/dev/input/event*` | read | Grab the physical keyboard |
| `/dev/uinput` | write | Create the virtual keyboard |
| `/dev/uhid` | read/write | Vial GUI communication |

Run as root, or install the udev rules for non-root operation.

### udev Rules

Create `/etc/udev/rules.d/99-qapla.rules`:

```
# uinput: allow input group to create virtual input devices
KERNEL=="uinput", SUBSYSTEM=="misc", MODE="0660", GROUP="input"

# uhid: allow input group to create virtual HID devices (for Vial)
KERNEL=="uhid", SUBSYSTEM=="misc", MODE="0660", GROUP="input"
```

Then:

```sh
sudo udevadm control --reload-rules && sudo udevadm trigger
sudo usermod -aG input $USER
# Log out and back in
```

### systemd Service

Create `~/.config/systemd/user/mughwi.service`:

```ini
[Unit]
Description=mughwI' — QMK+Vial keyboard remapper

[Service]
Type=simple
ExecStart=/usr/local/bin/mughwi
Restart=on-failure
RestartSec=3
#Environment=QAPLA_EVDEV=/dev/input/event3

[Install]
WantedBy=default.target
```

```sh
sudo install -m 755 qapla_vial_default.elf /usr/local/bin/mughwi
systemctl --user daemon-reload
systemctl --user enable --now mughwi
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `QAPLA_EVDEV` | *(auto-detect)* | Comma-separated evdev device paths. Example: `/dev/input/event3,/dev/input/event4`. When unset, scans all `/dev/input/event*` and grabs devices with `KEY_A` capability. Supports multi-interface keyboards (up to 8 devices). |

## EEPROM (Persistent Storage)

Vial keymap changes, macros, and settings persist in:

```
~/.config/qapla/eeprom.bin
```

Fallback (no `$HOME`): `/tmp/qapla_eeprom.bin`

The file is 16 KB. Delete it to reset to the default keymap.
The directory is created automatically on first run.

## Vial GUI

mughwI' creates a UHID device that Vial discovers automatically:
- Device name: "QAP'LA mughwI'"
- Serial: `vial:f64c2b3c`
- 4 dynamic keymap layers

1. Start mughwI'
2. Open [Vial](https://get.vial.today/) (v0.7+)
3. Your keyboard appears — remap keys, configure layers, set macros, combos, tap-dance

All changes are saved to the EEPROM file and persist across restarts.

## Keyboard Layout

The default keymap is an ISO 105-key identity mapping. The 16×16 matrix
maps evdev keycodes directly: position `(row, col) = (keycode / 16, keycode % 16)`.

This means every key passes through unchanged by default. Add layers in
Vial to customize.

## QMK Features

| Feature | Status |
|---------|--------|
| Layers (up to 4) | ✓ |
| Macros | ✓ (via Vial) |
| Tap-Dance | ✓ |
| Combos | ✓ |
| Key Overrides | ✓ |
| Mouse Keys | ✓ |
| Dynamic Keymaps | ✓ (Vial live editing) |
| Consumer/System keys | ✗ (not forwarded) |
| NKRO | ✗ (6KRO) |
| LED feedback | ✗ (not forwarded to physical KB) |

## Differences from QAP'LA

| | mughwI' | QAP'LA |
|---|---------|--------|
| Base | vial-qmk | upstream QMK |
| Vial GUI | ✓ native | ✓ via VIA compat |
| Platforms | Linux only | Linux, Windows, macOS |
| Vial features | Full (macros, combos, tap-dance, key overrides) | VIA subset |
| Repo | Fork of vial-kb/vial-qmk | Fork of qmk/qmk_firmware |

Use mughwI' if you want the full Vial experience on Linux.
Use QAP'LA if you need Windows/macOS support.

## License

GPL-2.0-or-later (same as QMK/vial-qmk)
