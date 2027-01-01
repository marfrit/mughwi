# mughwI' — QMK + Vial as a Linux Process

mughwI' (Klingon: *translator*) runs [Vial](https://get.vial.today/)-enabled QMK
firmware as a Linux userspace process. It grabs your physical keyboard via
`evdev`, processes keystrokes through QMK's full feature set, and outputs via a
virtual `uinput` keyboard — making any USB keyboard fully programmable with live
Vial GUI remapping.

This is the Vial-native variant built on [vial-qmk](https://github.com/vial-kb/vial-qmk).
For the upstream QMK version (Linux VIA + Windows support), see
[QAP'LA](https://github.com/marfrit/qmk_firmware/tree/qapla).

```
┌──────────────┐     ┌──────────┐     ┌──────────────┐
│ Physical KB  │────▶│ mughwI'  │────▶│ Virtual KB   │
│ (evdev grab) │     │ (QMK +   │     │ (uinput)     │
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

# Run (auto-detects keyboards across /dev/input/event*)
sudo ./qapla_vial_default.elf

# Run with specific device(s)
sudo QAPLA_EVDEV=/dev/input/event3 ./qapla_vial_default.elf

# Open Vial GUI — your keyboard appears automatically
```

## Building

mughwI' uses the vial-qmk build system with `MCU = linux`:

```sh
make qapla_vial:default
# Produces: qapla_vial_default.elf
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
| `/dev/input/event*` | read | Grab physical keyboards |
| `/dev/uinput` | write | Create virtual keyboard (aborts before grab if unavailable) |
| `/dev/uhid` | read/write | Create virtual Vial raw HID device |
| `/dev/hidraw*` (`1209:4b42`) | read/write | Allow non-root Vial GUI / WebHID to talk to mughwI' |

Run as root, or install the udev rules for non-root operation.

### udev Rules

Create `/etc/udev/rules.d/99-qapla.rules`:

```
# uinput: allow input group to create virtual input devices
KERNEL=="uinput", SUBSYSTEM=="misc", MODE="0660", GROUP="input"

# uhid: allow input group to create virtual HID devices (for Vial)
KERNEL=="uhid", SUBSYSTEM=="misc", MODE="0660", GROUP="input"

# hidraw: allow desktop user / input group to access mughwI's virtual raw HID device (for Vial GUI / WebHID)
KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1209", ATTRS{idProduct}=="4b42", MODE="0660", GROUP="input", TAG+="uaccess"
```

Then:

```sh
sudo udevadm control --reload-rules && sudo udevadm trigger
sudo usermod -aG input $USER
# Log out and back in
```

### Security Note (`VIAL_INSECURE`)

`keyboards/qapla_vial/config.h` enables `VIAL_INSECURE` so Vial can edit keymaps
and macros without a physical hardware unlock combo. Because any local process
(or WebHID origin granted permission) that can open the `1209:4b42` `/dev/hidraw*`
node can reprogram keys and inject macros, restrict `hidraw` access to trusted
local desktop sessions (e.g., `TAG+="uaccess"` rather than `MODE="0666"`).

### systemd User Service

Create `~/.config/systemd/user/mughwi.service`:

```ini
[Unit]
Description=mughwI' — QMK+Vial keyboard remapper
Documentation=https://github.com/marfrit/mughwi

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
| `QAPLA_EVDEV` | *(auto-detect)* | Comma-separated evdev device paths (e.g., `/dev/input/event3,/dev/input/event4`). When unset, dynamically scans all `/dev/input/event*` entries (including `event32+`) and grabs keyboards with `KEY_A` capability (up to 8 devices). |

## EEPROM (Persistent Storage)

Vial keymap changes, macros, combos, tap-dance, and settings persist atomically
(temp file + `fsync` + `rename`, mode `0600`) in:

```
$XDG_CONFIG_HOME/qapla/eeprom_vial.bin   (or ~/.config/qapla/eeprom_vial.bin)
```

Using `eeprom_vial.bin` keeps Vial storage isolated from upstream QAP'LA's
`eeprom.bin`. If no user config directory can be resolved, EEPROM operates
in-memory only (no `/tmp` fallback). Delete the file to reset to defaults.
The file is 16 KB (`EEPROM_SIZE`).

## Vial GUI

mughwI' creates a UHID device that Vial discovers automatically:
- Device name: `"QAP'LA mughwI'"`
- Serial: `vial:f64c2b3c`
- 4 dynamic keymap layers

1. Start mughwI'
2. Open [Vial](https://get.vial.today/) (v0.7+)
3. Your keyboard appears — remap keys, configure layers, set macros, combos, tap-dance

All changes are saved atomically to the EEPROM file and persist across restarts.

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
| Mouse Keys (move, wheel, hwheel, buttons 1–5) | ✓ |
| Dynamic Keymaps | ✓ (Vial live editing) |
| Consumer/System keys | ✗ (not forwarded) |
| NKRO | ✗ (6KRO) |
| LED feedback | ✗ (not forwarded to physical KB) |

## Testing

```sh
python3 keyboards/qapla_vial/tests/run_tests.py
```

## Differences from QAP'LA

| | mughwI' | QAP'LA |
|---|---------|--------|
| Base | vial-qmk | upstream QMK |
| GUI protocol | Vial (native) | VIA only |
| Platforms | Linux | Linux, Windows (macOS WIP) |
| Vial features | Full (macros, combos, tap-dance, key overrides) | VIA subset |
| Repo | [marfrit/mughwi](https://github.com/marfrit/mughwi) | [marfrit/qmk_firmware (qapla)](https://github.com/marfrit/qmk_firmware/tree/qapla) |

Use mughwI' if you want the full Vial experience on Linux.
Use QAP'LA if you need Windows support or upstream QMK.

## License

GPL-2.0-or-later (same as QMK/vial-qmk)
