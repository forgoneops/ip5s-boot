#!/usr/bin/env python3
"""kbat-orchard-run.py — iPhone 5s (n53, no iOS, 16 GB) -> Omarchy A, fully automated.

Flow (official orchard method, adapted for an empty phone):
  1. wait for DFU (05ac:1227)
  2. orchard run hardware-check   (RAM session: checkm8-pongo-m1n1, auto PortReset)
  3. orchard shell -- sfdisk -l /dev/asp0n1  (check GPT; recreate empty GPT if missing)
  4. orchard install omarchy-a --no-split    (whole disk, no make-room step)

Run: sudo python3 kbat-orchard-run.py
"""
import os
import re
import subprocess
import sys
import time

DFU = "05ac:1227"
PONGO = ("05ac:4141", "05ac:4142")
RECOVERY = "05ac:1281"
LOG = "/tmp/kbat-orchard-run.log"
ORCHARD = "/home/kbat/.local/bin/orchard"


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def usb_has(vidpid):
    try:
        out = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
        return vidpid in out
    except Exception:
        return False


def wait_dfu(seconds=300):
    log("waiting for DFU (05ac:1227) — hold Home+Power ~10s, release Power, keep Home ~10s")
    for _ in range(seconds):
        if usb_has(DFU):
            log("DFU found")
            return True
        time.sleep(1)
    log("no DFU in %ds" % seconds)
    return False


def run(cmd, timeout=600, stream=True):
    log("RUN: " + " ".join(cmd))
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out = []
    try:
        for line in proc.stdout:
            line = line.rstrip("\n")
            out.append(line)
            if stream:
                print(line, flush=True)
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        log("TIMEOUT: " + " ".join(cmd))
        return None, 124
    return "\n".join(out), proc.returncode


def wait_pongo(seconds=120):
    log("waiting for pongo/m1n1 (05ac:4141/4142)")
    for _ in range(seconds):
        if any(usb_has(p) for p in PONGO):
            log("pongo/m1n1 up")
            return True
        time.sleep(1)
    log("no pongo in %ds" % seconds)
    return False


def ensure_gpt():
    log("checking disk GPT (asp0n1)")
    out, rc = run([ORCHARD, "shell", "--", "sfdisk", "-l", "/dev/asp0n1"], timeout=120)
    if out is None:
        return False
    if "Disklabel type: gpt" in out or "GPT" in out:
        log("GPT present — OK")
        return True
    log("no GPT — creating empty GPT")
    out2, rc2 = run([ORCHARD, "shell", "--", "sfdisk", "--wipe", "always", "/dev/asp0n1"], timeout=120)
    if out2 is None:
        return False
    log("empty GPT created")
    return True


def main():
    open(LOG, "w").close()
    log("=== kbat-orchard-run: 5s (no iOS) -> Omarchy A ===")
    if any(usb_has(p) for p in PONGO):
        log("device already in PONGO mode (pwn done elsewhere) — skipping pwn")
    else:
        if not wait_dfu():
            sys.exit(1)
        log("=== RAM session: orchard run hardware-check ===")
        out, rc = run([ORCHARD, "run", "hardware-check"], timeout=900)
        if out is None:
            log("hardware-check failed/timed out")
            sys.exit(2)
        if not wait_pongo():
            log("pongo did not hold — check the log; try again (replug may be needed)")
            sys.exit(3)

    if not ensure_gpt():
        log("GPT check failed")
        sys.exit(4)

    log("=== install Omarchy A (whole disk, no split) ===")
    out, rc = run([ORCHARD, "install", "omarchy-a", "--no-split"], timeout=1800)
    if out is None:
        log("install timed out")
        sys.exit(5)
    log("install finished rc=%s" % rc)
    log("DONE — start the phone later with: orchard launch (DFU first)")


if __name__ == "__main__":
    main()
