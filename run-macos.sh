#!/bin/bash
# run-macos.sh — iPhone 5s (A7, NO iOS) -> Linux, on macOS.
# Uses checkra1n macOS + hmk3r PongoOS + load_linux.py.
# 5s must be in RECOVERY (Power+Home until iTunes icon).
set -u
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
cd "$(dirname "$0")"

# checkra1n macOS (0.1337 pure CLI, A7-on-macOS works)
CR=./scripts/checkra1n-macos
if [ ! -x "$CR" ]; then
  echo "[..] downloading checkra1n 0.1337.3 (macOS)"
  curl -fsSL -o "$CR" https://assets.checkra.in/downloads/preview/0.1337.3/checkra1n-macos
  chmod +x "$CR"
fi

echo "[..] checkra1n -v -V -p -k resources/Pongo.bin"
echo "[..] at \"Right before trigger\": unplug cable 1-2s, replug, repeat until \"Booting...\""
sudo "$CR" -v -V -p -k ./resources/Pongo.bin

echo "[..] booting Linux (Image.lzma + dtbpack + nbramdisk)"
sudo python3 ./scripts/load_linux.py -k ./resources/Image.lzma -d ./resources/dtbpack -r ./resources/nbramdisk.img
echo "[OK] Linux up. telnet 172.16.42.1"
