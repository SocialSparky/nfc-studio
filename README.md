# NFC Studio

A self-contained Linux desktop GUI for reading, inspecting, diffing, writing, locking, cloning, bulk-backing up, restoring NFC tags, and generating styled QR codes using any PC/SC USB reader (tested with the **ACS ACR122U** on Linux Mint).

![NFC Studio Screenshot](docs/screenshot.png)

## Features
* **Fast, Verified Auto-Reads:** Uses 16-byte chunk reads with automatic NTAG213/215/216 memory detection, live memory usage bar, tap-settle retries, and incomplete-read protection.
* **Smart Tap-to-Write:** Writes, clones, formats, or locks immediately if a tag is on the reader, or opens a live "Approach reader" prompt until you tap.
* **Multi-Record NDEF Builder:** Write single records or combine multiple records (URL, Plain Text, Wi-Fi, Phone, Email, SMS, vCard, Android App / AAR) onto one tag with live capacity checks and read-back verification.
* **Styled QR Studio:** Turn any tapped card, Write form, or custom text into styled QR codes (Rounded, Square, Dots, Bars, Diamonds; custom finder eyes and colors; optional centered logo with automatic high error correction) and export crisp PNG/SVG or copy to clipboard.
* **Hex Inspector, Session History & Tag Diff:** Inspect page/block hex and ASCII, click back through every tag read in the current session, and diff tags against `.bin` backups with byte-level highlighting.
* **Bulk Backup & Bulk Restore:** Archive stacks of cards to `.bin` dumps + `collection.csv` with cross-session duplicate skipping, or load a previous backup to restore onto blank tags in sequence.
* **Permanent Read-Only Lock (NTAG):** Hard-lock NTAG213/215/216 tags behind a multi-step Danger Zone confirmation gate.
* **Dark, Light & System Themes + Audio Chimes:** Built-in theme switcher, PC audio chimes for eyes-free scanning, PC/SC reader selector, and ACS ACR122U buzzer mute.

## Installation

### Option 1: Debian / Ubuntu / Linux Mint (`.deb` Package)
Download the latest `.deb` from the **Releases** page (or build locally with `./build-deb.sh`) and install:
```bash
sudo apt install ./nfc-studio_1.5.0_all.deb
```
To uninstall:
```bash
sudo apt remove nfc-studio
```

### Option 2: Other Linux Distros (Fedora, Arch, etc.)
1. Install the system prerequisites:
   * **Debian/Ubuntu/Mint:** `sudo apt install python3-pyqt5 python3-pyscard python3-qrcode pcscd libccid libacsccid1`
   * **Fedora:** `sudo dnf install python3-qt5 python3-pyscard python3-qrcode pcsc-lite pcsc-lite-ccid`
   * **Arch:** `sudo pacman -S python-pyqt5 python-pyscard python-qrcode pcsclite ccid`
2. Enable on-demand `pcscd`:
   ```bash
   sudo systemctl enable --now pcscd.socket
   ```
3. Run the installer (or `./uninstall.sh` later to remove):
   ```bash
   ./install.sh
   ```

## Troubleshooting (ACS ACR122U Readers)
If your ACR122U shows up in `lsusb` but doesn't respond in NFC Studio, Linux's built-in `pn533` kernel driver or USB autosuspend may be interfering. Run the included fix script once:
```bash
./acr122u-fix.sh
```

## License
MIT
