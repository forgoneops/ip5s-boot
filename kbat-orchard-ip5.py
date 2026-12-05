#!/usr/bin/env python3
# kbat-orchard-ip5 — iPhone 5s (A7) -> Omarchy A via orchard, on Linux.
# Runs `orchard install omarchy-a --no-split` (installs Omarchy A onto the whole
# disk, no iOS) and auto-resets the USB port at the checkm8 trigger so pongo
# survives the xHCI re-enumeration. No physical unplug needed.
import os, subprocess, sys, time

LOG  = "/tmp/kbat-orchard-ip5.log"
DFU  = "05ac:1227"
PONGO = "05ac:4141"
SYSFS = "/sys/bus/usb/devices"
PASS = "/tmp/orchard-pass.txt"
PIN  = "/tmp/orchard-pin.txt"
TRIGGER_WAIT = 60   # checkn1x: wait 60s at the trigger, then replug
RESET_WAIT   = 3
MAX_ATTEMPTS = 5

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

def run_orchard():
    """Run orchard install --no-split; at the trigger, auto-reset the port so
    pongo survives xHCI. Orchard then boots its recovery and installs Omarchy A."""
    print("[..] orchard install omarchy-a --no-split (installs Omarchy A)", flush=True)
    cmd = ["/home/kbat/.local/bin/orchard", "install", "omarchy-a", "--no-split",
           "--password-file", PASS, "--pin-file", PIN]
    logf = open(LOG, "w")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    triggered = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        low = line.lower()
        if not triggered and ("trigger" in low or "checkmate" in low or "getting ready" in low):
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

def main():
    subprocess.run(["sudo", "-v"])
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n=== ATTEMPT {attempt}/{MAX_ATTEMPTS} ===", flush=True)
        if not wait_dfu():
            print("[!!] no DFU — put the phone in DFU and re-run", flush=True)
            sys.exit(1)
        rc = run_orchard()
        print(f"[..] orchard install exit {rc}", flush=True)
        if rc == 0:
            print("[OK] Omarchy A installed. Put the device in DFU and run: orchard launch", flush=True)
            return
        print(f"[..] orchard failed on attempt {attempt} — retrying (device may be in recovery)", flush=True)
        time.sleep(3)
    print(f"[!!] all attempts failed — check the log: {LOG}", flush=True)
    sys.exit(1)

if __name__ == "__main__":
    main()
