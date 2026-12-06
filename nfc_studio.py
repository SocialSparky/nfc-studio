#!/usr/bin/env python3
import sys
import os
import re
import csv
import html
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLabel, QLineEdit, QTextBrowser, QComboBox, QMessageBox,
    QGroupBox, QFileDialog, QStackedWidget, QCheckBox, QInputDialog
)
from PyQt5.QtCore import Qt, QTimer, QSettings
from smartcard.System import readers
from smartcard.util import toHexString
from smartcard.Exceptions import NoCardException, CardConnectionException

COMMON_KEYS = [
    [0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF],  # Factory default
    [0xD3, 0xF7, 0xD3, 0xF7, 0xD3, 0xF7],  # NFC Forum NDEF key
    [0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5],  # MAD key
    [0x00, 0x00, 0x00, 0x00, 0x00, 0x00],  # Zeros
]

URI_PREFIXES = {
    0x00: "", 0x01: "http://www.", 0x02: "https://www.",
    0x03: "http://", 0x04: "https://", 0x05: "tel:", 0x06: "mailto:",
}

URL_REGEX = re.compile(r'(https?://[^\s<>"]+)')


def _wrap_ndef_record(tnf, rec_type, payload):
    if len(payload) < 256:
        ndef_msg = bytes([0xD0 | tnf, len(rec_type), len(payload)]) + rec_type + payload
    else:
        ndef_msg = (
            bytes([0xC0 | tnf, len(rec_type)])
            + len(payload).to_bytes(4, "big")
            + rec_type
            + payload
        )

    if len(ndef_msg) < 255:
        return bytes([0x03, len(ndef_msg)]) + ndef_msg + b"\xFE"
    return (
        bytes([0x03, 0xFF, (len(ndef_msg) >> 8) & 0xFF, len(ndef_msg) & 0xFF])
        + ndef_msg
        + b"\xFE"
    )


def encode_uri_tlv(uri_str):
    prefix_code = 0x00
    rest = uri_str
    for code, prefix in sorted(URI_PREFIXES.items(), key=lambda x: -len(x[1])):
        if prefix and uri_str.startswith(prefix):
            prefix_code = code
            rest = uri_str[len(prefix):]
            break
    payload = bytes([prefix_code]) + rest.encode("utf-8")
    return _wrap_ndef_record(0x01, b"U", payload)


def encode_text_tlv(text):
    lang = b"en"
    payload = bytes([len(lang)]) + lang + text.encode("utf-8")
    return _wrap_ndef_record(0x01, b"T", payload)


def encode_wifi_tlv(ssid, password, security):
    def wsc_tlv(tag, val_bytes):
        return tag.to_bytes(2, "big") + len(val_bytes).to_bytes(2, "big") + val_bytes

    if security == "Open (No Password)":
        auth_type, enc_type = 0x0001, 0x0001
        pw_bytes = b""
    elif security == "WPA-Personal":
        auth_type, enc_type = 0x0002, 0x0004
        pw_bytes = password.encode("utf-8")
    else:
        auth_type, enc_type = 0x0020, 0x0008
        pw_bytes = password.encode("utf-8")

    cred_body = (
        wsc_tlv(0x1026, b"\x01")
        + wsc_tlv(0x1045, ssid.encode("utf-8"))
        + wsc_tlv(0x1003, auth_type.to_bytes(2, "big"))
        + wsc_tlv(0x100F, enc_type.to_bytes(2, "big"))
        + wsc_tlv(0x1027, pw_bytes)
        + wsc_tlv(0x1020, b"\xFF\xFF\xFF\xFF\xFF\xFF")
    )
    payload = wsc_tlv(0x100E, cred_body)
    return _wrap_ndef_record(0x02, b"application/vnd.wfa.wsc", payload)


def encode_vcard_tlv(name, phone, email):
    lines = ["BEGIN:VCARD", "VERSION:3.0"]
    if name:
        lines.append(f"FN:{name}")
    if phone:
        lines.append(f"TEL:{phone}")
    if email:
        lines.append(f"EMAIL:{email}")
    lines.append("END:VCARD")
    payload = "\n".join(lines).encode("utf-8")
    return _wrap_ndef_record(0x02, b"text/vcard", payload)


