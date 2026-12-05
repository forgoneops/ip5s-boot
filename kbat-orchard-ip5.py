#!/usr/bin/env python3
# kbat-orchard-ip5 v2 — iPhone 5s (A7) -> Omarchy A, unified method on Linux.
# Phase 1: hmk3r checkra1n (0.1337.3, proven to reach "Booting...") + orchard
#   Pongo.bin (238096 B, fits the 524288 limit) -> pwn -> PongoOS up.
#   Auto port reset at the trigger (checkn1x timing: wait 60s, then reset).
# Phase 2: `orchard install omarchy-a --no-split` — orchard detects the running
#   Pongo, boots its recovery and installs Omarchy A onto the whole disk.
import os, subprocess, sys, time

BASE = "/home/kbat/apps/ip5s-bringup/hmk3r"
LOG  = "/tmp/kbat-orchard-ip5.log"
DFU  = "05ac:1227"
PONGO = "05ac:4141"
SYSFS = "/sys/bus/usb/devices"
CHECKRA1N = "/home/kbat/apps/ip5s-bringup/hmk3r/scripts/checkra1n"
PONGO_BIN = "/home/kbat/apps/ip5s-bringup/hmk3r/resources/Pongo.bin"  # hmk3r Pongo: proven to reach "Booting..."
ORCHARD = "/home/kbat/.local/bin/orchard"
PASS = "/tmp/orchard-pass.txt"
PIN  = "/tmp/orchard-pin.txt"
MAX_ATTEMPTS = 5
TRIGGER_WAIT = 60   # checkn1x: wait 60s at the trigger, then replug
RESET_WAIT   = 3

def usb_has(vidpid):
    try:
        return vidpid in subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return False

def sysfs_location(vidpid):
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
    try:
        with open(control, "w") as f:
            f.write("1")
        time.sleep(0.5)
        with open(control, "w") as f:
            f.write("0")
        return True
    except OSError as e:
        print(f"[!!] port reset failed: {e}", flush=True)
        return False

RECOVERY = "05ac:1281"
IRECOVERY = "/home/kbat/apps/ip5s-bringup/tools/irecovery"
IRECOVERY_LD = "/tmp/libirecovery/src/.libs"

def recovery_to_dfu():
    """If the device is in recovery, exit recovery via USB and prompt the button
    hold (palera1n dfuhelper method): the reboot happens, user holds Home+Power
    during it -> DFU."""
    if not usb_has(RECOVERY):
        return False
    print("[..] device in recovery — exiting recovery to enter DFU", flush=True)
    print("[!!] HOLD Home+Power NOW (keep holding until the screen goes black)", flush=True)
    print("\a", flush=True)
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = IRECOVERY_LD + ":" + env.get("LD_LIBRARY_PATH", "")
    subprocess.run([IRECOVERY, "-c", "reboot"], env=env, capture_output=True, timeout=15)
    return True

def wait_dfu(seconds=180):
    print("[..] waiting for DFU (05ac:1227)", flush=True)
    auto_tries = 0
    for _ in range(seconds):
        if usb_has(DFU):
            print("[OK] DFU found", flush=True)
            return True
        if usb_has(RECOVERY) and auto_tries < 3:
            auto_tries += 1
            recovery_to_dfu()
            time.sleep(8)   # give the reboot time to land in DFU
        time.sleep(1)
    print(f"[!!] no DFU in {seconds}s", flush=True)
    print("[!!] MANUAL DFU: hold Home+Power ~10s, release Power, keep Home ~10s (black screen)", flush=True)
    return False

PALERA1N = "/home/kbat/.cache/orchard/tools/palera1n-eb636e5f84c49804"

def pwn_pongo():
    """Phase 1: palera1n -p (own Pongo, early exit after upload) -> PongoOS up."""
    print("[..] palera1n -p (own Pongo, early exit after Pongo upload)", flush=True)
    cmd = ["sudo", PALERA1N, "-p"]
    logf = open(LOG, "w")
    proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    triggered = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        if not triggered and "Right before trigger" in line:
            triggered = True
            print("\n[!!] TRIGGER — waiting 60s (checkn1x), then auto-replug\n", flush=True)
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
        if "Booting" in line and not usb_has(PONGO):
            # softboot moment: the pongo upload is failing on xHCI; reset the port here too
            print("\n[!!] SOFTBOOT — resetting port to let the pongo upload through\n", flush=True)
            control = port_control(sysfs_location(DFU)) or port_control(sysfs_location(PONGO))
            if control:
                for attempt in range(4):
                    if usb_has(PONGO):
                        break
                    print(f"[..] softboot port reset {attempt+1}/4", flush=True)
                    port_reset(control)
                    time.sleep(RESET_WAIT)
    proc.wait()
    logf.close()
    return proc.returncode

def run_orchard():
    """Phase 2: orchard install --no-split (detects running Pongo, installs Omarchy A)."""
    print("[..] orchard install omarchy-a --no-split (installs Omarchy A)", flush=True)
    cmd = [ORCHARD, "install", "omarchy-a", "--no-split",
           "--password-file", PASS, "--pin-file", PIN]
    logf = open(LOG, "a")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
    proc.wait()
    logf.close()
    return proc.returncode

def main():
    subprocess.run(["sudo", "-v"])
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n=== ATTEMPT {attempt}/{MAX_ATTEMPTS} ===", flush=True)
        if not wait_dfu():
            print("[!!] no DFU — put the phone in DFU and re-run", flush=True)
            sys.exit(1)
        rc = pwn_pongo()
        print(f"[..] checkra1n exit {rc}", flush=True)
        if usb_has(PONGO):
            print("[OK] pongo is up (05ac:4141) — running orchard install", flush=True)
            rc2 = run_orchard()
            print(f"[..] orchard install exit {rc2}", flush=True)
            if rc2 == 0:
                print("[OK] Omarchy A installed. Put the device in DFU and run: orchard launch", flush=True)
                return
        print(f"[..] attempt {attempt} failed — retrying (device may be in recovery)", flush=True)
        time.sleep(3)
    print(f"[!!] all attempts failed — check the log: {LOG}", flush=True)
    sys.exit(1)

if __name__ == "__main__":
    main()
