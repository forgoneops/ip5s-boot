# ip5s-boot — iPhone 5s (A7) -> Linux, no iOS required

Boot Linux on an **empty iPhone 5s** (n53, A7, 16 GB, no iOS) from a Mac or Linux
computer. Uses the proven hmk3r kit: checkra1n -> PongoOS -> load_linux.py
(postmarketOS initramfs). No iOS split needed — this path never touches iOS.

## Why this exists
Orchard's installer assumes iOS is present (it splits iOS to make room). On an
empty 16 GB 5s there is nothing to split, so the standard flow fails. This kit
boots Linux straight from PongoOS — the correct path for a phone without iOS.

## Requirements
- macOS (Apple Silicon or Intel) or Linux x86_64
- iPhone 5s in **RECOVERY** (Power+Home until the iTunes/cable icon)
- A USB cable; the A7 replug trick is required (see below)

## Quickstart (macOS)
```bash
git clone <this-repo> && cd ip5s-boot
chmod +x run-macos.sh && ./run-macos.sh
```
The script downloads checkra1n 0.1337.3 (macOS), pwns, and boots Linux.

## Quickstart (Linux)
```bash
git clone <this-repo> && cd ip5s-boot
chmod +x run-linux.sh && ./run-linux.sh
```

## The A7 replug trick (REQUIRED)
At **"Right before trigger"**: unplug the cable, wait 1-2 s, replug. Repeat until
the message changes to **"Booting..."**. This is the known A7-on-Linux/macOS
requirement (checkra1n BugTracker #1169, hmk3r README).

## After Linux boots
The initramfs is postmarketOS with a debug shell:
```bash
telnet 172.16.42.1
```
From there you can netboot a full distro or install Omarchy A onto the disk.

## Files
- `resources/` — Pongo.bin (5s PongoOS), Image.lzma, dtbpack, nbramdisk.img
- `scripts/load_linux.py` — sends kernel+initramfs over PongoOS
- `kbat-fix-ip5.py` — automated variant (waits for DFU, prompts replug, boots)
- `run-macos.sh` / `run-linux.sh` — one-shot runners

## Proven facts (2026-12-05)
- checkm8 A7 works on Linux (gaster: "Now you can boot untrusted images") and macOS.
- checkra1n 0.1337 + hmk3r kit reaches Checkmate -> Booting -> bootargs.
- PongoOS USB re-enumeration fails on xhci-only hosts (device falls to recovery);
  use a host with real EHCI (2012 Mac mini) or the replug trick on macOS.
- Source: https://github.com/hmk3r/iphone-5s-linux-howto (MIT)
