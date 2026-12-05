#!/usr/bin/env python3
# kbat-fix-ip5 — iPhone 5s (A7) -> Linux, hmk3r kit, minimal.
import subprocess, sys, time

BASE = "/home/kbat/apps/ip5s-bringup/hmk3r"
LOG  = "/tmp/kbat-fix-ip5.log"
DFU  = "05ac:1227"

def have_dfu():
    try:
        return DFU in subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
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
    replug_done = False
    for line in proc.stdout:
        logf.write(line); logf.flush()
        sys.stdout.write(line); sys.stdout.flush()
        if not replug_done and "Right before trigger" in line:
            replug_done = True
            print("\n[!!] TRIGGER — REPLUG NOW: unplug cable, 1-2s, replug. Repeat until \"Booting...\"\n", flush=True)
            print("\a\a", flush=True)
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
