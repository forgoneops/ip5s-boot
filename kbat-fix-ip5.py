#!/usr/bin/env python3
# kbat-fix-ip5 v2 — iPhone 5s (A7) -> Linux, repeatable method.
# Auto-replug at the exact hmk3r moment: at "Right before trigger",
# wait 3s, reset the USB port (disable/enable), wait 3s, repeat until "Booting...".
# No physical unplug needed. Based on hmk3r/iphone-5s-linux-howto README.
import os, subprocess, sys, time

BASE = "/home/kbat/apps/ip5s-bringup/hmk3r"
LOG  = "/tmp/kbat-fix-ip5.log"
DFU  = "05ac:1227"
SYSFS = "/sys/bus/usb/devices"

def have_dfu():
    try:
        return DFU in subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return False

def dfu_location():
    """sysfs location of the DFU device, e.g. '1-2' (scan sysfs, not lsusb)."""
    try:
        for name in os.listdir(SYSFS):
            base = f"{SYSFS}/{name}"
            try:
                vid = open(f"{base}/idVendor").read().strip()
                pid = open(f"{base}/idProduct").read().strip()
            except OSError:
                continue
            if f"{vid}:{pid}" == DFU:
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

def wait_dfu():
    print("[..] waiting for DFU (05ac:1227)")
    print("[..] ENTER DFU: hold Home+Power ~10s, release Power, keep Home ~10s (black screen)")
    for _ in range(180):
        if have_dfu():
            print("[OK] DFU found")
            return True
        time.sleep(1)
    print("[!!] no DFU in 3 minutes")
    return False

def run_checkra1n():
    print("[..] checkra1n -c -v -V -p -k resources/Pongo.bin")
    cmd = ["sudo", "./scripts/checkra1n", "-c", "-v", "-V", "-p", "-k", "./resources/Pongo.bin"]
    logf = open(LOG, "w")
    proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    control = None
    triggered = False
    booting = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        if not triggered and "Right before trigger" in line:
            triggered = True
            print("\n[!!] TRIGGER — auto-replug: resetting USB port (hmk3r timing)\n", flush=True)
            print("\a", flush=True)
            # hmk3r: wait 3s, unplug, wait 3s, replug; repeat until "Booting..."
            time.sleep(3)
            control = port_control(dfu_location())
            if control is None:
                print("[!!] no writable port control — do the replug manually (unplug 1-2s, replug)", flush=True)
            for attempt in range(6):
                if booting:
                    break
                if control:
                    print(f"[..] port reset attempt {attempt+1}/6", flush=True)
                    port_reset(control)
                else:
                    print(f"[..] manual replug needed (attempt {attempt+1}/6)", flush=True)
                time.sleep(3)
                # check if checkra1n moved on to Booting
                try:
                    text = open(LOG).read()
                    if "Booting" in text:
                        booting = True
                except OSError:
                    pass
    proc.wait()
    logf.close()
    return proc.returncode

def boot_linux():
    print("[..] booting Linux (Image.lzma + dtbpack + nbramdisk)")
    subprocess.run(["sudo", "python3", "./scripts/load_linux.py",
                    "-k", "./resources/Image.lzma", "-d", "./resources/dtbpack", "-r", "./resources/nbramdisk.img"],
                   cwd=BASE)
    print("[OK] Linux up. telnet 172.16.42.1")

def main():
    subprocess.run(["sudo", "-v"])
    if not wait_dfu():
        sys.exit(1)
    rc = run_checkra1n()
    print(f"[..] checkra1n exit {rc}")
    boot_linux()

if __name__ == "__main__":
    main()
