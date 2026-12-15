# NFC Studio

A simple, self-contained Linux desktop GUI for reading, writing, formatting, cloning, batch-stamping, and bulk-backing up NFC stickers and cards using any PC/SC USB reader (tested with the **ACS ACR122U** on Linux Mint).

## Features
* **Fast, Verified Auto-Reads:** Uses 16-byte chunk reads with automatic NTAG213/215/216 memory detection, tap-settle retries, and incomplete-read protection.
* **Reader Selector & Buzzer Mute:** Pick your exact PC/SC reader (preventing YubiKeys from hijacking slot 0) and mute the ACS ACR122U hardware beep.
* **Multi-Format NDEF Writer:** Write URLs, Plain Text, Wi-Fi credentials, Phone Numbers, Emails, SMS, and vCard Contacts with live payload-size vs. tag-capacity feedback, automatic blank-tag initialization, and silent read-back verification.
* **Batch Write Mode:** Stamp the same payload onto a stack of blank tags automatically as you tap each one.
* **Bulk Collection Backup:** Auto-save a stack of cards (e.g., Yoto collections) to verified `.bin` dumps with a master `collection.csv` catalog and cross-session duplicate protection.
* **One-Click Copy & Format/Clone:** Copy UIDs or decoded URLs/text cleanly, safely wipe/format tags, and clone `.bin` dumps.
* **Zero Background Bloat:** Uses systemd's `pcscd.socket` activation so `pcscd` starts on demand and auto-exits 60 seconds after closing the app.

## Installation

### Option 1: Debian / Ubuntu / Linux Mint (`.deb` Package)
Download the latest `.deb` from the **Releases** page (or build it locally with `./build-deb.sh`) and install:
```bash
sudo apt install ./nfc-studio_1.1.0_all.deb
```
To uninstall:
```bash
sudo apt remove nfc-studio
```

### Option 2: Other Linux Distros (Fedora, Arch, etc.)
1. Install the system prerequisites:
   * **Debian/Ubuntu/Mint:** `sudo apt install python3-pyqt5 python3-pyscard pcscd libccid libacsccid1`
   * **Fedora:** `sudo dnf install python3-qt5 python3-pyscard pcsc-lite pcsc-lite-ccid`
   * **Arch:** `sudo pacman -S python-pyqt5 python-pyscard pcsclite ccid`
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
