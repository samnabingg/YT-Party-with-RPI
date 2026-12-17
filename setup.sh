#!/usr/bin/env bash
# setup.sh - install everything on Raspberry Pi OS (Bookworm, 64-bit).
# Usage: ./setup.sh
set -euo pipefail

echo "== Installing packages (takes a few minutes) =="
sudo apt update
sudo apt install -y bpfcc-tools python3-bpfcc python3-pyroute2 \
  python3-numpy python3-scipy python3-flask python3-gpiozero python3-lgpio \
  fswebcam libportaudio2 python3-pip

echo "== Kernel headers (BCC needs them to compile the eBPF program) =="
sudo apt install -y "linux-headers-$(uname -r)" || \
  sudo apt install -y linux-headers-rpi-v8 || \
  sudo apt install -y raspberrypi-kernel-headers

echo "== Python audio library (installed for root too, since party.py runs with sudo) =="
sudo pip3 install --break-system-packages sounddevice

echo "== Quick checks =="
python3 -c "import sounddevice as sd; print(sd.query_devices())" || true
lsusb | grep -i -E "logitech|webcam" || echo "!! webcam not found on USB"
echo
echo "Done. Next: ./hotspot.sh   then   sudo python3 netwatch.py wlan0"
