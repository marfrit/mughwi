#!/usr/bin/env python3
"""
Red-first forensic verification test suite for mughwI' (qapla_vial).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FAILURES = []


def check(name: str, cond: bool, detail: str = ""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        FAILURES.append((name, detail))


def strip_c_comments(s: str) -> str:
    s = re.sub(r"//.*", "", s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return s


def test_layout_and_vial_json():
    root_vial = REPO / "keyboards/qapla_vial/vial.json"
    check("P1-4: stale root keyboards/qapla_vial/vial.json removed",
          not root_vial.exists(), "obsolete 74-key root vial.json still exists")

    kj = json.loads((REPO / "keyboards/qapla_vial/keyboard.json").read_text())
    kj_coords = [tuple(k["matrix"]) for k in kj["layouts"]["LAYOUT"]["layout"]]

    vj = json.loads((REPO / "keyboards/qapla_vial/keymaps/default/vial.json").read_text())
    vj_coords = [
        tuple(map(int, item.split(",")))
        for row in vj["layouts"]["keymap"]
        for item in row
        if isinstance(item, str)
    ]

    km_clean = strip_c_comments((REPO / "keyboards/qapla_vial/keymaps/default/keymap.c").read_text())
    m = re.search(r"LAYOUT\((.*?)\)", km_clean, re.S)
    km_keys = re.findall(r"KC_[A-Z0-9_]+", m.group(1)) if m else []

    check("ISO 105-key parity: keyboard.json == vial.json == keymap.c",
          len(kj_coords) == 105 and kj_coords == vj_coords and len(km_keys) == 105 and len(set(kj_coords)) == 105,
          f"kj={len(kj_coords)} vj={len(vj_coords)} km={len(km_keys)}")


def test_linux_c_harness(tmp: Path):
    inc = tmp / "inc"
    inc.mkdir(exist_ok=True)
    for h in ["host.h", "host_driver.h", "report.h", "timer.h", "platform.h"]:
        (inc / h).write_text("/* stub */\n")

    harness = tmp / "test_mughwi_linux.c"
    harness.write_text(r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <linux/uhid.h>
#include <linux/uinput.h>
#include <linux/input.h>

typedef struct { uint8_t mods; uint8_t reserved; uint8_t keys[6]; } report_keyboard_t;
typedef struct { uint8_t mods; uint8_t bits[30]; } report_nkro_t;
typedef struct { uint8_t buttons; int8_t x; int8_t y; int8_t v; int8_t h; } report_mouse_t;
typedef struct { uint8_t report_id; uint16_t usage; } report_extra_t;
#define KEYBOARD_REPORT_KEYS 6
#define RAW_ENABLE 1
#define VIAL_ENABLE 1

typedef struct {
    uint8_t (*keyboard_leds)(void);
    void (*send_keyboard)(report_keyboard_t *);
    void (*send_nkro)(report_nkro_t *);
    void (*send_mouse)(report_mouse_t *);
    void (*send_extra)(report_extra_t *);
    void (*send_raw_hid)(uint8_t *, uint8_t);
} host_driver_t;

void host_set_driver(host_driver_t *d) { (void)d; }
void timer_init(void) {}
static int g_running = 1;
int qapla_running(void) { return g_running; }

static int g_raw_calls = 0;
static uint8_t g_raw_buf[32];
static uint8_t g_raw_len = 0;
void raw_hid_receive(uint8_t *data, uint8_t length) {
    g_raw_calls++;
    g_raw_len = length;
    memcpy(g_raw_buf, data, 32);
}

static int g_fail_uinput = 0;
static int g_fail_grab = 0;
static int g_grab_attempts = 0;
static int g_exit_called = 0;
static int g_exit_code = -1;
static jmp_buf g_exit_jmp;
static int g_use_exit_jmp = 0;

static int mock_open(const char *path, int flags, ...) {
    if (strcmp(path, "/dev/uinput") == 0 && g_fail_uinput) { errno = EACCES; return -1; }
    if (strcmp(path, "/dev/input/mock_kb") == 0) return open("/dev/null", O_RDONLY);
    if (strncmp(path, "/dev/input/event", 16) == 0) { errno = ENOENT; return -1; }
    if (strcmp(path, "/dev/uhid") == 0) { errno = ENOENT; return -1; }
    return open(path, flags);
}
static int mock_ioctl(int fd, unsigned long req, ...) {
    (void)fd;
    if (req == EVIOCGRAB) {
        g_grab_attempts++;
        if (g_fail_grab) { errno = EBUSY; return -1; }
        return 0;
    }
    return 0;
}
static void mock_exit(int c) {
    g_exit_called = 1; g_exit_code = c;
    if (g_use_exit_jmp) longjmp(g_exit_jmp, 1);
    _exit(c);
}

#define open mock_open
#define ioctl mock_ioctl
#define exit mock_exit
#include "tmk_core/protocol/linux/linux.c"
#undef open
#undef ioctl
#undef exit

static void dirty_stack(void) {
    volatile uint8_t junk[256];
    memset((void *)junk, 0xAA, sizeof(junk));
}

int main(void) {
    int fails = 0;

    // 1. P0-4: UHID 33-byte strip + short 2-byte zero-init + 0-byte safety
    {
        int pfd[2];
        assert(pipe(pfd) == 0);
        fcntl(pfd[0], F_SETFL, O_NONBLOCK);
        uhid_fd = pfd[0];

        struct uhid_event ev;
        memset(&ev, 0, sizeof(ev));
        ev.type = UHID_OUTPUT;
        ev.u.output.size = 33;
        ev.u.output.data[0] = 0x00;
        ev.u.output.data[1] = 0xFE;
        ev.u.output.data[2] = 0x00;
        assert(write(pfd[1], &ev, sizeof(ev)) == sizeof(ev));
        g_raw_calls = 0;
        uhid_poll();
        if (g_raw_calls == 1 && g_raw_buf[0] == 0xFE && g_raw_len == 32) printf("PASS_UHID_33\n");
        else { printf("FAIL_UHID_33\n"); fails++; }

        memset(&ev, 0, sizeof(ev));
        ev.type = UHID_OUTPUT;
        ev.u.output.size = 2;
        ev.u.output.data[0] = 0x07;
        ev.u.output.data[1] = 0x08;
        assert(write(pfd[1], &ev, sizeof(ev)) == sizeof(ev));
        g_raw_calls = 0;
        memset(g_raw_buf, 0x55, sizeof(g_raw_buf));
        dirty_stack();
        uhid_poll();
        int leaked = 0;
        for (int i = 2; i < 32; i++) if (g_raw_buf[i] != 0) leaked = 1;
        if (g_raw_calls == 1 && !leaked) printf("PASS_UHID_SHORT\n");
        else { printf("FAIL_UHID_SHORT\n"); fails++; }

        // 0-byte packet must not crash or pass garbage
        memset(&ev, 0, sizeof(ev));
        ev.type = UHID_OUTPUT;
        ev.u.output.size = 0;
        assert(write(pfd[1], &ev, sizeof(ev)) == sizeof(ev));
        g_raw_calls = 0;
        uhid_poll();
        if (g_raw_calls == 0) printf("PASS_UHID_ZERO\n");
        else { printf("FAIL_UHID_ZERO: calls=%d\n", g_raw_calls); fails++; }

        close(pfd[0]); close(pfd[1]); uhid_fd = -1;
    }

    // 2. P0-3: uinput fail aborts before evdev grab + QAPLA_EVDEV grab fail rejects fd
    {
        g_fail_uinput = 1; g_grab_attempts = 0; g_exit_called = 0; g_exit_code = -1;
        qapla_set_evdev_device("/dev/input/mock_kb");
        g_use_exit_jmp = 1;
        if (setjmp(g_exit_jmp) == 0) protocol_pre_init();
        g_use_exit_jmp = 0;
        if (g_exit_called && g_exit_code != 0 && g_grab_attempts == 0) printf("PASS_UINPUT_LOCKOUT\n");
        else { printf("FAIL_UINPUT_LOCKOUT\n"); fails++; }
        for (int i = 0; i < evdev_count; i++) close(evdev_fds[i]);
        evdev_count = 0; g_fail_uinput = 0;

        g_fail_grab = 1;
        int fd = grab_one_evdev("/dev/input/mock_kb");
        if (fd < 0) printf("PASS_GRAB_FALLBACK\n");
        else { close(fd); printf("FAIL_GRAB_FALLBACK\n"); fails++; }
        g_fail_grab = 0;
    }

    // 3. P1-6: hid_to_evdev maps KC_NUHS, KC_PEQL, F13..F24
    {
        int ok = (hid_to_evdev[0x32] != 0) && (hid_to_evdev[0x67] != 0);
        for (int h = 0x68; h <= 0x73; h++) if (hid_to_evdev[h] == 0) ok = 0;
        if (ok) printf("PASS_HID_TABLE\n");
        else { printf("FAIL_HID_TABLE\n"); fails++; }
    }

    return fails ? 1 : 0;
}
''')
    exe = tmp / "test_mughwi_linux"
    r = subprocess.run(["gcc", "-O0", "-g", "-I", str(inc), "-I", str(REPO), str(harness), "-o", str(exe)],
                       capture_output=True, text=True)
    check("C harness (mughwi linux.c) compiles", r.returncode == 0, r.stderr.strip()[:300])
    if r.returncode == 0:
        rr = subprocess.run([str(exe)], capture_output=True, text=True)
        out = rr.stdout
        check("P0-4: mughwi strips 33-byte UHID report ID", "PASS_UHID_33" in out, out.strip())
        check("P0-4: mughwi zero-inits UHID buffer on short packets", "PASS_UHID_SHORT" in out, out.strip())
        check("P0-4: mughwi drops 0-byte UHID packets without OOB", "PASS_UHID_ZERO" in out, out.strip())
        check("P2: mughwi removes noisy per-packet uhid stderr debug print",
              "uhid output: size=" not in rr.stderr, rr.stderr.strip()[:120])
        check("P0-3: mughwi aborts on /dev/uinput failure before evdev grab", "PASS_UINPUT_LOCKOUT" in out, out.strip())
        check("P0-3: mughwi rejects ungrabbed QAPLA_EVDEV device", "PASS_GRAB_FALLBACK" in out, out.strip())
        check("P1-6: mughwi maps KC_NUHS, KC_PEQL, KC_F13..F24", "PASS_HID_TABLE" in out, out.strip())


def test_eeprom_and_contracts(tmp: Path):
    eep = (REPO / "platforms/linux/eeprom.c").read_text()
    check("P0-5: mughwi eeprom.c uses atomic rename + fsync",
          "rename(" in eep and "fsync(" in eep, "non-atomic eeprom save")
    check("P0-5: mughwi uses separate eeprom filename from qapla (no collision)",
          "eeprom_vial.bin" in eep or "mughwi" in eep,
          "shares ~/.config/qapla/eeprom.bin with VIA-only qapla")
    check("P0-5: mughwi eeprom.c refuses /tmp/qapla_eeprom.bin fallback",
          "/tmp/qapla_eeprom.bin" not in eep, "insecure /tmp fallback present")

    linux_c = (REPO / "tmk_core/protocol/linux/linux.c").read_text()
    check("P1-6: mughwi linux.c scans /dev/input dynamically (opendir, not < 32)",
          "opendir(" in linux_c and "i < 32" not in linux_c, "hardcoded event0..31 cap")
    check("P2: dead evdev_to_hid removed from mughwi linux.c",
          "evdev_to_hid" not in linux_c, "dead table present")

    boot_l = (REPO / "platforms/linux/bootloaders/none.c").read_text()
    check("P1-7: mughwi bootloaders/none.c triggers graceful shutdown",
          "exit(0)" not in boot_l, "raw exit(0) skips cleanup")

    readme = (REPO / "keyboards/qapla_vial/README.md").read_text()
    check("P0-6: mughwi README udev rules include hidraw for 1209:4b42",
          "hidraw" in readme and "4b42" in readme.lower(), "missing hidraw udev rule")
    check("P0-6: mughwi README documents VIAL_INSECURE security note",
          "VIAL_INSECURE" in readme, "undocumented VIAL_INSECURE")
    check("P2: mughwi README fixes Klingon translation (translator, not warrior)",
          "warrior" not in readme.lower() and "translator" in readme.lower(),
          "still says warrior")


def main():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        test_layout_and_vial_json()
        test_linux_c_harness(tmp)
        test_eeprom_and_contracts(tmp)

    print(f"\nSummary: {len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
