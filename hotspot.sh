#!/usr/bin/env bash
# hotspot.sh - turn the Pi's Wi-Fi into a hotspot, with internet through Ethernet.
#   Router --Ethernet--> Pi --Wi-Fi hotspot--> phones / laptops / smart TV
# Every device on the hotspot sends its traffic through the Pi, so eBPF can see it.
# Usage: ./hotspot.sh [SSID] [PASSWORD]   (password: at least 8 characters)
set -euo pipefail
SSID="${1:-SIOT-Party}"
PASS="${2:-partytime123}"

if ! ip -4 addr show eth0 | grep -q inet; then
  echo "!! eth0 has no IP. Plug the Ethernet cable into your router first."
  exit 1
fi

sudo rfkill unblock wifi || true
sudo nmcli connection delete siot-hotspot >/dev/null 2>&1 || true
sudo nmcli device wifi hotspot ifname wlan0 con-name siot-hotspot ssid "$SSID" password "$PASS"
sudo nmcli connection modify siot-hotspot connection.autoconnect yes
echo
echo "Hotspot '$SSID' is up (password: $PASS). The Pi is 10.42.0.1 on it."
echo "Join it from your phone, then open http://10.42.0.1:5000 once party.py runs."