def decode_wifi_wsc(payload):
    ssid, pw = "", ""
    pos = 0
    while pos + 4 <= len(payload):
        tag = int.from_bytes(payload[pos:pos + 2], "big")
        length = int.from_bytes(payload[pos + 2:pos + 4], "big")
        val = payload[pos + 4:pos + 4 + length]
        if tag == 0x100E:
            return decode_wifi_wsc(val)
        elif tag == 0x1045:
            ssid = val.decode("utf-8", errors="replace")
        elif tag == 0x1027:
            pw = val.decode("utf-8", errors="replace")
        pos += 4 + length
    return f"SSID: {ssid}  |  Password: {pw or '(None)'}"


def parse_ndef_from_bytes(raw_bytes):
    results = []
    idx = raw_bytes.find(b"\x03")
    if idx == -1 or idx + 1 >= len(raw_bytes):
        return results

    length = raw_bytes[idx + 1]
    pos = idx + 2
    if length == 0xFF and idx + 3 < len(raw_bytes):
        length = (raw_bytes[idx + 2] << 8) | raw_bytes[idx + 3]
        pos = idx + 4

    end = min(pos + length, len(raw_bytes))
    while pos < end:
        hdr = raw_bytes[pos]
        sr = bool(hdr & 0x10)
        il = bool(hdr & 0x08)
        tnf = hdr & 0x07
        pos += 1
        if pos >= end:
            break
        type_len = raw_bytes[pos]
        pos += 1

        if sr:
            if pos >= end:
                break
            payload_len = raw_bytes[pos]
            pos += 1
        else:
            if pos + 4 > end:
                break
            payload_len = int.from_bytes(raw_bytes[pos:pos + 4], "big")
            pos += 4

        id_len = 0
        if il:
            if pos >= end:
                break
            id_len = raw_bytes[pos]
            pos += 1

        rec_type = raw_bytes[pos:pos + type_len]
        pos += type_len + id_len
        payload = raw_bytes[pos:pos + payload_len]
        pos += payload_len

        if tnf == 0x01 and rec_type == b"U" and payload:
            prefix = URI_PREFIXES.get(payload[0], "")
            uri = f"{prefix}{payload[1:].decode('utf-8', errors='replace')}"
            results.append(("url", uri))
        elif tnf == 0x01 and rec_type == b"T" and payload:
            lang_len = payload[0] & 0x3F
            txt = payload[1 + lang_len:].decode("utf-8", errors="replace")
            results.append(("text", txt))
        elif tnf == 0x02 and rec_type == b"application/vnd.wfa.wsc":
            results.append(("wifi", decode_wifi_wsc(payload)))
        elif tnf == 0x02 and rec_type in (b"text/vcard", b"text/x-vcard"):
            results.append(("vcard", payload.decode("utf-8", errors="replace")))
        else:
            results.append(("raw", f"{rec_type.decode('ascii', errors='replace')}: {payload.hex()}"))

        if hdr & 0x40:
            break
    return results


def extract_ascii_strings(raw_bytes):
    found = re.findall(rb"[ -~]{4,}", raw_bytes)
    return [s.decode("ascii", errors="ignore") for s in found]


def format_link_html(url):
    safe = html.escape(url, quote=True)
    return (
        f'<a href="{safe}" style="color:#1a73e8; font-weight:bold; '
        f'text-decoration:underline;">{safe}</a>'
    )


def linkify_text(text):
    escaped = html.escape(text)
    return URL_REGEX.sub(lambda m: format_link_html(m.group(1)), escaped)


def sanitize_filename(name):
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', '_', name.strip())
    return cleaned.strip('_')


class NFCStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NFC Studio")
        self.settings = QSettings("NFCStudio", "ACR122U")
        self.last_raw_bytes = b""
        self.last_uid = ""
        self.card_present = False
        self.is_busy = False

        # Bulk backup state
        self.bulk_active = False
        self.bulk_folder = self.settings.value("bulk_folder", os.path.expanduser("~/nfc_backups"))
        self.bulk_seen_uids = set()
        self.bulk_count = 0

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)

        # --- Status & Key Bar ---
        top_box = QGroupBox("Reader & Card (Auto-Read Active)")
        top_layout = QVBoxLayout(top_box)

        self.status_label = QLabel("Ready — place a card or sticker on the NFC reader.")
        self.status_label.setWordWrap(True)
        top_layout.addWidget(self.status_label)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Optional MIFARE Key (12 hex chars):"))
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Auto-tries defaults (FF..FF, D3F7.., A0A1..)")
        key_row.addWidget(self.key_input)
        top_layout.addLayout(key_row)

        btn_row = QHBoxLayout()
        self.read_btn = QPushButton("Re-Read Now")
        self.read_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.read_btn.clicked.connect(self.read_card)
        btn_row.addWidget(self.read_btn)

        self.save_btn = QPushButton("Save Dump")
        self.save_btn.setStyleSheet("padding: 8px;")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_dump)
        btn_row.addWidget(self.save_btn)

        self.clone_btn = QPushButton("Clone from File")
        self.clone_btn.setStyleSheet("padding: 8px;")
        self.clone_btn.clicked.connect(self.clone_from_file)
        btn_row.addWidget(self.clone_btn)

        self.format_btn = QPushButton("Format / Wipe Card")
        self.format_btn.setStyleSheet("padding: 8px; color: #b71c1c; font-weight: bold;")
        self.format_btn.clicked.connect(self.format_card)
        btn_row.addWidget(self.format_btn)

        top_layout.addLayout(btn_row)
        layout.addWidget(top_box)

        # --- Bulk Backup Section (Yoto / Collection Archiver) ---
        bulk_box = QGroupBox("Bulk Collection Backup (Auto-Save on Tap)")
        bulk_layout = QVBoxLayout(bulk_box)

        folder_row = QHBoxLayout()
        self.bulk_folder_input = QLineEdit(self.bulk_folder)
        self.bulk_folder_input.setReadOnly(True)
        folder_row.addWidget(QLabel("Save Folder:"))
        folder_row.addWidget(self.bulk_folder_input, stretch=1)
        self.browse_btn = QPushButton("Choose Folder...")
        self.browse_btn.clicked.connect(self.choose_bulk_folder)
        folder_row.addWidget(self.browse_btn)
        bulk_layout.addLayout(folder_row)

        bulk_ctrl_row = QHBoxLayout()
        self.bulk_toggle_btn = QPushButton("Start Bulk Backup")
        self.bulk_toggle_btn.setCheckable(True)
        self.bulk_toggle_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.bulk_toggle_btn.toggled.connect(self.toggle_bulk_mode)
        bulk_ctrl_row.addWidget(self.bulk_toggle_btn)

        self.bulk_prompt_chk = QCheckBox("Prompt for Card Name on each tap")
        self.bulk_prompt_chk.setChecked(True)
        bulk_ctrl_row.addWidget(self.bulk_prompt_chk)

        self.bulk_status_lbl = QLabel("Idle")
        self.bulk_status_lbl.setStyleSheet("font-weight: bold; color: #555;")
        bulk_ctrl_row.addStretch()
        bulk_ctrl_row.addWidget(self.bulk_status_lbl)

        bulk_layout.addLayout(bulk_ctrl_row)
        layout.addWidget(bulk_box)

        # --- Read Output ---
        read_box = QGroupBox("Card Contents")
        read_layout = QVBoxLayout(read_box)
        self.output_box = QTextBrowser()
        self.output_box.setOpenExternalLinks(True)
        self.output_box.setStyleSheet("font-size: 11pt; padding: 6px;")
        read_layout.addWidget(self.output_box)
        layout.addWidget(read_box, stretch=1)

        # --- Write Section ---
        write_box = QGroupBox("Write / Change Contents")
        write_layout = QVBoxLayout(write_box)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Record Type:"))
        self.write_type = QComboBox()
        self.write_type.addItems([
            "Web Link (URL)",
            "Plain Text",
            "Wi-Fi Network",
            "Phone Number",
            "Email Address",
            "SMS Message",
            "Contact (vCard)",
        ])
        type_row.addWidget(self.write_type, stretch=1)
        write_layout.addLayout(type_row)

        self.form_stack = QStackedWidget()
        self._build_write_forms()
        self.write_type.currentIndexChanged.connect(self.form_stack.setCurrentIndex)
        write_layout.addWidget(self.form_stack)

        self.write_btn = QPushButton("Write to Card / Sticker")
        self.write_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.write_btn.clicked.connect(self.write_card)
        write_layout.addWidget(self.write_btn)

        layout.addWidget(write_box)

        # Restore previous window size/position
        geom = self.settings.value("geometry")
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(760, 820)

        # Auto-poll timer
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll_reader)
        self.poll_timer.start(500)

    def _build_write_forms(self):
        p_url = QWidget()
        f_url = QFormLayout(p_url)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com")
        f_url.addRow("URL:", self.url_input)
        self.form_stack.addWidget(p_url)

        p_txt = QWidget()
        f_txt = QFormLayout(p_txt)
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Enter any plain text...")
        f_txt.addRow("Text:", self.text_input)
        self.form_stack.addWidget(p_txt)

        p_wifi = QWidget()
        f_wifi = QFormLayout(p_wifi)
        self.wifi_ssid = QLineEdit()
        self.wifi_ssid.setPlaceholderText("Network Name (SSID)")
        self.wifi_pass = QLineEdit()
        self.wifi_pass.setPlaceholderText("Wi-Fi Password")
        self.wifi_sec = QComboBox()
        self.wifi_sec.addItems(["WPA2/WPA3-Personal", "WPA-Personal", "Open (No Password)"])
        f_wifi.addRow("Network Name:", self.wifi_ssid)
        f_wifi.addRow("Password:", self.wifi_pass)
        f_wifi.addRow("Security:", self.wifi_sec)
        self.form_stack.addWidget(p_wifi)

        p_phone = QWidget()
        f_phone = QFormLayout(p_phone)
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("+15551234567")
        f_phone.addRow("Phone:", self.phone_input)
        self.form_stack.addWidget(p_phone)

        p_email = QWidget()
        f_email = QFormLayout(p_email)
        self.email_to = QLineEdit()
        self.email_to.setPlaceholderText("name@example.com")
        self.email_subj = QLineEdit()
        self.email_subj.setPlaceholderText("Optional subject")
        f_email.addRow("To:", self.email_to)
        f_email.addRow("Subject:", self.email_subj)
        self.form_stack.addWidget(p_email)

        p_sms = QWidget()
        f_sms = QFormLayout(p_sms)
        self.sms_num = QLineEdit()
        self.sms_num.setPlaceholderText("+15551234567")
        self.sms_body = QLineEdit()
        self.sms_body.setPlaceholderText("Optional message text")
        f_sms.addRow("Number:", self.sms_num)
        f_sms.addRow("Message:", self.sms_body)
        self.form_stack.addWidget(p_sms)

        p_vc = QWidget()
        f_vc = QFormLayout(p_vc)
        self.vc_name = QLineEdit()
        self.vc_name.setPlaceholderText("Full Name")
        self.vc_phone = QLineEdit()
        self.vc_phone.setPlaceholderText("+15551234567")
        self.vc_email = QLineEdit()
        self.vc_email.setPlaceholderText("name@example.com")
        f_vc.addRow("Name:", self.vc_name)
        f_vc.addRow("Phone:", self.vc_phone)
        f_vc.addRow("Email:", self.vc_email)
        self.form_stack.addWidget(p_vc)

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("bulk_folder", self.bulk_folder)
        super().closeEvent(event)

    def choose_bulk_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Bulk Backup Folder", self.bulk_folder)
        if folder:
            self.bulk_folder = folder
            self.bulk_folder_input.setText(folder)
            self.settings.setValue("bulk_folder", folder)

    def toggle_bulk_mode(self, checked):
        self.bulk_active = checked
        if checked:
            os.makedirs(self.bulk_folder, exist_ok=True)
            self.bulk_seen_uids.clear()
            self.bulk_count = 0
            self.bulk_toggle_btn.setText("Stop Bulk Backup")
            self.bulk_toggle_btn.setStyleSheet("font-weight: bold; padding: 8px; background-color: #2e7d32; color: white;")
            self.bulk_status_lbl.setText("Active — 0 saved")
            self.bulk_status_lbl.setStyleSheet("font-weight: bold; color: #2e7d32;")
        else:
            self.bulk_toggle_btn.setText("Start Bulk Backup")
            self.bulk_toggle_btn.setStyleSheet("font-weight: bold; padding: 8px;")
            self.bulk_status_lbl.setText(f"Stopped ({self.bulk_count} saved)")
            self.bulk_status_lbl.setStyleSheet("font-weight: bold; color: #555;")

    def _handle_bulk_save(self, uid_clean, card_type, raw_bytes, decoded_summary):
        if uid_clean in self.bulk_seen_uids:
            self.bulk_status_lbl.setText(f"Skipped duplicate ({uid_clean}) | {self.bulk_count} saved")
            return

        card_label = ""
        if self.bulk_prompt_chk.isChecked():
            text, ok = QInputDialog.getText(
                self,
                "Name This Card",
                f"UID: {uid_clean}\nContent: {decoded_summary or '(raw/blank)'}\n\nEnter card name (or leave blank for UID):",
            )
            if not ok:
                self.bulk_status_lbl.setText(f"Cancelled ({uid_clean}) | {self.bulk_count} saved")
                return
            card_label = text.strip()

        safe_label = sanitize_filename(card_label)
        bin_name = f"{safe_label}_{uid_clean}.bin" if safe_label else f"{uid_clean}.bin"
        bin_path = os.path.join(self.bulk_folder, bin_name)

        with open(bin_path, "wb") as f:
            f.write(raw_bytes)

        csv_path = os.path.join(self.bulk_folder, "collection.csv")
        write_header = not os.path.exists(csv_path)
        with open(csv_path, "a", newline="", encoding="utf-8") as cf:
            writer = csv.writer(cf)
            if write_header:
                writer.writerow(["Timestamp", "Card Name", "UID", "Card Type", "Content / URL", "Dump File"])
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                card_label or uid_clean,
                uid_clean,
                card_type,
                decoded_summary,
                bin_name,
            ])

        self.bulk_seen_uids.add(uid_clean)
        self.bulk_count += 1
        self.bulk_status_lbl.setText(f"Saved: {bin_name}  ({self.bulk_count} total)")

    def poll_reader(self):
        if self.is_busy:
            return
        try:
            r_list = readers()
            if not r_list:
                self.card_present = False
                self.status_label.setText("Waiting for PC/SC NFC reader...")
                return

            reader = r_list[0]
            conn = reader.createConnection()
            try:
                conn.connect()
            except (NoCardException, CardConnectionException):
                if self.card_present:
                    self.card_present = False
                    self.status_label.setText(f"Reader: {reader}  |  Card removed — ready for next tap.")
                return

            if not self.card_present:
                self.card_present = True
                self.read_card(existing_reader=reader, existing_conn=conn)
            else:
                conn.disconnect()
        except Exception:
            pass

    def get_connection(self):
        r_list = readers()
        if not r_list:
            raise RuntimeError("No PC/SC reader found. Check USB connection.")
        reader = r_list[0]
        conn = reader.createConnection()
        conn.connect()
        return reader, conn

    def detect_card(self, conn):
        atr = conn.getATR()
        atr_hex = toHexString(atr)
        data, sw1, sw2 = conn.transmit([0xFF, 0xCA, 0x00, 0x00, 0x00])
        uid = toHexString(data) if (sw1, sw2) == (0x90, 0x00) else "Unknown"

        card_type = "NTAG / Ultralight"
        if len(atr) >= 15 and atr[13] == 0x00 and atr[14] in (0x01, 0x02):
            card_type = "MIFARE Classic 1K" if atr[14] == 0x01 else "MIFARE Classic 4K"
        return card_type, uid, atr_hex

    def get_candidate_keys(self):
        keys = []
        custom = self.key_input.text().strip().replace(" ", "")
        if len(custom) == 12:
            try:
                keys.append([int(custom[i:i + 2], 16) for i in range(0, 12, 2)])
            except ValueError:
                pass
        keys.extend(COMMON_KEYS)
        return keys

    def auth_mifare_block(self, conn, block, keys):
        for key in keys:
            _, sw1, sw2 = conn.transmit([0xFF, 0x82, 0x00, 0x00, 0x06] + key)
            if (sw1, sw2) != (0x90, 0x00):
                continue
            for key_type in (0x60, 0x61):
                _, sw1, sw2 = conn.transmit([0xFF, 0x86, 0x00, 0x00, 0x05, 0x01, 0x00, block, key_type, 0x00])
                if (sw1, sw2) == (0x90, 0x00):
                    return key, key_type
        return None, None

    def write_raw_payload(self, conn, card_type, payload_bytes):
        if "MIFARE Classic" in card_type:
            keys = self.get_candidate_keys()
            padded = payload_bytes + b"\x00" * ((16 - len(payload_bytes) % 16) % 16)
            chunks = [list(padded[i:i + 16]) for i in range(0, len(padded), 16)]
            data_blocks = [b for b in range(4, 64) if (b + 1) % 4 != 0]
            if len(chunks) > len(data_blocks):
                raise RuntimeError(f"Data ({len(payload_bytes)} bytes) is too large for MIFARE Classic 1K.")
            for idx, chunk in enumerate(chunks):
                blk = data_blocks[idx]
                k, _ = self.auth_mifare_block(conn, blk, keys)
                if not k:
                    raise RuntimeError(f"Authentication failed on block {blk}. Enter the card's key.")
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, blk, 0x10] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at block {blk} (SW={sw1:02X}{sw2:02X}).")
        else:
            padded = payload_bytes + b"\x00" * ((4 - len(payload_bytes) % 4) % 4)
            for i in range(0, len(padded), 4):
                page = 4 + (i // 4)
                chunk = list(padded[i:i + 4])
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, page, 0x04] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at page {page} (SW={sw1:02X}{sw2:02X}). Tag may be locked or full.")

    def format_card(self):
        reply = QMessageBox.question(
            self,
            "Confirm Format",
            "Erase all user data on the card/sticker and format it as an empty NDEF tag?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.is_busy = True
        conn = None
        try:
            _, conn = self.get_connection()
            card_type, _, _ = self.detect_card(conn)

            if "MIFARE Classic" in card_type:
                keys = self.get_candidate_keys()
                data_blocks = [b for b in range(4, 64) if (b + 1) % 4 != 0]
                wiped = 0
                for idx, blk in enumerate(data_blocks):
                    k, _ = self.auth_mifare_block(conn, blk, keys)
                    if not k:
                        continue
                    payload = [0x03, 0x00, 0xFE] + [0x00] * 13 if idx == 0 else [0x00] * 16
                    _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, blk, 0x10] + payload)
                    if (sw1, sw2) == (0x90, 0x00):
                        wiped += 1
                if wiped == 0:
                    raise RuntimeError("Could not authenticate any sector. Enter the card's key.")
                QMessageBox.information(self, "Formatted", f"MIFARE Classic formatted ({wiped} data blocks cleared).")
            else:
                cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
                user_pages = 36
                if (sw1, sw2) == (0x90, 0x00):
                    if cc_data == [0x00, 0x00, 0x00, 0x00]:
                        conn.transmit([0xFF, 0xD6, 0x00, 0x03, 0x04, 0xE1, 0x10, 0x12, 0x00])
                    elif cc_data[0] == 0xE1 and cc_data[2] > 0:
                        user_pages = min(cc_data[2] * 2, 222)

                for offset in range(user_pages):
                    page = 4 + offset
                    chunk = [0x03, 0x00, 0xFE, 0x00] if offset == 0 else [0x00, 0x00, 0x00, 0x00]
                    _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, page, 0x04] + chunk)
                    if (sw1, sw2) != (0x90, 0x00):
                        if offset == 0:
                            raise RuntimeError(f"Format failed at page 4 (SW={sw1:02X}{sw2:02X}). Tag may be read-only.")
                        break

                QMessageBox.information(self, "Formatted", f"Sticker formatted cleanly ({user_pages} pages cleared).")

        except Exception as e:
            QMessageBox.critical(self, "Format Error", str(e))
        finally:
            if conn is not None:
                try:
                    conn.disconnect()
                except Exception:
                    pass
            self.is_busy = False
            self.read_card()

    def read_card(self, existing_reader=None, existing_conn=None):
        self.is_busy = True
        self.last_raw_bytes = b""
        self.save_btn.setEnabled(False)
        conn = existing_conn
        try:
            if conn is None:
                reader, conn = self.get_connection()
            else:
                reader = existing_reader

            card_type, uid, _ = self.detect_card(conn)
            self.last_uid = uid.replace(" ", "")
            self.status_label.setText(f"Reader: {reader}  |  Type: {card_type}  |  UID: {uid}")

            raw = bytearray()
            locked_sectors = 0

            if "MIFARE Classic" in card_type:
                keys = self.get_candidate_keys()
                for sector in range(1, 16):
                    first_block = sector * 4
                    k, _ = self.auth_mifare_block(conn, first_block, keys)
                    if not k:
                        locked_sectors += 1
                        continue
                    for offset in range(3):
                        b_num = first_block + offset
                        data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, b_num, 0x10])
                        if (sw1, sw2) == (0x90, 0x00):
                            raw.extend(data)
            else:
                for page in range(4, 130):
                    data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, page, 0x04])
                    if (sw1, sw2) != (0x90, 0x00):
                        break
                    raw.extend(data)

            self.last_raw_bytes = bytes(raw)
            self.save_btn.setEnabled(len(self.last_raw_bytes) > 0)

            parts = [
                f"<div style='font-family:monospace;'>"
                f"<b>Card Type:</b> {html.escape(card_type)}<br>"
                f"<b>UID:</b> {html.escape(uid)}<br>"
                f"<b>Data Read:</b> {len(self.last_raw_bytes)} bytes"
            ]
            if locked_sectors:
                parts.append(f"<br><b>Note:</b> {locked_sectors} encrypted sector(s) skipped (key required).")
            parts.append("</div><hr>")

            ndef_records = parse_ndef_from_bytes(self.last_raw_bytes)
            decoded_summary = ""

            if ndef_records:
                decoded_summary = " | ".join(val for _, val in ndef_records)
                parts.append("<p><b>Decoded NDEF Records:</b></p><ul>")
                for kind, val in ndef_records:
                    if kind == "url":
                        parts.append(f"<li><b>Link / URI:</b> {format_link_html(val)}</li>")
                    elif kind == "text":
                        parts.append(f"<li><b>Text:</b> {linkify_text(val)}</li>")
                    elif kind == "wifi":
                        parts.append(f"<li><b>Wi-Fi Credentials:</b> {html.escape(val)}</li>")
                    elif kind == "vcard":
                        vc_html = html.escape(val).replace("\n", "<br>")
                        parts.append(f"<li><b>Contact (vCard):</b><br><code>{vc_html}</code></li>")
                    else:
                        parts.append(f"<li><code>{html.escape(val)}</code></li>")
                parts.append("</ul>")
            else:
                strings = extract_ascii_strings(self.last_raw_bytes)
                if strings:
                    decoded_summary = " | ".join(strings)
                    parts.append("<p><b>Raw Readable Strings (Non-NDEF):</b></p><ul>")
                    for s in strings:
                        parts.append(f"<li>{linkify_text(s)}</li>")
                    parts.append("</ul>")
                else:
                    parts.append("<p><i>No NDEF records or readable text found (tag is blank, formatted, or encrypted).</i></p>")

            self.output_box.setHtml("".join(parts))

            # Trigger bulk save if Bulk Backup Mode is active
            if self.bulk_active and len(self.last_raw_bytes) > 0:
                self._handle_bulk_save(self.last_uid, card_type, self.last_raw_bytes, decoded_summary)

        except Exception as e:
            self.status_label.setText(f"Error: {e}")
        finally:
            if conn is not None:
                try:
                    conn.disconnect()
                except Exception:
                    pass
            self.is_busy = False

    def save_dump(self):
        if not self.last_raw_bytes:
            return
        default_name = f"nfc_dump_{self.last_uid or 'card'}.bin"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Card Dump", default_name, "NFC Dump Files (*.bin *.mfd);;All Files (*)"
        )
        if path:
            with open(path, "wb") as f:
                f.write(self.last_raw_bytes)
            QMessageBox.information(self, "Saved", f"Saved {len(self.last_raw_bytes)} bytes to:\n{path}")

    def clone_from_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select NFC Dump to Clone", "", "NFC Dump Files (*.bin *.mfd);;All Files (*)"
        )
        if not path:
            return
        self.is_busy = True
        try:
            with open(path, "rb") as f:
                dump_bytes = f.read()
            if not dump_bytes:
                raise RuntimeError("Selected file is empty.")

            _, conn = self.get_connection()
            card_type, _, _ = self.detect_card(conn)
            self.write_raw_payload(conn, card_type, dump_bytes)
            conn.disconnect()
            QMessageBox.information(self, "Cloned", f"Wrote {len(dump_bytes)} bytes from file to card!")
        except Exception as e:
            QMessageBox.critical(self, "Clone Error", str(e))
        finally:
            self.is_busy = False
            self.read_card()

    def build_tlv_from_form(self):
        idx = self.write_type.currentIndex()
        if idx == 0:
            val = self.url_input.text().strip()
            if not val:
                raise ValueError("Enter a URL first.")
            return encode_uri_tlv(val)
        elif idx == 1:
            val = self.text_input.text().strip()
            if not val:
                raise ValueError("Enter text first.")
            return encode_text_tlv(val)
        elif idx == 2:
            ssid = self.wifi_ssid.text().strip()
            if not ssid:
                raise ValueError("Enter a Wi-Fi Network Name (SSID).")
            return encode_wifi_tlv(ssid, self.wifi_pass.text(), self.wifi_sec.currentText())
        elif idx == 3:
            num = self.phone_input.text().strip()
            if not num:
                raise ValueError("Enter a phone number.")
            return encode_uri_tlv(num if num.startswith("tel:") else f"tel:{num}")
        elif idx == 4:
            to_addr = self.email_to.text().strip()
            if not to_addr:
                raise ValueError("Enter an email address.")
            uri = f"mailto:{to_addr}"
            subj = self.email_subj.text().strip()
            if subj:
                uri += f"?subject={subj}"
            return encode_uri_tlv(uri)
        elif idx == 5:
            num = self.sms_num.text().strip()
            if not num:
                raise ValueError("Enter a phone number for SMS.")
            uri = f"sms:{num}"
            body = self.sms_body.text().strip()
            if body:
                uri += f"?body={body}"
            return encode_uri_tlv(uri)
        elif idx == 6:
            name = self.vc_name.text().strip()
            phone = self.vc_phone.text().strip()
            email = self.vc_email.text().strip()
            if not (name or phone or email):
                raise ValueError("Enter at least a name, phone, or email for the contact.")
            return encode_vcard_tlv(name, phone, email)

    def write_card(self):
        self.is_busy = True
        try:
            tlv = self.build_tlv_from_form()
            _, conn = self.get_connection()
            card_type, _, _ = self.detect_card(conn)
            self.write_raw_payload(conn, card_type, tlv)
            conn.disconnect()
            QMessageBox.information(self, "Success", "Card / sticker written successfully!")
        except ValueError as ve:
            QMessageBox.warning(self, "Missing Input", str(ve))
        except Exception as e:
            QMessageBox.critical(self, "Write Error", str(e))
        finally:
            self.is_busy = False
            self.read_card()


if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    font = app.font()
    if font.pointSize() < 11:
        font.setPointSize(11)
        app.setFont(font)
    win = NFCStudio()
    win.show()
    sys.exit(app.exec_())
