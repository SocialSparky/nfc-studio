# NFC Studio

A self-contained desktop GUI for **Linux, Windows, and macOS** to read, inspect, diff, write, permanently lock, clone, bulk-backup, and restore NFC tags, plus generate styled QR codes using any PC/SC USB reader (tested with the **ACS ACR122U**).

![NFC Studio Screenshot](docs/screenshot.png)

## Features
* **Fast, Verified Auto-Reads:** Uses 16-byte chunk reads with automatic NTAG213/215/216 memory detection, live memory usage bar, tap-settle retries, and incomplete-read protection.
* **Smart Tap-to-Write:** Writes, clones, formats, or locks immediately if a tag is on the reader, or opens a live "Approach reader" prompt until you tap.
* **Multi-Record NDEF Builder:** Write single records or combine multiple records (URL, Plain Text, Wi-Fi, Phone, Email, SMS, vCard, Android App / AAR) onto one tag with live capacity checks and read-back verification.
* **Styled QR Studio:** Turn any tapped card, Write form, or custom text into styled QR codes (**Teardrop, Leaf, Liquid, Rounded, Square, Dots, Bars, Diamonds, Stars**), 2-color gradients, custom finder eyes, printable scan frames, optional center logos, and a live contrast/scannability check—exportable as high-res PNG or vector SVG.
* **Hex Inspector, Session History & Tag Diff:** Inspect page/block hex and ASCII, click back through every tag read in the current session, and diff tags against `.bin` backups with byte-level highlighting.
* **Bulk Backup & Bulk Restore:** Archive stacks of cards to `.bin` dumps + `collection.csv` with cross-session duplicate skipping, or load a previous backup to restore onto blank tags in sequence.
* **Permanent Read-Only Lock & Mass Lock (NTAG):** Hard-lock NTAG213/215/216 tags behind a multi-step Danger Zone confirmation gate, with an optional session-only bypass for **Mass Auto-Lock**.
* **Cross-Platform & Themeable:** Dark, Light, and System themes, PC audio chimes for eyes-free scanning, PC/SC reader selector, and ACS ACR122U buzzer mute.

## Installation

### Prebuilt Releases (Recommended)
Download the latest installer for your OS from the **[Releases](https://github.com/SocialSparky/nfc-studio/releases)** page:

* **Debian / Ubuntu / Linux Mint (`.deb`):**
  ```bash
  sudo apt install ./nfc-studio_1.5.0_all.deb
  ```
* **Windows (`.exe`):** Download `NFC-Studio-1.5.0-Windows.exe` and double-click to run (if SmartScreen prompts on an unsigned binary, click **More info → Run anyway**).
* **macOS (`.zip`):** Unzip `NFC-Studio-1.5.0-macOS.zip`, drag `NFC Studio.app` to **Applications**, and **Control-click → Open** on first launch.

### Run from Source (Any OS)
1. Install Python 3.9+ and dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(On Linux, also ensure `pcscd` and `libccid` are installed and `sudo systemctl enable --now pcscd.socket` is active, or run `./install.sh`.)*
2. Launch:
   ```bash
   python3 nfc_studio.py
   ```

## Troubleshooting (Linux + ACS ACR122U Readers)
If your ACR122U shows up in `lsusb` on Linux but doesn't respond in NFC Studio, the kernel's `pn533` driver or USB autosuspend may be interfering. Run the included fix script once:
```bash
./acr122u-fix.sh
```

## License
MIT
