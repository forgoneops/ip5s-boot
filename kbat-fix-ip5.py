#!/usr/bin/env python3
# kbat-fix-ip5 v4 — iPhone 5s (A7) -> Linux, repeatable, fully automated.
# Uses palera1n (own checkm8, avoids the checkra1n A7-on-Linux freeze) with
# early-exit after Pongo upload, auto port reset at the trigger, full retry
# loop, then boots Linux. No physical unplug needed.
import os, subprocess, sys, time

BASE = "/home/kbat/apps/ip5s-bringup/hmk3r"
LOG  = "/tmp/kbat-fix-ip5.log"
DFU  = "05ac:1227"
PONGO = "05ac:4141"
SYSFS = "/sys/bus/usb/devices"
PALERA1N = "/home/kbat/.cache/orchard/tools/palera1n-eb636e5f84c49804"
PONGO_BIN = "/home/kbat/.cache/orchard/components/pongo/release-6d232c966d0831461c1abcec88b62944fb90b06654da863f5c6db28c7ce151b5/pongo.bin"
MAX_ATTEMPTS = 5
TRIGGER_WAIT = 3   # wait at trigger before first reset
RESET_WAIT   = 3   # wait between resets

def usb_has(vidpid):
    try:
        return vidpid in subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return False

def sysfs_location(vidpid):
    """sysfs location of a device by VID:PID, e.g. '1-2'."""
    try:
        for name in os.listdir(SYSFS):
            base = f"{SYSFS}/{name}"
            try:
                vid = open(f"{base}/idVendor").read().strip()
                pid = open(f"{base}/idProduct").read().strip()
            except OSError:
                continue
            if f"{vid}:{pid}" == vidpid:
                return name
    except OSError:
        pass
    return None

def port_control(location):
    """The writable port disable control for a device location, or None."""
    if not location:
        return None
    try:
        control = os.path.realpath(f"{SYSFS}/{location}/port") + "/disable"
        if os.path.isfile(control) and os.access(control, os.W_OK):
            return control
    except OSError:
        pass
    return None

def port_reset(control):
    """Disable then enable the USB port: simulates unplug/replug."""
    try:
        with open(control, "w") as f:
            f.write("1")   # disable (device disconnects)
        time.sleep(0.5)
        with open(control, "w") as f:
            f.write("0")   # enable (device reconnects)
        return True
    except OSError as e:
        print(f"[!!] port reset failed: {e}", flush=True)
        return False

def wait_dfu(seconds=180):
    print("[..] waiting for DFU (05ac:1227)", flush=True)
    print("[..] ENTER DFU: hold Home+Power ~10s, release Power, keep Home ~10s (black screen)", flush=True)
    for _ in range(seconds):
        if usb_has(DFU):
            print("[OK] DFU found", flush=True)
            return True
        time.sleep(1)
    print(f"[!!] no DFU in {seconds}s", flush=True)
    return False

def run_palera1n():
    """Run palera1n -p (early exit after Pongo upload); at the trigger, auto-reset
    the port until pongo is up or palera1n exits."""
    print(f"[..] palera1n -p -k {PONGO_BIN} (orchard Pongo, {os.path.getsize(PONGO_BIN)} B)", flush=True)
    cmd = ["sudo", PALERA1N, "-p", "-k", PONGO_BIN]
    logf = open(LOG, "w")
    proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    triggered = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        if not triggered and "trigger" in line.lower():
            triggered = True
            print("\n[!!] TRIGGER — auto-replug: resetting USB port\n", flush=True)
            print("\a", flush=True)
            time.sleep(TRIGGER_WAIT)
            control = port_control(sysfs_location(DFU))
            if control is None:
                print("[!!] no writable port control — manual replug needed (unplug 1-2s, replug)", flush=True)
            for attempt in range(8):
                if usb_has(PONGO):
                    break
                if control:
                    print(f"[..] port reset attempt {attempt+1}/8", flush=True)
                    port_reset(control)
                else:
                    print(f"[..] manual replug (attempt {attempt+1}/8)", flush=True)
                time.sleep(RESET_WAIT)
    proc.wait()
    logf.close()
    return proc.returncode

def boot_linux():
    print("[..] booting Linux (Image.lzma + dtbpack + nbramdisk)", flush=True)
    subprocess.run(["sudo", "python3", "./scripts/load_linux.py",
                    "-k", "./resources/Image.lzma", "-d", "./resources/dtbpack", "-r", "./resources/nbramdisk.img"],
                   cwd=BASE)
    print("[OK] Linux up. telnet 172.16.42.1", flush=True)

def main():
    subprocess.run(["sudo", "-v"])
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n=== ATTEMPT {attempt}/{MAX_ATTEMPTS} ===", flush=True)
        if not wait_dfu():
            print("[!!] no DFU — put the phone in DFU and re-run", flush=True)
            sys.exit(1)
        rc = run_palera1n()
        print(f"[..] palera1n exit {rc}", flush=True)
        if usb_has(PONGO):
            print("[OK] pongo is up (05ac:4141)", flush=True)
            boot_linux()
            return
        print(f"[..] pongo not up after attempt {attempt} — retrying (device may be in recovery)", flush=True)
        time.sleep(3)
    print(f"[!!] all attempts failed — check the log: {LOG}", flush=True)
    sys.exit(1)

if __name__ == "__main__":
    main()
