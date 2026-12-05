#!/usr/bin/env python3
# kbat-fix-ip5 v3 — iPhone 5s (A7) -> Linux, repeatable, fully automated.
# Full retry loop: DFU -> checkra1n -> auto port reset at trigger (hmk3r timing)
# -> pongo check -> if pongo not up, re-enter DFU and retry. Then boot Linux.
# No physical unplug needed. Based on hmk3r/iphone-5s-linux-howto + checkn1x
# tutorial (checkra1n BugTracker #1169: A7 freeze on Linux, replug fixes it).
import os, subprocess, sys, time

BASE = "/home/kbat/apps/ip5s-bringup/hmk3r"
LOG  = "/tmp/kbat-fix-ip5.log"
DFU  = "05ac:1227"
PONGO = "05ac:4141"
SYSFS = "/sys/bus/usb/devices"
MAX_ATTEMPTS = 5
TRIGGER_WAIT = 3   # hmk3r: wait 3s at trigger before first reset
RESET_WAIT   = 3   # hmk3r: wait 3s between resets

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

def run_checkra1n():
    """Run checkra1n; at the trigger, auto-reset the port until 'Booting...' or exit."""
    print("[..] checkra1n -c -v -V -p -k resources/Pongo.bin", flush=True)
    cmd = ["sudo", "./scripts/checkra1n", "-c", "-v", "-V", "-p", "-k", "./resources/Pongo.bin"]
    logf = open(LOG, "w")
    proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    triggered = False
    booting = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        if not triggered and "Right before trigger" in line:
            triggered = True
            print("\n[!!] TRIGGER — auto-replug: resetting USB port (hmk3r timing)\n", flush=True)
            print("\a", flush=True)
            time.sleep(TRIGGER_WAIT)
            control = port_control(sysfs_location(DFU))
            if control is None:
                print("[!!] no writable port control — manual replug needed (unplug 1-2s, replug)", flush=True)
            for attempt in range(8):
                if booting:
                    break
                if control:
                    print(f"[..] port reset attempt {attempt+1}/8", flush=True)
                    port_reset(control)
                else:
                    print(f"[..] manual replug (attempt {attempt+1}/8)", flush=True)
                time.sleep(RESET_WAIT)
                try:
                    if "Booting" in open(LOG).read():
                        booting = True
                except OSError:
                    pass
    proc.wait()
    logf.close()
    return proc.returncode, booting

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
        rc, booting = run_checkra1n()
        print(f"[..] checkra1n exit {rc}, booting={booting}", flush=True)
        if booting or usb_has(PONGO):
            print("[OK] pongo is up (05ac:4141)", flush=True)
            boot_linux()
            return
        print(f"[..] pongo not up after attempt {attempt} — retrying (device may be in recovery)", flush=True)
        time.sleep(3)
    print(f"[!!] all attempts failed — check the log: {LOG}", flush=True)
    sys.exit(1)

if __name__ == "__main__":
    main()
