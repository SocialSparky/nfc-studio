#!/usr/bin/env python3
import sys
import os
import re
import csv
import html
import time
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLabel, QLineEdit, QTextBrowser, QComboBox, QMessageBox,
    QGroupBox, QFileDialog, QStackedWidget, QCheckBox, QInputDialog, QTabWidget
)
from PyQt5.QtCore import Qt, QTimer, QSettings
from PyQt5.QtGui import QPalette
from smartcard.System import readers
from smartcard.util import toHexString
from smartcard.Exceptions import NoCardException, CardConnectionException

try:
    from smartcard.scard import SCARD_SHARE_DIRECT, SCARD_CTL_CODE
except ImportError:
    SCARD_SHARE_DIRECT = None
    SCARD_CTL_CODE = None

APP_VERSION = "1.1.0"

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


def is_ndef_truncated(raw_bytes):
    idx = raw_bytes.find(b"\x03")
    if idx == -1 or idx + 1 >= len(raw_bytes):
        return False
    length = raw_bytes[idx + 1]
    pos = idx + 2
    if length == 0xFF:
        if idx + 3 >= len(raw_bytes):
            return True
        length = (raw_bytes[idx + 2] << 8) | raw_bytes[idx + 3]
        pos = idx + 4
    return (pos + length) > len(raw_bytes)


def extract_ascii_strings(raw_bytes):
    found = re.findall(rb"[ -~]{4,}", raw_bytes)
    return [s.decode("ascii", errors="ignore") for s in found]


def sanitize_filename(name):
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', '_', name.strip())
    return cleaned.strip('_')


def ntag_label_from_bytes(capacity_bytes):
    if capacity_bytes == 144:
        return "NTAG213"
    if capacity_bytes in (496, 504):
        return "NTAG215"
    if capacity_bytes in (872, 880, 888):
        return "NTAG216"
    return "NTAG / Ultralight"


class NFCStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"NFC Studio v{APP_VERSION}")
        self.settings = QSettings("NFCStudio", "App")

        self.last_raw_bytes = b""
        self.last_uid = ""
        self.last_decoded_summary = ""
        self.last_tag_capacity = 0
        self.last_card_label = ""
        self.card_present = False
        self.is_busy = False
        self.reader_names = []
        self._buzzer_dirty = False

        # Bulk backup state
        self.bulk_active = False
        self.bulk_folder = self.settings.value("bulk_folder", os.path.expanduser("~/nfc_backups"))
        self.bulk_seen_uids = set()
        self.bulk_count = 0

        # Batch write state
        self.batch_write_active = False
        self.batch_payload = b""
        self.batch_written_uids = set()
        self.batch_count = 0

        # Theme-adaptive colors
        self.is_dark = self.palette().color(QPalette.Window).lightness() < 128
        self.c_link = "#64b5f6" if self.is_dark else "#1565c0"
        self.c_ok = "#66bb6a" if self.is_dark else "#2e7d32"
        self.c_err = "#ef5350" if self.is_dark else "#c62828"
        self.c_muted = "#aaaaaa" if self.is_dark else "#555555"

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)

        # --- Reader & Actions Box ---
        top_box = QGroupBox("Reader & Card")
        top_layout = QVBoxLayout(top_box)

        reader_row = QHBoxLayout()
        reader_row.addWidget(QLabel("Reader:"))
        self.reader_combo = QComboBox()
        self.reader_combo.currentTextChanged.connect(self.on_reader_changed)
        reader_row.addWidget(self.reader_combo, stretch=1)

        self.refresh_readers_btn = QPushButton("Refresh")
        self.refresh_readers_btn.clicked.connect(lambda: self.refresh_readers(force=True))
        reader_row.addWidget(self.refresh_readers_btn)

        self.mute_buzzer_chk = QCheckBox("Mute Buzzer (ACR122U)")
        self.mute_buzzer_chk.setToolTip("Sends the ACS ACR122U mute command (FF 00 52 00 00).")
        self.mute_buzzer_chk.setChecked(self.settings.value("mute_buzzer", False, type=bool))
        self.mute_buzzer_chk.toggled.connect(self.on_mute_toggled)
        reader_row.addWidget(self.mute_buzzer_chk)
        top_layout.addLayout(reader_row)

        self.status_label = QLabel("Ready — place a card or sticker on the NFC reader.")
        self.status_label.setWordWrap(True)
        top_layout.addWidget(self.status_label)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Optional MIFARE Key (12 hex):"))
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Auto-tries defaults (FF..FF, D3F7.., A0A1..)")
        key_row.addWidget(self.key_input)
        top_layout.addLayout(key_row)

        btn_row = QHBoxLayout()
        self.read_btn = QPushButton("Re-Read Now")
        self.read_btn.setStyleSheet("font-weight: bold; padding: 7px;")
        self.read_btn.clicked.connect(self.read_card)
        btn_row.addWidget(self.read_btn)

        self.save_btn = QPushButton("Save Dump")
        self.save_btn.setStyleSheet("padding: 7px;")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_dump)
        btn_row.addWidget(self.save_btn)

        self.clone_btn = QPushButton("Clone from File")
        self.clone_btn.setStyleSheet("padding: 7px;")
        self.clone_btn.clicked.connect(self.clone_from_file)
        btn_row.addWidget(self.clone_btn)

        self.format_btn = QPushButton("Format / Wipe Card")
        self.format_btn.setStyleSheet(f"padding: 7px; color: {self.c_err}; font-weight: bold;")
        self.format_btn.clicked.connect(self.format_card)
        btn_row.addWidget(self.format_btn)

        top_layout.addLayout(btn_row)
        layout.addWidget(top_box)

        # --- Card Contents Output ---
        read_box = QGroupBox("Card Contents")
        read_layout = QVBoxLayout(read_box)

        copy_row = QHBoxLayout()
        self.tag_info_lbl = QLabel("No tag read yet.")
        self.tag_info_lbl.setStyleSheet(f"color: {self.c_muted};")
        copy_row.addWidget(self.tag_info_lbl, stretch=1)

        self.copy_uid_btn = QPushButton("Copy UID")
        self.copy_uid_btn.setEnabled(False)
        self.copy_uid_btn.clicked.connect(self.copy_uid)
        copy_row.addWidget(self.copy_uid_btn)

        self.copy_content_btn = QPushButton("Copy URL / Text")
        self.copy_content_btn.setEnabled(False)
        self.copy_content_btn.clicked.connect(self.copy_content)
        copy_row.addWidget(self.copy_content_btn)
        read_layout.addLayout(copy_row)

        self.output_box = QTextBrowser()
        self.output_box.setOpenExternalLinks(True)
        self.output_box.setStyleSheet("font-size: 11pt; padding: 6px;")
        read_layout.addWidget(self.output_box)
        layout.addWidget(read_box, stretch=1)

        # --- Bottom Tabs: Write / Batch vs. Bulk Collection Backup ---
        self.tabs = QTabWidget()
        self._build_write_tab()
        self._build_bulk_tab()
        layout.addWidget(self.tabs)

        # Restore previous window geometry
        geom = self.settings.value("geometry")
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(780, 780)

        self.refresh_readers(force=True)
        if self.mute_buzzer_chk.isChecked():
            self._buzzer_dirty = True
            self.apply_buzzer_setting()

        self.update_payload_size()

        # Auto-poll timer
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll_reader)
        self.poll_timer.start(450)

    def _build_write_tab(self):
        tab = QWidget()
        write_layout = QVBoxLayout(tab)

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

        self.size_label = QLabel("Payload: 0 bytes")
        self.size_label.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
        type_row.addWidget(self.size_label)
        write_layout.addLayout(type_row)

        self.form_stack = QStackedWidget()
        self._build_write_forms()
        self.write_type.currentIndexChanged.connect(self.form_stack.setCurrentIndex)
        self.write_type.currentIndexChanged.connect(self.update_payload_size)
        write_layout.addWidget(self.form_stack)

        action_row = QHBoxLayout()
        self.write_btn = QPushButton("Write to Card / Sticker")
        self.write_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.write_btn.clicked.connect(self.write_card)
        action_row.addWidget(self.write_btn, stretch=1)

        self.batch_write_btn = QPushButton("Start Batch Write (Auto-Write on Tap)")
        self.batch_write_btn.setCheckable(True)
        self.batch_write_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.batch_write_btn.toggled.connect(self.toggle_batch_write)
        action_row.addWidget(self.batch_write_btn, stretch=1)
        write_layout.addLayout(action_row)

        self.batch_status_lbl = QLabel("Batch Write: Idle")
        self.batch_status_lbl.setStyleSheet(f"color: {self.c_muted};")
        write_layout.addWidget(self.batch_status_lbl)

        self.tabs.addTab(tab, "Write & Batch Write")

    def _build_bulk_tab(self):
        tab = QWidget()
        bulk_layout = QVBoxLayout(tab)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Save Folder:"))
        self.bulk_folder_input = QLineEdit(self.bulk_folder)
        self.bulk_folder_input.setReadOnly(True)
        folder_row.addWidget(self.bulk_folder_input, stretch=1)
        self.browse_btn = QPushButton("Choose Folder...")
        self.browse_btn.clicked.connect(self.choose_bulk_folder)
        folder_row.addWidget(self.browse_btn)
        bulk_layout.addLayout(folder_row)

        opts_row = QHBoxLayout()
        self.bulk_prompt_chk = QCheckBox("Prompt for Card Name on each tap")
        self.bulk_prompt_chk.setChecked(True)
        opts_row.addWidget(self.bulk_prompt_chk)

        self.bulk_skip_csv_chk = QCheckBox("Skip UIDs already in collection.csv")
        self.bulk_skip_csv_chk.setChecked(True)
        opts_row.addWidget(self.bulk_skip_csv_chk)
        opts_row.addStretch()
        bulk_layout.addLayout(opts_row)

        ctrl_row = QHBoxLayout()
        self.bulk_toggle_btn = QPushButton("Start Bulk Backup")
        self.bulk_toggle_btn.setCheckable(True)
        self.bulk_toggle_btn.setStyleSheet("font-weight: bold; padding: 8px;")
        self.bulk_toggle_btn.toggled.connect(self.toggle_bulk_mode)
        ctrl_row.addWidget(self.bulk_toggle_btn)

        self.bulk_status_lbl = QLabel("Bulk Backup: Idle")
        self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
        ctrl_row.addWidget(self.bulk_status_lbl, stretch=1)
        bulk_layout.addLayout(ctrl_row)

        bulk_layout.addStretch()
        self.tabs.addTab(tab, "Bulk Collection Backup")

    def _build_write_forms(self):
        p_url = QWidget()
        f_url = QFormLayout(p_url)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com")
        self.url_input.textChanged.connect(self.update_payload_size)
        f_url.addRow("URL:", self.url_input)
        self.form_stack.addWidget(p_url)

        p_txt = QWidget()
        f_txt = QFormLayout(p_txt)
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Enter any plain text...")
        self.text_input.textChanged.connect(self.update_payload_size)
        f_txt.addRow("Text:", self.text_input)
        self.form_stack.addWidget(p_txt)

        p_wifi = QWidget()
        f_wifi = QFormLayout(p_wifi)
        self.wifi_ssid = QLineEdit()
        self.wifi_ssid.setPlaceholderText("Network Name (SSID)")
        self.wifi_ssid.textChanged.connect(self.update_payload_size)
        self.wifi_pass = QLineEdit()
        self.wifi_pass.setPlaceholderText("Wi-Fi Password")
        self.wifi_pass.textChanged.connect(self.update_payload_size)
        self.wifi_sec = QComboBox()
        self.wifi_sec.addItems(["WPA2/WPA3-Personal", "WPA-Personal", "Open (No Password)"])
        self.wifi_sec.currentIndexChanged.connect(self.update_payload_size)
        f_wifi.addRow("Network Name:", self.wifi_ssid)
        f_wifi.addRow("Password:", self.wifi_pass)
        f_wifi.addRow("Security:", self.wifi_sec)
        self.form_stack.addWidget(p_wifi)

        p_phone = QWidget()
        f_phone = QFormLayout(p_phone)
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("+15551234567")
        self.phone_input.textChanged.connect(self.update_payload_size)
        f_phone.addRow("Phone:", self.phone_input)
        self.form_stack.addWidget(p_phone)

        p_email = QWidget()
        f_email = QFormLayout(p_email)
        self.email_to = QLineEdit()
        self.email_to.setPlaceholderText("name@example.com")
        self.email_to.textChanged.connect(self.update_payload_size)
        self.email_subj = QLineEdit()
        self.email_subj.setPlaceholderText("Optional subject")
        self.email_subj.textChanged.connect(self.update_payload_size)
        f_email.addRow("To:", self.email_to)
        f_email.addRow("Subject:", self.email_subj)
        self.form_stack.addWidget(p_email)

        p_sms = QWidget()
        f_sms = QFormLayout(p_sms)
        self.sms_num = QLineEdit()
        self.sms_num.setPlaceholderText("+15551234567")
        self.sms_num.textChanged.connect(self.update_payload_size)
        self.sms_body = QLineEdit()
        self.sms_body.setPlaceholderText("Optional message text")
        self.sms_body.textChanged.connect(self.update_payload_size)
        f_sms.addRow("Number:", self.sms_num)
        f_sms.addRow("Message:", self.sms_body)
        self.form_stack.addWidget(p_sms)

        p_vc = QWidget()
        f_vc = QFormLayout(p_vc)
        self.vc_name = QLineEdit()
        self.vc_name.setPlaceholderText("Full Name")
        self.vc_name.textChanged.connect(self.update_payload_size)
        self.vc_phone = QLineEdit()
        self.vc_phone.setPlaceholderText("+15551234567")
        self.vc_phone.textChanged.connect(self.update_payload_size)
        self.vc_email = QLineEdit()
        self.vc_email.setPlaceholderText("name@example.com")
        self.vc_email.textChanged.connect(self.update_payload_size)
        f_vc.addRow("Name:", self.vc_name)
        f_vc.addRow("Phone:", self.vc_phone)
        f_vc.addRow("Email:", self.vc_email)
        self.form_stack.addWidget(p_vc)

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("bulk_folder", self.bulk_folder)
        self.settings.setValue("selected_reader", self.reader_combo.currentText())
        self.settings.setValue("mute_buzzer", self.mute_buzzer_chk.isChecked())
        super().closeEvent(event)

    def format_link_html(self, url):
        safe = html.escape(url, quote=True)
        return (
            f'<a href="{safe}" style="color:{self.c_link}; font-weight:bold; '
            f'text-decoration:underline;">{safe}</a>'
        )

    def linkify_text(self, text):
        escaped = html.escape(text)
        return URL_REGEX.sub(lambda m: self.format_link_html(m.group(1)), escaped)

    def refresh_readers(self, force=False):
        try:
            r_list = readers()
            names = [str(r) for r in r_list]
        except Exception:
            names = []

        if not force and names == self.reader_names:
            return

        self.reader_names = names
        current = self.reader_combo.currentText() or self.settings.value("selected_reader", "")

        self.reader_combo.blockSignals(True)
        self.reader_combo.clear()
        if names:
            self.reader_combo.addItems(names)
            if current in names:
                self.reader_combo.setCurrentText(current)
            else:
                # Prefer contactless / ACS readers over YubiKeys or contact smartcard slots
                preferred = next(
                    (n for n in names if any(k in n.upper() for k in ("ACR", "ACS", "PICC", "NFC", "CL"))),
                    names[0],
                )
                self.reader_combo.setCurrentText(preferred)
        else:
            self.reader_combo.addItem("(No PC/SC reader found)")
        self.reader_combo.blockSignals(False)

    def on_reader_changed(self, text):
        self.card_present = False
        if text and not text.startswith("("):
            self.settings.setValue("selected_reader", text)
            if self.mute_buzzer_chk.isChecked():
                self._buzzer_dirty = True
                self.apply_buzzer_setting()

    def get_selected_reader(self):
        r_list = readers()
        if not r_list:
            return None
        chosen = self.reader_combo.currentText()
        for r in r_list:
            if str(r) == chosen:
                return r
        return r_list[0]

    def on_mute_toggled(self, checked):
        self.settings.setValue("mute_buzzer", checked)
        self._buzzer_dirty = True
        self.apply_buzzer_setting()

    def apply_buzzer_setting(self, conn=None):
        val = 0x00 if self.mute_buzzer_chk.isChecked() else 0xFF
        cmd = [0xFF, 0x00, 0x52, val, 0x00]

        if conn is not None:
            try:
                conn.transmit(cmd)
                self._buzzer_dirty = False
            except Exception:
                pass
            return

        if SCARD_SHARE_DIRECT is None or SCARD_CTL_CODE is None:
            return

        reader = self.get_selected_reader()
        if reader is None:
            return
        try:
            direct_conn = reader.createConnection()
            direct_conn.connect(mode=SCARD_SHARE_DIRECT)
            direct_conn.control(SCARD_CTL_CODE(3500), cmd)
            direct_conn.disconnect()
            self._buzzer_dirty = False
        except Exception:
            # Will retry automatically on next card connect
            pass

    def copy_uid(self):
        if self.last_uid:
            QApplication.clipboard().setText(self.last_uid)
            self.status_label.setText(f"Copied UID to clipboard: {self.last_uid}")

    def copy_content(self):
        if self.last_decoded_summary:
            QApplication.clipboard().setText(self.last_decoded_summary)
            self.status_label.setText("Copied decoded content to clipboard.")

    def update_payload_size(self):
        try:
            tlv = self.build_tlv_from_form()
            nbytes = len(tlv)
        except ValueError:
            nbytes = 0

        if self.last_tag_capacity > 0:
            label = f"Payload: {nbytes} / {self.last_tag_capacity} bytes ({self.last_card_label})"
            color = self.c_err if nbytes > self.last_tag_capacity else self.c_ok
        else:
            label = f"Payload: {nbytes} bytes"
            color = self.c_muted

        self.size_label.setText(label)
        self.size_label.setStyleSheet(f"font-weight: bold; color: {color};")

    def choose_bulk_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Bulk Backup Folder", self.bulk_folder)
        if folder:
            self.bulk_folder = folder
            self.bulk_folder_input.setText(folder)
            self.settings.setValue("bulk_folder", folder)

    def _load_existing_csv_uids(self):
        uids = set()
        csv_path = os.path.join(self.bulk_folder, "collection.csv")
        if os.path.isfile(csv_path):
            try:
                with open(csv_path, "r", encoding="utf-8", newline="") as cf:
                    for row in csv.DictReader(cf):
                        uid = (row.get("UID") or "").strip()
                        if uid:
                            uids.add(uid)
            except Exception:
                pass
        return uids

    def toggle_bulk_mode(self, checked):
        if checked and self.batch_write_active:
            self.batch_write_btn.setChecked(False)

        self.bulk_active = checked
        if checked:
            os.makedirs(self.bulk_folder, exist_ok=True)
            self.bulk_seen_uids = self._load_existing_csv_uids() if self.bulk_skip_csv_chk.isChecked() else set()
            existing_n = len(self.bulk_seen_uids)
            self.bulk_count = 0
            self.bulk_toggle_btn.setText("Stop Bulk Backup")
            self.bulk_toggle_btn.setStyleSheet(f"font-weight: bold; padding: 8px; background-color: {self.c_ok}; color: white;")
            extra = f" ({existing_n} already in CSV)" if existing_n else ""
            self.bulk_status_lbl.setText(f"Active — 0 new saved{extra}")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        else:
            self.bulk_toggle_btn.setText("Start Bulk Backup")
            self.bulk_toggle_btn.setStyleSheet("font-weight: bold; padding: 8px;")
            self.bulk_status_lbl.setText(f"Stopped ({self.bulk_count} saved this session)")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")

    def toggle_batch_write(self, checked):
        if checked:
            if self.bulk_active:
                self.bulk_toggle_btn.setChecked(False)
            try:
                self.batch_payload = self.build_tlv_from_form()
            except ValueError as ve:
                QMessageBox.warning(self, "Missing Input", str(ve))
                self.batch_write_btn.blockSignals(True)
                self.batch_write_btn.setChecked(False)
                self.batch_write_btn.blockSignals(False)
                return

            self.batch_write_active = True
            self.batch_written_uids.clear()
            self.batch_count = 0
            self.batch_write_btn.setText("Stop Batch Write")
            self.batch_write_btn.setStyleSheet(f"font-weight: bold; padding: 8px; background-color: {self.c_link}; color: white;")
            self.batch_status_lbl.setText(f"Batch Write ACTIVE ({len(self.batch_payload)} bytes) — tap tags to write...")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_link};")
        else:
            self.batch_write_active = False
            self.batch_write_btn.setText("Start Batch Write (Auto-Write on Tap)")
            self.batch_write_btn.setStyleSheet("font-weight: bold; padding: 8px;")
            self.batch_status_lbl.setText(f"Batch Write stopped ({self.batch_count} written)")
            self.batch_status_lbl.setStyleSheet(f"color: {self.c_muted};")

    def _handle_bulk_save(self, uid_clean, card_type, raw_bytes, decoded_summary):
        if uid_clean in self.bulk_seen_uids:
            self.bulk_status_lbl.setText(f"Skipped existing ({uid_clean}) | {self.bulk_count} new saved")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
            return

        card_label = ""
        if self.bulk_prompt_chk.isChecked():
            text, ok = QInputDialog.getText(
                self,
                "Name This Card",
                f"UID: {uid_clean}\nContent: {decoded_summary or '(raw/blank)'}\n\nEnter card name (or leave blank for UID):",
            )
            if not ok:
                self.bulk_status_lbl.setText(f"Cancelled ({uid_clean}) | {self.bulk_count} new saved")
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
        self.bulk_status_lbl.setText(f"Saved: {bin_name} ({self.bulk_count} new)")
        self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")

    def poll_reader(self):
        if self.is_busy:
            return
        try:
            self.refresh_readers(force=False)
            reader = self.get_selected_reader()
            if reader is None:
                self.card_present = False
                self.status_label.setText("Waiting for PC/SC NFC reader...")
                return

            conn = reader.createConnection()
            try:
                conn.connect()
            except (NoCardException, CardConnectionException):
                if self.card_present:
                    self.card_present = False
                    self.status_label.setText("Card removed — ready for next tap.")
                return

            if not self.card_present:
                self.card_present = True
                time.sleep(0.12)  # Allow card to settle flat in RF field
                if self._buzzer_dirty:
                    self.apply_buzzer_setting(conn)
                if self.batch_write_active:
                    self._handle_batch_write_tap(reader, conn)
                else:
                    self.read_card(existing_reader=reader, existing_conn=conn)
            else:
                conn.disconnect()
        except Exception:
            pass

    def get_connection(self):
        reader = self.get_selected_reader()
        if reader is None:
            raise RuntimeError("No PC/SC reader found. Check USB connection.")
        conn = reader.createConnection()
        conn.connect()
        if self._buzzer_dirty:
            self.apply_buzzer_setting(conn)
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

    def read_ntag_safe(self, conn):
        expected_pages = None
        cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
        if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4 and cc_data[0] == 0xE1 and cc_data[2] > 0:
            expected_pages = cc_data[2] * 2

        max_pages = expected_pages if expected_pages else 222
        raw = bytearray()
        incomplete = False
        page = 4
        end_page = 4 + max_pages

        while page < end_page:
            remaining = end_page - page

            # Fast path: read 4 pages (16 bytes) per APDU
            if remaining >= 4:
                fast_ok = False
                for _ in range(2):
                    try:
                        data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, page, 0x10])
                        if (sw1, sw2) == (0x90, 0x00) and len(data) == 16:
                            raw.extend(data)
                            page += 4
                            fast_ok = True
                            break
                    except CardConnectionException:
                        pass
                    time.sleep(0.03)
                if fast_ok:
                    continue

            # Fallback / tail pages: read 1 page (4 bytes) with retry
            page_ok = False
            for _ in range(2):
                try:
                    data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, page, 0x04])
                    if (sw1, sw2) == (0x90, 0x00) and len(data) == 4:
                        raw.extend(data)
                        page += 1
                        page_ok = True
                        break
                except CardConnectionException:
                    pass
                time.sleep(0.03)

            if not page_ok:
                if expected_pages is not None:
                    incomplete = True
                break

        if expected_pages is not None and len(raw) < expected_pages * 4:
            incomplete = True

        capacity_bytes = (expected_pages * 4) if expected_pages else len(raw)
        return bytes(raw), incomplete, capacity_bytes

    def write_raw_payload(self, conn, card_type, payload_bytes):
        if "MIFARE Classic" in card_type:
            keys = self.get_candidate_keys()
            padded = payload_bytes + b"\x00" * ((16 - len(payload_bytes) % 16) % 16)
            chunks = [list(padded[i:i + 16]) for i in range(0, len(padded), 16)]
            data_blocks = [b for b in range(4, 64) if (b + 1) % 4 != 0]
            if len(chunks) > len(data_blocks):
                raise RuntimeError(f"Data ({len(payload_bytes)} bytes) exceeds MIFARE Classic 1K capacity ({len(data_blocks) * 16} bytes).")
            for idx, chunk in enumerate(chunks):
                blk = data_blocks[idx]
                k, _ = self.auth_mifare_block(conn, blk, keys)
                if not k:
                    raise RuntimeError(f"Authentication failed on block {blk}. Enter the card's key.")
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, blk, 0x10] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at block {blk} (SW={sw1:02X}{sw2:02X}).")
                # Verify block read-back
                vdata, vsw1, vsw2 = conn.transmit([0xFF, 0xB0, 0x00, blk, 0x10])
                if (vsw1, vsw2) != (0x90, 0x00) or list(vdata) != chunk:
                    raise RuntimeError(f"Verification mismatch at block {blk} — keep card steady and retry.")
        else:
            # Check / auto-initialize blank Capability Container (Page 3)
            cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
            if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4:
                if cc_data == [0x00, 0x00, 0x00, 0x00]:
                    conn.transmit([0xFF, 0xD6, 0x00, 0x03, 0x04, 0xE1, 0x10, 0x12, 0x00])
                    cc_data = [0xE1, 0x10, 0x12, 0x00]
                if cc_data[0] == 0xE1 and cc_data[2] > 0:
                    max_bytes = cc_data[2] * 8
                    if len(payload_bytes) > max_bytes:
                        raise RuntimeError(f"Data ({len(payload_bytes)} bytes) exceeds tag capacity ({max_bytes} bytes).")

            padded = payload_bytes + b"\x00" * ((4 - len(payload_bytes) % 4) % 4)
            for i in range(0, len(padded), 4):
                page = 4 + (i // 4)
                chunk = list(padded[i:i + 4])
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, page, 0x04] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at page {page} (SW={sw1:02X}{sw2:02X}). Tag may be locked or full.")

            # Silent read-back verification
            verified = bytearray()
            total_pages = len(padded) // 4
            for offset in range(total_pages):
                vdata, vsw1, vsw2 = conn.transmit([0xFF, 0xB0, 0x00, 4 + offset, 0x04])
                if (vsw1, vsw2) != (0x90, 0x00):
                    raise RuntimeError("Write verification failed — card moved during write. Tap again.")
                verified.extend(vdata)
            if bytes(verified) != padded:
                raise RuntimeError("Write verification mismatch — tag may be write-protected or moved early.")

    def _handle_batch_write_tap(self, reader, conn):
        self.is_busy = True
        try:
            card_type, uid, _ = self.detect_card(conn)
            uid_clean = uid.replace(" ", "")
            if uid_clean in self.batch_written_uids:
                self.batch_status_lbl.setText(f"Skipped already written ({uid_clean}) | {self.batch_count} total")
                self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
                conn.disconnect()
                return

            self.write_raw_payload(conn, card_type, self.batch_payload)
            conn.disconnect()
            self.batch_written_uids.add(uid_clean)
            self.batch_count += 1
            self.batch_status_lbl.setText(f"Written & verified: {uid_clean} ({self.batch_count} total)")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        except Exception as e:
            try:
                conn.disconnect()
            except Exception:
                pass
            self.batch_status_lbl.setText(f"Batch write error: {e}")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_err};")
        finally:
            self.is_busy = False
            self.read_card()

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
                if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4:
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
        self.last_decoded_summary = ""
        self.save_btn.setEnabled(False)
        self.copy_uid_btn.setEnabled(False)
        self.copy_content_btn.setEnabled(False)
        conn = existing_conn
        try:
            if conn is None:
                reader, conn = self.get_connection()
            else:
                reader = existing_reader

            card_type, uid, _ = self.detect_card(conn)
            self.last_uid = uid.replace(" ", "")

            raw = bytearray()
            locked_sectors = 0
            read_incomplete = False
            capacity_bytes = 0

            if "MIFARE Classic" in card_type:
                keys = self.get_candidate_keys()
                capacity_bytes = 720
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
                            read_incomplete = True
            else:
                ntag_bytes, read_incomplete, capacity_bytes = self.read_ntag_safe(conn)
                raw.extend(ntag_bytes)
                card_type = ntag_label_from_bytes(capacity_bytes)

            self.last_raw_bytes = bytes(raw)
            self.last_tag_capacity = capacity_bytes
            self.last_card_label = card_type
            self.update_payload_size()

            self.copy_uid_btn.setEnabled(bool(self.last_uid))
            self.tag_info_lbl.setText(f"{card_type}  |  UID: {uid}  |  {len(self.last_raw_bytes)} bytes")

            if read_incomplete or is_ndef_truncated(self.last_raw_bytes):
                self.status_label.setText(
                    f"Incomplete read ({len(self.last_raw_bytes)} bytes) — hold card flat and tap again."
                )
                self.output_box.setHtml(
                    f"<p style='color:{self.c_err}; font-weight:bold;'>"
                    "Incomplete read detected (card moved or signal dropped). "
                    "Hold the card flat on the reader and tap again.</p>"
                )
                if self.bulk_active:
                    self.bulk_status_lbl.setText("Incomplete read — re-tap card!")
                    self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_err};")
                return

            self.status_label.setText(f"Reader: {reader}  |  Ready")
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
                        parts.append(f"<li><b>Link / URI:</b> {self.format_link_html(val)}</li>")
                    elif kind == "text":
                        parts.append(f"<li><b>Text:</b> {self.linkify_text(val)}</li>")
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
                        parts.append(f"<li>{self.linkify_text(s)}</li>")
                    parts.append("</ul>")
                else:
                    parts.append("<p><i>No NDEF records or readable text found (tag is blank, formatted, or encrypted).</i></p>")

            self.last_decoded_summary = decoded_summary
            self.copy_content_btn.setEnabled(bool(decoded_summary))
            self.output_box.setHtml("".join(parts))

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
            QMessageBox.information(self, "Cloned", f"Wrote and verified {len(dump_bytes)} bytes to card!")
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
            QMessageBox.information(self, "Success", "Card / sticker written and verified!")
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
