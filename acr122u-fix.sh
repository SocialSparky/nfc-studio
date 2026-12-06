#!/usr/bin/env bash
set -e

echo "Blacklisting conflicting pn533 kernel modules..."
sudo modprobe -r pn533_usb pn533 nfc 2>/dev/null || true
printf "blacklist pn533_usb\nblacklist pn533\nblacklist nfc\n" | sudo tee /etc/modprobe.d/blacklist-acr122u.conf >/dev/null

echo "Disabling USB autosuspend for ACS ACR122U (072f:2200)..."
echo 'ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="072f", ATTR{idProduct}=="2200", TEST=="power/control", ATTR{power/control}="on"' | sudo tee /etc/udev/rules.d/99-acr122u-no-autosuspend.rules >/dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger

echo "Enabling pcscd.socket..."
sudo systemctl enable --now pcscd.socket

echo "Done! Unplug and replug your ACR122U to apply."
