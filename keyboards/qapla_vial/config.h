// SPDX-License-Identifier: GPL-2.0-or-later
// QAP'LA keyboard definition
// Maps a standard 104-key keyboard via evdev
#pragma once

// Matrix dimensions: we use a 16x16 matrix = 256 positions
// Each evdev keycode maps to (row, col) = (code/16, code%16)
#define MATRIX_ROWS 16
#define MATRIX_COLS 16

// EEPROM: custom file-backed driver (generous — it's just a file on disk)
#define EEPROM_SIZE 16384

// VIA/Vial dynamic keymap config
#define DYNAMIC_KEYMAP_LAYER_COUNT 4

// Vial
#define VIAL_KEYBOARD_UID {0x52, 0xFA, 0x4E, 0x54, 0x1C, 0xA8, 0xA4, 0xA6}
#define VIAL_INSECURE

