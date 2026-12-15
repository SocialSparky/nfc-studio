#!/usr/bin/env python3
import sys
import os
import re
import csv
import html
import math
import time
import wave
import base64
import shutil
import struct
import getpass
import tempfile
import subprocess
try:
    import winsound
except ImportError:
    winsound = None
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLabel, QLineEdit, QTextBrowser, QPlainTextEdit, QComboBox,
    QMessageBox, QGroupBox, QFileDialog, QStackedWidget, QCheckBox,
    QInputDialog, QTabWidget, QSplitter, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QDialog, QFrame, QAbstractItemView,
    QListWidget, QSlider, QColorDialog, QSpinBox, QScrollArea
)
from PyQt5.QtCore import Qt, QTimer, QSettings, QRectF, QPointF, QBuffer, QIODevice
from PyQt5.QtGui import (
    QPalette, QFontDatabase, QColor, QImage, QPixmap, QPainter, QPainterPath,
    QBrush, QPen, QPolygonF, QLinearGradient, QRadialGradient, QFont
)
from smartcard.System import readers
from smartcard.util import toHexString
from smartcard.Exceptions import NoCardException, CardConnectionException

try:
    from smartcard.scard import SCARD_SHARE_DIRECT, SCARD_CTL_CODE
except ImportError:
    SCARD_SHARE_DIRECT = None
    SCARD_CTL_CODE = None

try:
    import qrcode
    from qrcode.constants import ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q, ERROR_CORRECT_H
except ImportError:
    qrcode = None
    ERROR_CORRECT_L = ERROR_CORRECT_M = ERROR_CORRECT_Q = ERROR_CORRECT_H = None

APP_VERSION = "1.5.0"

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

QR_PRESETS = {
    "Custom": None,
    "Teardrop Ocean": {
        "module": "Teardrop", "eye": "Teardrop", "fg": "#0f172a", "fg2": "#0284c7",
        "grad": "Diagonal", "eye_col": "#2563eb", "bg": "#ffffff", "accent_eye": True,
        "frame": "Bottom Label", "caption": "SCAN ME",
    },
    "Classic Black": {
        "module": "Square", "eye": "Square", "fg": "#000000", "fg2": "#000000",
        "grad": "None", "eye_col": "#000000", "bg": "#ffffff", "accent_eye": False,
        "frame": "None", "caption": "",
    },
    "Liquid Sunset": {
        "module": "Liquid (Connected)", "eye": "Rounded", "fg": "#7c2d12", "fg2": "#ea580c",
        "grad": "Diagonal", "eye_col": "#c2410c", "bg": "#fff7ed", "accent_eye": True,
        "frame": "Full Card (Bottom)", "caption": "SCAN ME",
    },
    "Leaf Forest": {
        "module": "Leaf", "eye": "Leaf", "fg": "#14532d", "fg2": "#16a34a",
        "grad": "Vertical", "eye_col": "#15803d", "bg": "#ffffff", "accent_eye": True,
        "frame": "Bottom Label", "caption": "LEARN MORE",
    },
    "Minimal Dots": {
        "module": "Circles / Dots", "eye": "Circle", "fg": "#1e293b", "fg2": "#4f46e5",
        "grad": "Radial", "eye_col": "#4f46e5", "bg": "#ffffff", "accent_eye": True,
        "frame": "None", "caption": "",
    },
}

DARK_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #16181d;
    color: #e6eaf0;
    font-size: 10pt;
}
QGroupBox {
    background-color: #1e2128;
    border: 1px solid #2e3340;
    border-radius: 10px;
    margin-top: 14px;
    padding: 12px 12px 10px 12px;
    font-weight: bold;
    color: #cdd5e0;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #93c5fd;
}
QFrame#HeaderBar {
    background-color: #1e2128;
    border: 1px solid #2e3340;
    border-radius: 10px;
}
QFrame#BannerBox {
    background-color: #1c2433;
    border: 1px solid #2d4263;
    border-radius: 8px;
}
QFrame#DangerBox {
    background-color: #24181b;
    border: 1px solid #6b2128;
    border-radius: 8px;
}
QFrame#DangerBoxActive {
    background-color: #3b1419;
    border: 2px solid #ef4444;
    border-radius: 8px;
}
QLineEdit, QComboBox, QTextBrowser, QPlainTextEdit, QTableWidget, QListWidget, QSpinBox {
    background-color: #13151a;
    color: #f1f5f9;
    border: 1px solid #323846;
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus, QTextBrowser:focus, QPlainTextEdit:focus, QListWidget:focus {
    border: 1px solid #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #1e2128;
    color: #f1f5f9;
    border: 1px solid #3b82f6;
    selection-background-color: #2563eb;
}
QPushButton {
    background-color: #272c36;
    color: #e6eaf0;
    border: 1px solid #3a4152;
    border-radius: 6px;
    padding: 6px 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #323846;
    border-color: #4f586e;
}
QPushButton:pressed {
    background-color: #1f232c;
}
QPushButton:disabled {
    background-color: #1b1e24;
    color: #646c7a;
    border-color: #272b35;
}
QPushButton[variant="primary"] {
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    color: #ffffff;
}
QPushButton[variant="primary"]:hover {
    background-color: #1d4ed8;
}
QPushButton[variant="success"] {
    background-color: #16a34a;
    border: 1px solid #22c55e;
    color: #ffffff;
}
QPushButton[variant="success"]:hover {
    background-color: #15803d;
}
QPushButton[variant="danger"] {
    background-color: #2b1d20;
    border: 1px solid #7f1d1d;
    color: #f87171;
}
QPushButton[variant="danger"]:hover {
    background-color: #991b1b;
    color: #ffffff;
}
QPushButton[variant="danger_solid"] {
    background-color: #dc2626;
    border: 1px solid #f87171;
    color: #ffffff;
}
QPushButton[variant="danger_solid"]:hover {
    background-color: #b91c1c;
}
QTabWidget::pane {
    border: 1px solid #2e3340;
    border-radius: 8px;
    background-color: #1e2128;
    top: -1px;
    padding: 6px;
}
QTabBar {
    qproperty-drawBase: 0;
}
QTabBar::tab {
    background-color: #16181d;
    color: #9aa3b2;
    border: 1px solid #2e3340;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 7px 12px;
    margin-right: 3px;
    min-width: 0px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #1e2128;
    color: #93c5fd;
    border-color: #3b82f6;
}
QTabBar::tab:hover:!selected {
    background-color: #222630;
    color: #e6eaf0;
}
QHeaderView::section {
    background-color: #222630;
    color: #cbd5e1;
    border: none;
    border-bottom: 1px solid #323846;
    padding: 5px 8px;
    font-weight: bold;
}
QTableWidget {
    gridline-color: #262a34;
    alternate-background-color: #191c22;
}
QProgressBar {
    background-color: #13151a;
    border: 1px solid #323846;
    border-radius: 5px;
    text-align: center;
    color: #e6eaf0;
    height: 18px;
    font-size: 9pt;
}
QProgressBar::chunk {
    background-color: #2563eb;
    border-radius: 4px;
}
QCheckBox {
    spacing: 7px;
    color: #dbe2ec;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #4b5563;
    background-color: #13151a;
}
QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #3b82f6;
}
QSplitter::handle {
    background-color: #262a34;
    width: 4px;
    border-radius: 2px;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: #16181d;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #363c4b;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

LIGHT_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #f4f6f9;
    color: #1e293b;
    font-size: 10pt;
}
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #dbe2ea;
    border-radius: 10px;
    margin-top: 14px;
    padding: 12px 12px 10px 12px;
    font-weight: bold;
    color: #334155;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #1d4ed8;
}
QFrame#HeaderBar {
    background-color: #ffffff;
    border: 1px solid #dbe2ea;
    border-radius: 10px;
}
QFrame#BannerBox {
    background-color: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 8px;
}
QFrame#DangerBox {
    background-color: #fef2f2;
    border: 1px solid #fecaca;
    border-radius: 8px;
}
QFrame#DangerBoxActive {
    background-color: #fee2e2;
    border: 2px solid #dc2626;
    border-radius: 8px;
}
QLineEdit, QComboBox, QTextBrowser, QPlainTextEdit, QTableWidget, QListWidget, QSpinBox {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 8px;
}
QLineEdit:focus, QComboBox:focus {
    border: 1px solid #2563eb;
}
QPushButton {
    background-color: #f1f5f9;
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #e2e8f0;
}
QPushButton[variant="primary"] {
    background-color: #2563eb;
    border: 1px solid #1d4ed8;
    color: #ffffff;
}
QPushButton[variant="primary"]:hover {
    background-color: #1d4ed8;
}
QPushButton[variant="success"] {
    background-color: #16a34a;
    border: 1px solid #15803d;
    color: #ffffff;
}
QPushButton[variant="danger"] {
    background-color: #fef2f2;
    border: 1px solid #fca5a5;
    color: #dc2626;
}
QPushButton[variant="danger"]:hover {
    background-color: #dc2626;
    color: #ffffff;
}
QPushButton[variant="danger_solid"] {
    background-color: #dc2626;
    border: 1px solid #b91c1c;
    color: #ffffff;
}
QTabWidget::pane {
    border: 1px solid #dbe2ea;
    border-radius: 8px;
    background-color: #ffffff;
    top: -1px;
    padding: 6px;
}
QTabBar {
    qproperty-drawBase: 0;
}
QTabBar::tab {
    background-color: #e9eef5;
    color: #475569;
    border: 1px solid #dbe2ea;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 7px 12px;
    margin-right: 3px;
    min-width: 0px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    color: #1d4ed8;
    border-color: #93c5fd;
}
QProgressBar {
    background-color: #e2e8f0;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    text-align: center;
    color: #0f172a;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #2563eb;
    border-radius: 4px;
}
QScrollArea {
    border: none;
    background: transparent;
}
"""


def set_btn_variant(btn, variant):
    btn.setProperty("variant", variant)
    btn.style().unpolish(btn)
    btn.style().polish(btn)


def configure_tabs(tab_widget):
    tab_widget.setElideMode(Qt.ElideNone)
    tab_widget.setUsesScrollButtons(True)
    tab_widget.tabBar().setExpanding(False)


class SoundFeedback:
    """Zero-dependency non-blocking audio chimes using synthesized WAV files."""
    def __init__(self):
        self.player = (
            shutil.which("paplay")
            or shutil.which("pw-play")
            or shutil.which("afplay")
            or shutil.which("aplay")
        )
        safe_user = re.sub(r"[^A-Za-z0-9_-]", "_", getpass.getuser())
        self.sound_dir = os.path.join(tempfile.gettempdir(), f"nfc_studio_audio_{safe_user}")
        self.files = {}
        if self.player or winsound is not None:
            self._prepare_sounds()

    def _write_wav(self, path, segments, sample_rate=22050):
        frames = bytearray()
        for freq, dur_ms, vol in segments:
            n_samples = int(sample_rate * dur_ms / 1000.0)
            fade_in = max(1, int(sample_rate * 0.006))
            fade_out = max(1, int(sample_rate * 0.020))
            for i in range(n_samples):
                if freq <= 0:
                    sample = 0.0
                else:
                    env = 1.0
                    if i < fade_in:
                        env = i / fade_in
                    elif i > n_samples - fade_out:
                        env = max(0.0, (n_samples - i) / fade_out)
                    sample = math.sin(2.0 * math.pi * freq * i / sample_rate) * vol * env
                frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767)))

        with wave.open(path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(bytes(frames))

    def _prepare_sounds(self):
        try:
            os.makedirs(self.sound_dir, exist_ok=True)
            presets = {
                "read_ok": [(880, 85, 0.28)],
                "action_ok": [(660, 75, 0.28), (0, 25, 0.0), (990, 110, 0.30)],
                "error": [(260, 110, 0.35), (0, 45, 0.0), (195, 150, 0.38)],
            }
            for key, segs in presets.items():
                path = os.path.join(self.sound_dir, f"{key}.wav")
                if not os.path.isfile(path):
                    self._write_wav(path, segs)
                self.files[key] = path
        except Exception:
            self.files = {}

    def play(self, kind, enabled=True):
        if not enabled:
            return
        path = self.files.get(kind)
        if path and os.path.isfile(path):
            if winsound is not None:
                try:
                    winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    return
                except Exception:
                    pass
            if self.player:
                try:
                    subprocess.Popen(
                        [self.player, path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    return
                except Exception:
                    pass
        QApplication.beep()


class TapWaitDialog(QDialog):
    """Modal dialog that waits for a card/sticker to touch the reader and executes action_fn."""
    def __init__(self, parent_app, title, prompt_text, action_fn):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.action_fn = action_fn
        self.result_msg = ""
        self.error_msg = ""
        self._dots = 0

        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(450)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        icon_lbl = QLabel("((  NFC  ))")
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("font-size: 20pt; font-weight: bold; color: #3b82f6; padding: 6px;")
        layout.addWidget(icon_lbl)

        self.msg_lbl = QLabel(prompt_text)
        self.msg_lbl.setWordWrap(True)
        self.msg_lbl.setAlignment(Qt.AlignCenter)
        self.msg_lbl.setStyleSheet("font-size: 10.5pt; font-weight: 600;")
        layout.addWidget(self.msg_lbl)

        self.sub_lbl = QLabel("Waiting for card or sticker...")
        self.sub_lbl.setAlignment(Qt.AlignCenter)
        self.sub_lbl.setStyleSheet("color: #94a3b8;")
        layout.addWidget(self.sub_lbl)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        layout.addWidget(cancel_btn, alignment=Qt.AlignCenter)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_for_card)
        self.timer.start(200)

    def _check_for_card(self):
        self._dots = (self._dots + 1) % 4
        reader = self.parent_app.get_selected_reader()
        if reader is None:
            self.sub_lbl.setText("No PC/SC reader connected — plug in reader" + "." * self._dots)
            return

        conn = reader.createConnection()
        try:
            conn.connect()
        except (NoCardException, CardConnectionException):
            self.sub_lbl.setText("Hold card flat against the reader" + "." * self._dots)
            return

        self.timer.stop()
        self.sub_lbl.setText("Tag detected — executing...")
        QApplication.processEvents()
        try:
            time.sleep(0.12)
            if self.parent_app._buzzer_dirty:
                self.parent_app.apply_buzzer_setting(conn)
            card_type, uid, _ = self.parent_app.detect_card(conn)
            self.result_msg = self.action_fn(conn, card_type, uid)
            conn.disconnect()
            self.accept()
        except Exception as e:
            try:
                conn.disconnect()
            except Exception:
                pass
            self.error_msg = str(e)
            self.reject()


class PermanentLockDialog(QDialog):
    """Multi-gate safety confirmation required before permanently locking or unlocking session Mass Lock."""
    REQUIRED_PHRASE = "PERMANENTLY LOCK"

    def __init__(self, parent, current_info="", session_unlock_only=False):
        super().__init__(parent)
        self.session_unlock_only = session_unlock_only
        self.setWindowTitle(
            "Unlock Danger Zone for This Session" if session_unlock_only else "Permanent Read-Only Lock (Irreversible)"
        )
        self.setModal(True)
        self.setFixedWidth(520)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        warn = QLabel(
            "WARNING: Permanent hardware locking sets the NTAG Capability Container, "
            "Dynamic Lock Bytes, and Static Lock Bytes.\n\n"
            "Once locked, an NTAG213/215/216 tag can NEVER be rewritten, formatted, or reused."
        )
        warn.setWordWrap(True)
        warn.setStyleSheet("color: #f87171; font-weight: bold; font-size: 10.5pt;")
        layout.addWidget(warn)

        if current_info and not session_unlock_only:
            info_lbl = QLabel(f"Last detected tag: {current_info}")
            info_lbl.setWordWrap(True)
            info_lbl.setStyleSheet("color: #94a3b8;")
            layout.addWidget(info_lbl)

        self.chk1 = QCheckBox("I understand permanent locking is irreversible.")
        self.chk2 = QCheckBox("I have verified my tag data before locking.")
        self.chk1.toggled.connect(self._validate)
        self.chk2.toggled.connect(self._validate)
        layout.addWidget(self.chk1)
        layout.addWidget(self.chk2)

        self.chk_bypass = QCheckBox("Turn OFF Danger Zone confirmations for this session (enables Mass Auto-Lock)")
        self.chk_bypass.setChecked(session_unlock_only)
        if session_unlock_only:
            self.chk_bypass.setEnabled(False)
        self.chk_bypass.setStyleSheet("color: #fbbf24; font-weight: 600;")
        layout.addWidget(self.chk_bypass)

        layout.addWidget(QLabel(f"Type  {self.REQUIRED_PHRASE}  below to proceed:"))
        self.phrase_input = QLineEdit()
        self.phrase_input.setPlaceholderText(self.REQUIRED_PHRASE)
        self.phrase_input.textChanged.connect(self._validate)
        layout.addWidget(self.phrase_input)

        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        btn_label = "Disable Safety for Session" if session_unlock_only else "Lock Tag Forever"
        self.lock_btn = QPushButton(btn_label)
        set_btn_variant(self.lock_btn, "danger_solid")
        self.lock_btn.setEnabled(False)
        self.lock_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.lock_btn)
        layout.addLayout(btn_row)

    def _validate(self):
        ready = (
            self.chk1.isChecked()
            and self.chk2.isChecked()
            and self.phrase_input.text().strip() == self.REQUIRED_PHRASE
        )
        self.lock_btn.setEnabled(ready)

    def bypass_session(self):
        return self.chk_bypass.isChecked()


# --- NDEF Encoding & Decoding Helpers ---
def wrap_ndef_records(records):
    if not records:
        return b""
    ndef_msg = bytearray()
    total = len(records)
    for idx, (tnf, rec_type, payload) in enumerate(records):
        flags = tnf & 0x07
        if idx == 0:
            flags |= 0x80
        if idx == total - 1:
            flags |= 0x40
        if len(payload) < 256:
            flags |= 0x10
            ndef_msg.extend(bytes([flags, len(rec_type), len(payload)]) + rec_type + payload)
        else:
            ndef_msg.extend(
                bytes([flags, len(rec_type)])
                + len(payload).to_bytes(4, "big")
                + rec_type
                + payload
            )

    if len(ndef_msg) < 255:
        return bytes([0x03, len(ndef_msg)]) + bytes(ndef_msg) + b"\xFE"
    return (
        bytes([0x03, 0xFF, (len(ndef_msg) >> 8) & 0xFF, len(ndef_msg) & 0xFF])
        + bytes(ndef_msg)
        + b"\xFE"
    )


def build_uri_record(uri_str):
    prefix_code = 0x00
    rest = uri_str
    for code, prefix in sorted(URI_PREFIXES.items(), key=lambda x: -len(x[1])):
        if prefix and uri_str.startswith(prefix):
            prefix_code = code
            rest = uri_str[len(prefix):]
            break
    return (0x01, b"U", bytes([prefix_code]) + rest.encode("utf-8"))


def build_text_record(text):
    lang = b"en"
    return (0x01, b"T", bytes([len(lang)]) + lang + text.encode("utf-8"))


def build_wifi_record(ssid, password, security):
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
    return (0x02, b"application/vnd.wfa.wsc", wsc_tlv(0x100E, cred_body))


def build_vcard_record(name, phone, email):
    lines = ["BEGIN:VCARD", "VERSION:3.0"]
    if name:
        lines.append(f"FN:{name}")
    if phone:
        lines.append(f"TEL:{phone}")
    if email:
        lines.append(f"EMAIL:{email}")
    lines.append("END:VCARD")
    return (0x02, b"text/vcard", "\n".join(lines).encode("utf-8"))


def build_aar_record(package_name):
    return (0x04, b"android.com:pkg", package_name.strip().encode("utf-8"))


def escape_qr_wifi(val):
    return re.sub(r'([\\;,:"])', r'\\\1', val or "")


def format_wifi_qr(ssid, password, security):
    t = "nopass" if "Open" in security else "WPA"
    return f"WIFI:T:{t};S:{escape_qr_wifi(ssid)};P:{escape_qr_wifi(password)};;"


def encode_uri_tlv(uri_str):
    return wrap_ndef_records([build_uri_record(uri_str)])


def encode_text_tlv(text):
    return wrap_ndef_records([build_text_record(text)])


def decode_wifi_wsc_fields(payload):
    ssid, pw, auth_val = "", "", 0x0020
    pos = 0
    while pos + 4 <= len(payload):
        tag = int.from_bytes(payload[pos:pos + 2], "big")
        length = int.from_bytes(payload[pos + 2:pos + 4], "big")
        val = payload[pos + 4:pos + 4 + length]
        if tag == 0x100E:
            return decode_wifi_wsc_fields(val)
        elif tag == 0x1045:
            ssid = val.decode("utf-8", errors="replace")
        elif tag == 0x1027:
            pw = val.decode("utf-8", errors="replace")
        elif tag == 0x1003 and len(val) == 2:
            auth_val = int.from_bytes(val, "big")
        pos += 4 + length
    sec = "Open (No Password)" if auth_val == 0x0001 else "WPA2/WPA3-Personal"
    return ssid, pw, sec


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
            results.append(("url", uri, uri))
        elif tnf == 0x01 and rec_type == b"T" and payload:
            lang_len = payload[0] & 0x3F
            txt = payload[1 + lang_len:].decode("utf-8", errors="replace")
            results.append(("text", txt, txt))
        elif tnf == 0x02 and rec_type == b"application/vnd.wfa.wsc":
            ssid, pw, sec = decode_wifi_wsc_fields(payload)
            display = f"SSID: {ssid}  |  Password: {pw or '(None)'}"
            qr_str = format_wifi_qr(ssid, pw, sec)
            results.append(("wifi", display, qr_str))
        elif tnf == 0x02 and rec_type in (b"text/vcard", b"text/x-vcard"):
            vc = payload.decode("utf-8", errors="replace")
            results.append(("vcard", vc, vc))
        elif tnf == 0x04 and rec_type == b"android.com:pkg":
            pkg = payload.decode("utf-8", errors="replace")
            results.append(("aar", pkg, f"https://play.google.com/store/apps/details?id={pkg}"))
        else:
            raw_txt = f"{rec_type.decode('ascii', errors='replace')}: {payload.hex()}"
            results.append(("raw", raw_txt, ""))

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


def bytes_to_ascii(data):
    return "".join(chr(b) if 32 <= b <= 126 else "." for b in data)


def used_byte_count(raw_bytes):
    return len(raw_bytes.rstrip(b"\x00"))


def format_ntag_hex(cc_bytes, user_bytes):
    lines = [
        "Page  Offset  Hex Bytes     ASCII  Notes",
        "----  ------  -----------   -----  -------------------------",
    ]
    if cc_bytes:
        hex_str = " ".join(f"{b:02X}" for b in cc_bytes)
        note = "Capability Container (CC)"
        if len(cc_bytes) == 4 and cc_bytes[0] == 0xE1:
            ro = " [READ-ONLY]" if (cc_bytes[3] & 0x0F) == 0x0F else ""
            note += f" — {cc_bytes[2] * 8} B{ro}"
        lines.append(f"003   0x000C  {hex_str:<11}   {bytes_to_ascii(cc_bytes):<4}   {note}")

    for i in range(0, len(user_bytes), 4):
        chunk = user_bytes[i:i + 4]
        page = 4 + (i // 4)
        offset = page * 4
        hex_str = " ".join(f"{b:02X}" for b in chunk)
        note = ""
        if page == 4:
            note = "User Memory (NDEF TLV)" if chunk[:1] == b"\x03" else "User Memory Start"
        lines.append(f"{page:03d}   0x{offset:04X}  {hex_str:<11}   {bytes_to_ascii(chunk):<4}   {note}")

    return "\n".join(lines) if len(lines) > 2 else "(No page data captured)"


def format_mifare_hex(mifare_blocks):
    lines = [
        "Sec  Blk  Hex Bytes (16 bytes)                             ASCII",
        "---  ---  -----------------------------------------------  ----------------",
    ]
    for sector, blk, data in mifare_blocks:
        if data is None:
            lines.append(f"S{sector:02d}  {blk:03d}  -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --  [Locked sector]")
        elif len(data) == 0:
            lines.append(f"S{sector:02d}  {blk:03d}  ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ??  [Read error]")
        else:
            hex_str = " ".join(f"{b:02X}" for b in data)
            lines.append(f"S{sector:02d}  {blk:03d}  {hex_str:<47}  {bytes_to_ascii(data)}")

    return "\n".join(lines) if len(lines) > 2 else "(No block data captured)"


# =============================================================================
# STYLED QR CODE RENDERER (Teardrop, Leaf, Liquid, Stars, Gradients, Frames)
# =============================================================================
def rel_luminance(col):
    def ch(v):
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(col.red()) + 0.7152 * ch(col.green()) + 0.0722 * ch(col.blue())


def contrast_ratio(c1, c2):
    l1, l2 = rel_luminance(c1), rel_luminance(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def is_in_finder(r, c, n):
    return (r < 7 and c < 7) or (r < 7 and c >= n - 7) or (r >= n - 7 and c < 7)


def make_corner_rect_path(rect, tl, tr, br, bl):
    """Build a QPainterPath for a rectangle with independent per-corner radii."""
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    max_r = min(w, h) / 2.0
    tl = max(0.0, min(tl, max_r))
    tr = max(0.0, min(tr, max_r))
    br = max(0.0, min(br, max_r))
    bl = max(0.0, min(bl, max_r))

    path = QPainterPath()
    path.moveTo(x + tl, y)
    path.lineTo(x + w - tr, y)
    if tr > 0:
        path.arcTo(QRectF(x + w - 2 * tr, y, 2 * tr, 2 * tr), 90.0, -90.0)
    path.lineTo(x + w, y + h - br)
    if br > 0:
        path.arcTo(QRectF(x + w - 2 * br, y + h - 2 * br, 2 * br, 2 * br), 0.0, -90.0)
    path.lineTo(x + bl, y + h)
    if bl > 0:
        path.arcTo(QRectF(x, y + h - 2 * bl, 2 * bl, 2 * bl), 270.0, -90.0)
    path.lineTo(x, y + tl)
    if tl > 0:
        path.arcTo(QRectF(x, y, 2 * tl, 2 * tl), 180.0, -90.0)
    path.closeSubpath()
    return path


def svg_corner_rect_d(x, y, w, h, tl, tr, br, bl):
    """Build an SVG path string matching make_corner_rect_path."""
    max_r = min(w, h) / 2.0
    tl = max(0.0, min(tl, max_r))
    tr = max(0.0, min(tr, max_r))
    br = max(0.0, min(br, max_r))
    bl = max(0.0, min(bl, max_r))

    d = [f"M{x+tl:.2f},{y:.2f}", f"H{x+w-tr:.2f}"]
    if tr > 0:
        d.append(f"A{tr:.2f},{tr:.2f} 0 0 1 {x+w:.2f},{y+tr:.2f}")
    d.append(f"V{y+h-br:.2f}")
    if br > 0:
        d.append(f"A{br:.2f},{br:.2f} 0 0 1 {x+w-br:.2f},{y+h:.2f}")
    d.append(f"H{x+bl:.2f}")
    if bl > 0:
        d.append(f"A{bl:.2f},{bl:.2f} 0 0 1 {x:.2f},{y+h-bl:.2f}")
    d.append(f"V{y+tl:.2f}")
    if tl > 0:
        d.append(f"A{tl:.2f},{tl:.2f} 0 0 1 {x+tl:.2f},{y:.2f}")
    d.append("Z")
    return " ".join(d)


def build_qr_matrix(data_text, ec_label):
    if qrcode is None:
        return None
    ec_map = {
        "L (7%)": ERROR_CORRECT_L,
        "M (15%)": ERROR_CORRECT_M,
        "Q (25%)": ERROR_CORRECT_Q,
        "H (30% - Logo)": ERROR_CORRECT_H,
    }
    qr = qrcode.QRCode(
        version=None,
        error_correction=ec_map.get(ec_label, ERROR_CORRECT_H),
        box_size=1,
        border=0,
    )
    qr.add_data(data_text)
    qr.make(fit=True)
    return qr.get_matrix()


def _qr_canvas_geometry(size_px, frame_style, caption_text):
    use_frame = frame_style != "None" and (bool(caption_text.strip()) or "Card" in frame_style)
    if not use_frame:
        return size_px, size_px, 0.0, 0.0, float(size_px), 0.0, False

    banner_h = int(round(size_px * 0.16))
    is_card = "Card" in frame_style
    pad = int(round(size_px * 0.05)) if is_card else 0
    total_w = size_px + 2 * pad
    total_h = size_px + banner_h + (2 * pad if is_card else 0)
    is_top = "Top" in frame_style
    qr_x = float(pad)
    qr_y = float(pad + banner_h) if is_top else float(pad)
    banner_y = float(pad) if is_top else float(pad + size_px)
    return total_w, total_h, qr_x, qr_y, float(size_px), float(banner_h), True


def render_styled_qr_image(
    matrix, size_px, module_style, eye_style, fg_color, fg_color2, gradient_mode,
    bg_color, eye_color, transparent_bg=False, quiet_zone=3,
    logo_path="", logo_scale_pct=22, logo_backdrop="Rounded Box",
    frame_style="None", caption_text=""
):
    total_w, total_h, qr_x, qr_y, qr_side, banner_h, use_frame = _qr_canvas_geometry(
        size_px, frame_style, caption_text
    )
    n = len(matrix)
    total_mods = n + 2 * quiet_zone
    cell = qr_side / float(total_mods)

    img = QImage(total_w, total_h, QImage.Format_ARGB32)
    img.fill(Qt.transparent if transparent_bg else bg_color)

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)

    is_card = "Card" in frame_style
    is_top = "Top" in frame_style

    # Draw Card / Banner Background if enabled
    if use_frame:
        frame_col = eye_color
        if is_card:
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(frame_col))
            p.drawRoundedRect(QRectF(0, 0, total_w, total_h), total_w * 0.05, total_w * 0.05)
            p.setBrush(QBrush(bg_color))
            p.drawRoundedRect(QRectF(qr_x, qr_y, qr_side, qr_side), qr_side * 0.035, qr_side * 0.035)
        else:
            banner_y = 0.0 if is_top else qr_side
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(frame_col))
            p.drawRoundedRect(
                QRectF(qr_side * 0.04, banner_y + banner_h * 0.12, qr_side * 0.92, banner_h * 0.76),
                banner_h * 0.25, banner_h * 0.25,
            )

    # Setup foreground brush (Solid or Gradient)
    if gradient_mode == "Diagonal":
        grad = QLinearGradient(qr_x, qr_y, qr_x + qr_side, qr_y + qr_side)
        grad.setColorAt(0.0, fg_color)
        grad.setColorAt(1.0, fg_color2)
        fg_brush = QBrush(grad)
    elif gradient_mode == "Vertical":
        grad = QLinearGradient(qr_x, qr_y, qr_x, qr_y + qr_side)
        grad.setColorAt(0.0, fg_color)
        grad.setColorAt(1.0, fg_color2)
        fg_brush = QBrush(grad)
    elif gradient_mode == "Radial":
        grad = QRadialGradient(qr_x + qr_side / 2.0, qr_y + qr_side / 2.0, qr_side * 0.55)
        grad.setColorAt(0.0, fg_color2)
        grad.setColorAt(1.0, fg_color)
        fg_brush = QBrush(grad)
    else:
        fg_brush = QBrush(fg_color)

    # Calculate centered logo exclusion box
    has_logo = bool(logo_path and os.path.isfile(logo_path))
    logo_box_px = None
    logo_mod_min = logo_mod_max = -1.0
    if has_logo:
        logo_frac = max(0.10, min(0.28, logo_scale_pct / 100.0))
        qr_inner_px = n * cell
        box_w = qr_inner_px * logo_frac
        cx = qr_x + qr_side / 2.0
        cy = qr_y + qr_side / 2.0
        logo_box_px = QRectF(cx - box_w / 2.0, cy - box_w / 2.0, box_w, box_w)
        pad_mods = (n * logo_frac) / 2.0 + 0.45
        mid = n / 2.0
        logo_mod_min = mid - pad_mods
        logo_mod_max = mid + pad_mods

    def is_data_dark(rr, cc):
        if rr < 0 or cc < 0 or rr >= n or cc >= n:
            return False
        if not matrix[rr][cc] or is_in_finder(rr, cc, n):
            return False
        if has_logo and logo_backdrop != "None":
            if (logo_mod_min <= rr + 0.5 <= logo_mod_max) and (logo_mod_min <= cc + 0.5 <= logo_mod_max):
                return False
        return True

    # Draw Data Modules
    p.setPen(Qt.NoPen)
    p.setBrush(fg_brush)

    for r in range(n):
        for c in range(n):
            if not is_data_dark(r, c):
                continue

            x = qr_x + (quiet_zone + c) * cell
            y = qr_y + (quiet_zone + r) * cell

            if module_style == "Square":
                p.drawRect(QRectF(x, y, cell + 0.3, cell + 0.3))
            elif module_style == "Rounded":
                inset = cell * 0.07
                rad = cell * 0.32
                p.drawRoundedRect(QRectF(x + inset, y + inset, cell - 2 * inset, cell - 2 * inset), rad, rad)
            elif module_style == "Circles / Dots":
                inset = cell * 0.09
                p.drawEllipse(QRectF(x + inset, y + inset, cell - 2 * inset, cell - 2 * inset))
            elif module_style == "Teardrop":
                inset = cell * 0.06
                rect = QRectF(x + inset, y + inset, cell - 2 * inset, cell - 2 * inset)
                rad = rect.width() * 0.5
                p.drawPath(make_corner_rect_path(rect, rad, 0.0, rad, rad))
            elif module_style == "Leaf":
                inset = cell * 0.06
                rect = QRectF(x + inset, y + inset, cell - 2 * inset, cell - 2 * inset)
                rad = rect.width() * 0.5
                p.drawPath(make_corner_rect_path(rect, 0.0, rad, 0.0, rad))
            elif module_style == "Liquid (Connected)":
                top = is_data_dark(r - 1, c)
                bot = is_data_dark(r + 1, c)
                lft = is_data_dark(r, c - 1)
                rgt = is_data_dark(r, c + 1)
                rad = cell * 0.44
                rect = QRectF(x, y, cell + 0.25, cell + 0.25)
                p.drawPath(make_corner_rect_path(
                    rect,
                    0.0 if (top or lft) else rad,
                    0.0 if (top or rgt) else rad,
                    0.0 if (bot or rgt) else rad,
                    0.0 if (bot or lft) else rad,
                ))
            elif module_style == "Horizontal Bars":
                left_conn = is_data_dark(r, c - 1)
                right_conn = is_data_dark(r, c + 1)
                inset_y = cell * 0.11
                lx = x if left_conn else x + cell * 0.09
                rx = (x + cell + 0.3) if right_conn else (x + cell - cell * 0.09)
                rad = (cell - 2 * inset_y) * 0.44
                p.drawRoundedRect(QRectF(lx, y + inset_y, rx - lx, cell - 2 * inset_y), rad, rad)
            elif module_style == "Vertical Bars":
                top_conn = is_data_dark(r - 1, c)
                bot_conn = is_data_dark(r + 1, c)
                inset_x = cell * 0.11
                ty = y if top_conn else y + cell * 0.09
                by = (y + cell + 0.3) if bot_conn else (y + cell - cell * 0.09)
                rad = (cell - 2 * inset_x) * 0.44
                p.drawRoundedRect(QRectF(x + inset_x, ty, cell - 2 * inset_x, by - ty), rad, rad)
            elif module_style == "Diamonds":
                cx_m, cy_m, half = x + cell / 2.0, y + cell / 2.0, cell * 0.48
                p.drawPolygon(QPolygonF([
                    QPointF(cx_m, cy_m - half), QPointF(cx_m + half, cy_m),
                    QPointF(cx_m, cy_m + half), QPointF(cx_m - half, cy_m),
                ]))
            elif module_style == "Stars":
                cx_m, cy_m = x + cell / 2.0, y + cell / 2.0
                r_out, r_in = cell * 0.50, cell * 0.24
                pts = []
                for k in range(8):
                    ang = k * math.pi / 4.0
                    rr_s = r_out if k % 2 == 0 else r_in
                    pts.append(QPointF(cx_m + rr_s * math.cos(ang), cy_m + rr_s * math.sin(ang)))
                p.drawPolygon(QPolygonF(pts))

    # Draw 3 Finder Eyes
    def draw_finder(top_r, top_c):
        fx = qr_x + (quiet_zone + top_c) * cell
        fy = qr_y + (quiet_zone + top_r) * cell
        outer = QRectF(fx, fy, 7 * cell, 7 * cell)
        mid_cut = QRectF(fx + cell, fy + cell, 5 * cell, 5 * cell)
        inner = QRectF(fx + 2 * cell, fy + 2 * cell, 3 * cell, 3 * cell)

        ring_path = QPainterPath()
        ring_path.setFillRule(Qt.OddEvenFill)

        if eye_style == "Circle":
            ring_path.addEllipse(outer)
            ring_path.addEllipse(mid_cut)
            inner_path = QPainterPath()
            inner_path.addEllipse(inner)
        elif eye_style == "Rounded":
            ring_path.addRoundedRect(outer, cell * 1.6, cell * 1.6)
            ring_path.addRoundedRect(mid_cut, cell * 1.0, cell * 1.0)
            inner_path = QPainterPath()
            inner_path.addRoundedRect(inner, cell * 0.85, cell * 0.85)
        elif eye_style == "Teardrop":
            ring_path.addPath(make_corner_rect_path(outer, cell * 2.5, 0.0, cell * 2.5, cell * 2.5))
            ring_path.addPath(make_corner_rect_path(mid_cut, cell * 1.7, 0.0, cell * 1.7, cell * 1.7))
            inner_path = make_corner_rect_path(inner, cell * 1.35, 0.0, cell * 1.35, cell * 1.35)
        elif eye_style == "Leaf":
            ring_path.addPath(make_corner_rect_path(outer, 0.0, cell * 2.5, 0.0, cell * 2.5))
            ring_path.addPath(make_corner_rect_path(mid_cut, 0.0, cell * 1.7, 0.0, cell * 1.7))
            inner_path = make_corner_rect_path(inner, 0.0, cell * 1.35, 0.0, cell * 1.35)
        elif eye_style == "Dot in Square":
            ring_path.addRect(outer)
            ring_path.addRect(mid_cut)
            inner_path = QPainterPath()
            inner_path.addEllipse(inner)
        elif eye_style == "Dot in Rounded":
            ring_path.addRoundedRect(outer, cell * 1.6, cell * 1.6)
            ring_path.addRoundedRect(mid_cut, cell * 1.0, cell * 1.0)
            inner_path = QPainterPath()
            inner_path.addEllipse(inner)
        else:  # Square
            ring_path.addRect(outer)
            ring_path.addRect(mid_cut)
            inner_path = QPainterPath()
            inner_path.addRect(inner)

        p.setBrush(QBrush(eye_color))
        p.drawPath(ring_path)
        p.drawPath(inner_path)

    draw_finder(0, 0)
    draw_finder(0, n - 7)
    draw_finder(n - 7, 0)

    # Draw Center Logo
    if has_logo and logo_box_px is not None:
        logo_pix = QPixmap(logo_path)
        if not logo_pix.isNull():
            pad_l = cell * 0.45
            bg_rect = logo_box_px.adjusted(-pad_l, -pad_l, pad_l, pad_l)
            if logo_backdrop != "None" and not transparent_bg:
                p.setBrush(QBrush(bg_color))
                p.setPen(Qt.NoPen)
                if logo_backdrop == "Circle":
                    p.drawEllipse(bg_rect)
                elif logo_backdrop == "Rounded Box":
                    p.drawRoundedRect(bg_rect, cell * 1.1, cell * 1.1)
                else:
                    p.drawRect(bg_rect)

            scaled = logo_pix.scaled(
                int(logo_box_px.width()),
                int(logo_box_px.height()),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            lx = logo_box_px.center().x() - scaled.width() / 2.0
            ly = logo_box_px.center().y() - scaled.height() / 2.0

            p.save()
            if logo_backdrop == "Circle":
                clip = QPainterPath()
                clip.addEllipse(logo_box_px)
                p.setClipPath(clip)
            elif logo_backdrop == "Rounded Box":
                clip = QPainterPath()
                clip.addRoundedRect(logo_box_px, cell * 0.7, cell * 0.7)
                p.setClipPath(clip)
            p.drawPixmap(int(round(lx)), int(round(ly)), scaled)
            p.restore()

    # Draw Frame Caption Text
    if use_frame and caption_text.strip():
        banner_y = (qr_y - banner_h) if is_top else (qr_y + qr_side)
        text_rect = QRectF(qr_x, banner_y, qr_side, banner_h)
        txt_col = QColor("#ffffff") if rel_luminance(eye_color) < 0.45 else QColor("#0f172a")
        font = QFont("Sans Serif")
        font.setBold(True)
        font.setPixelSize(max(12, int(banner_h * 0.44)))
        p.setFont(font)
        p.setPen(QPen(txt_col))
        p.drawText(text_rect, Qt.AlignCenter, caption_text.strip())

    p.end()
    return img


def render_styled_qr_svg(
    matrix, size_px, module_style, eye_style, fg_hex, fg2_hex, gradient_mode,
    bg_hex, eye_hex, transparent_bg=False, quiet_zone=3,
    logo_path="", logo_scale_pct=22, logo_backdrop="Rounded Box",
    frame_style="None", caption_text=""
):
    total_w, total_h, qr_x, qr_y, qr_side, banner_h, use_frame = _qr_canvas_geometry(
        size_px, frame_style, caption_text
    )
    n = len(matrix)
    total_mods = n + 2 * quiet_zone
    cell = qr_side / float(total_mods)
    has_logo = bool(logo_path and os.path.isfile(logo_path))

    logo_mod_min = logo_mod_max = -1.0
    box_w = 0.0
    if has_logo:
        logo_frac = max(0.10, min(0.28, logo_scale_pct / 100.0))
        box_w = n * cell * logo_frac
        pad_mods = (n * logo_frac) / 2.0 + 0.45
        mid = n / 2.0
        logo_mod_min = mid - pad_mods
        logo_mod_max = mid + pad_mods

    def is_data_dark(rr, cc):
        if rr < 0 or cc < 0 or rr >= n or cc >= n:
            return False
        if not matrix[rr][cc] or is_in_finder(rr, cc, n):
            return False
        if has_logo and logo_backdrop != "None":
            if (logo_mod_min <= rr + 0.5 <= logo_mod_max) and (logo_mod_min <= cc + 0.5 <= logo_mod_max):
                return False
        return True

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" width="{total_w}" height="{total_h}">'
    ]

    fill_ref = fg_hex
    if gradient_mode != "None":
        if gradient_mode == "Diagonal":
            parts.append(
                f'<defs><linearGradient id="qrGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
                f'<stop offset="0%" stop-color="{fg_hex}"/><stop offset="100%" stop-color="{fg2_hex}"/>'
                f'</linearGradient></defs>'
            )
        elif gradient_mode == "Vertical":
            parts.append(
                f'<defs><linearGradient id="qrGrad" x1="0%" y1="0%" x2="0%" y2="100%">'
                f'<stop offset="0%" stop-color="{fg_hex}"/><stop offset="100%" stop-color="{fg2_hex}"/>'
                f'</linearGradient></defs>'
            )
        else:  # Radial
            parts.append(
                f'<defs><radialGradient id="qrGrad" cx="50%" cy="50%" r="55%">'
                f'<stop offset="0%" stop-color="{fg2_hex}"/><stop offset="100%" stop-color="{fg_hex}"/>'
                f'</radialGradient></defs>'
            )
        fill_ref = "url(#qrGrad)"

    if not transparent_bg:
        parts.append(f'<rect width="{total_w}" height="{total_h}" fill="{bg_hex}"/>')

    is_card = "Card" in frame_style
    is_top = "Top" in frame_style
    if use_frame:
        if is_card:
            parts.append(f'<rect width="{total_w}" height="{total_h}" rx="{total_w*0.05:.2f}" fill="{eye_hex}"/>')
            parts.append(f'<rect x="{qr_x:.2f}" y="{qr_y:.2f}" width="{qr_side:.2f}" height="{qr_side:.2f}" rx="{qr_side*0.035:.2f}" fill="{bg_hex}"/>')
        else:
            banner_y = 0.0 if is_top else qr_side
            parts.append(
                f'<rect x="{qr_side*0.04:.2f}" y="{banner_y+banner_h*0.12:.2f}" '
                f'width="{qr_side*0.92:.2f}" height="{banner_h*0.76:.2f}" rx="{banner_h*0.25:.2f}" fill="{eye_hex}"/>'
            )

    for r in range(n):
        for c in range(n):
            if not is_data_dark(r, c):
                continue
            x = qr_x + (quiet_zone + c) * cell
            y = qr_y + (quiet_zone + r) * cell

            if module_style == "Circles / Dots":
                rad = cell * 0.41
                parts.append(f'<circle cx="{x+cell/2:.2f}" cy="{y+cell/2:.2f}" r="{rad:.2f}" fill="{fill_ref}"/>')
            elif module_style == "Rounded":
                inset = cell * 0.07
                rad = cell * 0.32
                parts.append(f'<rect x="{x+inset:.2f}" y="{y+inset:.2f}" width="{cell-2*inset:.2f}" height="{cell-2*inset:.2f}" rx="{rad:.2f}" fill="{fill_ref}"/>')
            elif module_style == "Teardrop":
                inset = cell * 0.06
                w = cell - 2 * inset
                d = svg_corner_rect_d(x + inset, y + inset, w, w, w * 0.5, 0.0, w * 0.5, w * 0.5)
                parts.append(f'<path d="{d}" fill="{fill_ref}"/>')
            elif module_style == "Leaf":
                inset = cell * 0.06
                w = cell - 2 * inset
                d = svg_corner_rect_d(x + inset, y + inset, w, w, 0.0, w * 0.5, 0.0, w * 0.5)
                parts.append(f'<path d="{d}" fill="{fill_ref}"/>')
            elif module_style == "Liquid (Connected)":
                top = is_data_dark(r - 1, c)
                bot = is_data_dark(r + 1, c)
                lft = is_data_dark(r, c - 1)
                rgt = is_data_dark(r, c + 1)
                rad = cell * 0.44
                d = svg_corner_rect_d(
                    x, y, cell + 0.25, cell + 0.25,
                    0.0 if (top or lft) else rad,
                    0.0 if (top or rgt) else rad,
                    0.0 if (bot or rgt) else rad,
                    0.0 if (bot or lft) else rad,
                )
                parts.append(f'<path d="{d}" fill="{fill_ref}"/>')
            elif module_style == "Diamonds":
                cx_m, cy_m, half = x + cell / 2.0, y + cell / 2.0, cell * 0.48
                pts = f"{cx_m:.2f},{cy_m-half:.2f} {cx_m+half:.2f},{cy_m:.2f} {cx_m:.2f},{cy_m+half:.2f} {cx_m-half:.2f},{cy_m:.2f}"
                parts.append(f'<polygon points="{pts}" fill="{fill_ref}"/>')
            elif module_style == "Stars":
                cx_m, cy_m = x + cell / 2.0, y + cell / 2.0
                r_out, r_in = cell * 0.50, cell * 0.24
                pts = " ".join(
                    f"{cx_m + (r_out if k % 2 == 0 else r_in) * math.cos(k * math.pi / 4.0):.2f},"
                    f"{cy_m + (r_out if k % 2 == 0 else r_in) * math.sin(k * math.pi / 4.0):.2f}"
                    for k in range(8)
                )
                parts.append(f'<polygon points="{pts}" fill="{fill_ref}"/>')
            elif module_style == "Horizontal Bars":
                inset_y = cell * 0.11
                rad = (cell - 2 * inset_y) * 0.44
                parts.append(f'<rect x="{x:.2f}" y="{y+inset_y:.2f}" width="{cell+0.25:.2f}" height="{cell-2*inset_y:.2f}" rx="{rad:.2f}" fill="{fill_ref}"/>')
            elif module_style == "Vertical Bars":
                inset_x = cell * 0.11
                rad = (cell - 2 * inset_x) * 0.44
                parts.append(f'<rect x="{x+inset_x:.2f}" y="{y:.2f}" width="{cell-2*inset_x:.2f}" height="{cell+0.25:.2f}" rx="{rad:.2f}" fill="{fill_ref}"/>')
            else:
                parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cell+0.25:.2f}" height="{cell+0.25:.2f}" fill="{fill_ref}"/>')

    for top_r, top_c in ((0, 0), (0, n - 7), (n - 7, 0)):
        fx = qr_x + (quiet_zone + top_c) * cell
        fy = qr_y + (quiet_zone + top_r) * cell
        if eye_style == "Circle":
            cx_f, cy_f = fx + 3.5 * cell, fy + 3.5 * cell
            parts.append(f'<circle cx="{cx_f:.2f}" cy="{cy_f:.2f}" r="{3.0*cell:.2f}" fill="none" stroke="{eye_hex}" stroke-width="{cell:.2f}"/>')
            parts.append(f'<circle cx="{cx_f:.2f}" cy="{cy_f:.2f}" r="{1.5*cell:.2f}" fill="{eye_hex}"/>')
        elif eye_style == "Teardrop":
            d_out = svg_corner_rect_d(fx, fy, 7 * cell, 7 * cell, cell * 2.5, 0.0, cell * 2.5, cell * 2.5)
            d_cut = svg_corner_rect_d(fx + cell, fy + cell, 5 * cell, 5 * cell, cell * 1.7, 0.0, cell * 1.7, cell * 1.7)
            d_in = svg_corner_rect_d(fx + 2 * cell, fy + 2 * cell, 3 * cell, 3 * cell, cell * 1.35, 0.0, cell * 1.35, cell * 1.35)
            parts.append(f'<path fill-rule="evenodd" d="{d_out} {d_cut}" fill="{eye_hex}"/>')
            parts.append(f'<path d="{d_in}" fill="{eye_hex}"/>')
        elif eye_style == "Leaf":
            d_out = svg_corner_rect_d(fx, fy, 7 * cell, 7 * cell, 0.0, cell * 2.5, 0.0, cell * 2.5)
            d_cut = svg_corner_rect_d(fx + cell, fy + cell, 5 * cell, 5 * cell, 0.0, cell * 1.7, 0.0, cell * 1.7)
            d_in = svg_corner_rect_d(fx + 2 * cell, fy + 2 * cell, 3 * cell, 3 * cell, 0.0, cell * 1.35, 0.0, cell * 1.35)
            parts.append(f'<path fill-rule="evenodd" d="{d_out} {d_cut}" fill="{eye_hex}"/>')
            parts.append(f'<path d="{d_in}" fill="{eye_hex}"/>')
        elif eye_style == "Dot in Square":
            cx_f, cy_f = fx + 3.5 * cell, fy + 3.5 * cell
            parts.append(f'<rect x="{fx+0.5*cell:.2f}" y="{fy+0.5*cell:.2f}" width="{6*cell:.2f}" height="{6*cell:.2f}" fill="none" stroke="{eye_hex}" stroke-width="{cell:.2f}"/>')
            parts.append(f'<circle cx="{cx_f:.2f}" cy="{cy_f:.2f}" r="{1.5*cell:.2f}" fill="{eye_hex}"/>')
        elif eye_style == "Dot in Rounded":
            cx_f, cy_f = fx + 3.5 * cell, fy + 3.5 * cell
            parts.append(f'<rect x="{fx+0.5*cell:.2f}" y="{fy+0.5*cell:.2f}" width="{6*cell:.2f}" height="{6*cell:.2f}" rx="{cell*1.2:.2f}" fill="none" stroke="{eye_hex}" stroke-width="{cell:.2f}"/>')
            parts.append(f'<circle cx="{cx_f:.2f}" cy="{cy_f:.2f}" r="{1.5*cell:.2f}" fill="{eye_hex}"/>')
        elif eye_style == "Rounded":
            parts.append(f'<rect x="{fx+0.5*cell:.2f}" y="{fy+0.5*cell:.2f}" width="{6*cell:.2f}" height="{6*cell:.2f}" rx="{cell*1.2:.2f}" fill="none" stroke="{eye_hex}" stroke-width="{cell:.2f}"/>')
            parts.append(f'<rect x="{fx+2*cell:.2f}" y="{fy+2*cell:.2f}" width="{3*cell:.2f}" height="{3*cell:.2f}" rx="{cell*0.8:.2f}" fill="{eye_hex}"/>')
        else:
            parts.append(f'<rect x="{fx+0.5*cell:.2f}" y="{fy+0.5*cell:.2f}" width="{6*cell:.2f}" height="{6*cell:.2f}" fill="none" stroke="{eye_hex}" stroke-width="{cell:.2f}"/>')
            parts.append(f'<rect x="{fx+2*cell:.2f}" y="{fy+2*cell:.2f}" width="{3*cell:.2f}" height="{3*cell:.2f}" fill="{eye_hex}"/>')

    if has_logo and box_w > 0:
        logo_pix = QPixmap(logo_path)
        if not logo_pix.isNull():
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            logo_pix.save(buf, "PNG")
            b64 = base64.b64encode(bytes(buf.data())).decode("ascii")
            cx, cy = qr_x + qr_side / 2.0, qr_y + qr_side / 2.0
            pad_l = cell * 0.45
            if logo_backdrop != "None" and not transparent_bg:
                bw = box_w + 2 * pad_l
                if logo_backdrop == "Circle":
                    parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{bw/2:.2f}" fill="{bg_hex}"/>')
                elif logo_backdrop == "Rounded Box":
                    parts.append(f'<rect x="{cx-bw/2:.2f}" y="{cy-bw/2:.2f}" width="{bw:.2f}" height="{bw:.2f}" rx="{cell*1.1:.2f}" fill="{bg_hex}"/>')
                else:
                    parts.append(f'<rect x="{cx-bw/2:.2f}" y="{cy-bw/2:.2f}" width="{bw:.2f}" height="{bw:.2f}" fill="{bg_hex}"/>')
            parts.append(
                f'<image x="{cx-box_w/2:.2f}" y="{cy-box_w/2:.2f}" width="{box_w:.2f}" height="{box_w:.2f}" '
                f'preserveAspectRatio="xMidYMid meet" href="data:image/png;base64,{b64}"/>'
            )

    if use_frame and caption_text.strip():
        banner_y = (qr_y - banner_h) if is_top else (qr_y + qr_side)
        txt_hex = "#ffffff" if rel_luminance(QColor(eye_hex)) < 0.45 else "#0f172a"
        font_sz = max(12, int(banner_h * 0.44))
        parts.append(
            f'<text x="{qr_x + qr_side/2:.2f}" y="{banner_y + banner_h*0.64:.2f}" '
            f'text-anchor="middle" font-family="sans-serif" font-weight="bold" '
            f'font-size="{font_sz}" fill="{txt_hex}">{html.escape(caption_text.strip())}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


class NFCStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"NFC Studio v{APP_VERSION}")
        self.settings = QSettings("NFCStudio", "App")
        self.audio = SoundFeedback()

        self.last_raw_bytes = b""
        self.last_uid = ""
        self.last_decoded_summary = ""
        self.last_qr_text = ""
        self.last_tag_capacity = 0
        self.last_card_label = ""
        self.card_present = False
        self.is_busy = False
        self.reader_names = []
        self._buzzer_dirty = False

        # Session history & Diff sources
        self.scan_history = []
        self.diff_file_a = None
        self.diff_file_b = None

        # Multi-record builder queue
        self.multi_records = []

        # QR Studio state
        self.qr_fg_color = QColor("#0f172a")
        self.qr_fg2_color = QColor("#0284c7")
        self.qr_bg_color = QColor("#ffffff")
        self.qr_eye_color = QColor("#2563eb")
        self.qr_logo_path = ""
        self.last_qr_matrix = None

        # Danger Zone session state (strictly in-memory, always safe on restart)
        self.danger_zone_bypassed = False
        self.mass_lock_active = False
        self.mass_lock_count = 0
        self.mass_lock_seen_uids = set()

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

        # Bulk collection restore state
        self.bulk_restore_active = False
        self.restore_items = []
        self.restore_index = 0
        self.restore_written_uids = set()
        self.restore_done_count = 0

        # Accent defaults
        self.c_link = "#60a5fa"
        self.c_ok = "#4ade80"
        self.c_err = "#f87171"
        self.c_warn = "#fbbf24"
        self.c_muted = "#94a3b8"

        self.setMinimumSize(1080, 740)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(10)

        # --- Top Header Bar ---
        header = QFrame()
        header.setObjectName("HeaderBar")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 14, 10)
        header_layout.setSpacing(8)

        row1 = QHBoxLayout()
        title_lbl = QLabel(f"NFC Studio  <span style='font-size:9.5pt; color:#94a3b8;'>v{APP_VERSION}</span>")
        title_lbl.setStyleSheet("font-size: 13.5pt; font-weight: bold;")
        row1.addWidget(title_lbl)
        row1.addSpacing(12)

        row1.addWidget(QLabel("Reader:"))
        self.reader_combo = QComboBox()
        self.reader_combo.currentTextChanged.connect(self.on_reader_changed)
        row1.addWidget(self.reader_combo, stretch=1)

        self.refresh_readers_btn = QPushButton("Refresh")
        self.refresh_readers_btn.clicked.connect(lambda: self.refresh_readers(force=True))
        row1.addWidget(self.refresh_readers_btn)

        row1.addSpacing(8)
        row1.addWidget(QLabel("Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light", "System"])
        saved_theme = self.settings.value("theme", "Dark")
        if saved_theme in ("Dark", "Light", "System"):
            self.theme_combo.setCurrentText(saved_theme)
        self.theme_combo.currentTextChanged.connect(self.apply_theme)
        row1.addWidget(self.theme_combo)
        header_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.status_label = QLabel("Ready — place a card or sticker on the NFC reader.")
        self.status_label.setWordWrap(True)
        row2.addWidget(self.status_label, stretch=1)

        self.audio_feedback_chk = QCheckBox("PC Audio Chimes")
        self.audio_feedback_chk.setChecked(self.settings.value("audio_feedback", True, type=bool))
        self.audio_feedback_chk.toggled.connect(lambda c: self.settings.setValue("audio_feedback", c))
        row2.addWidget(self.audio_feedback_chk)

        self.mute_buzzer_chk = QCheckBox("Mute Reader Buzzer (ACR122U)")
        self.mute_buzzer_chk.setChecked(self.settings.value("mute_buzzer", False, type=bool))
        self.mute_buzzer_chk.toggled.connect(self.on_mute_toggled)
        row2.addWidget(self.mute_buzzer_chk)
        header_layout.addLayout(row2)

        root_layout.addWidget(header)

        # --- Main Side-by-Side Workspace ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # === LEFT PANEL: Card Inspector ===
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(8)

        inspect_box = QGroupBox("Card Inspector")
        inspect_layout = QVBoxLayout(inspect_box)
        inspect_layout.setSpacing(8)

        self.tag_info_lbl = QLabel("No tag read yet — tap a card or sticker.")
        inspect_layout.addWidget(self.tag_info_lbl)

        mem_row = QHBoxLayout()
        mem_row.addWidget(QLabel("Memory:"))
        self.mem_bar = QProgressBar()
        self.mem_bar.setRange(0, 100)
        self.mem_bar.setValue(0)
        self.mem_bar.setFormat("No tag")
        mem_row.addWidget(self.mem_bar, stretch=1)
        inspect_layout.addLayout(mem_row)

        copy_row = QHBoxLayout()
        self.copy_uid_btn = QPushButton("Copy UID")
        self.copy_uid_btn.setEnabled(False)
        self.copy_uid_btn.clicked.connect(self.copy_uid)
        copy_row.addWidget(self.copy_uid_btn)

        self.copy_content_btn = QPushButton("Copy Text")
        self.copy_content_btn.setEnabled(False)
        self.copy_content_btn.clicked.connect(self.copy_content)
        copy_row.addWidget(self.copy_content_btn)

        self.copy_hex_btn = QPushButton("Copy Hex")
        self.copy_hex_btn.setEnabled(False)
        self.copy_hex_btn.clicked.connect(self.copy_hex)
        copy_row.addWidget(self.copy_hex_btn)

        self.send_qr_btn = QPushButton("Make QR")
        self.send_qr_btn.setEnabled(False)
        self.send_qr_btn.clicked.connect(self.send_current_to_qr)
        copy_row.addWidget(self.send_qr_btn)
        copy_row.addStretch()
        inspect_layout.addLayout(copy_row)

        self.view_tabs = QTabWidget()
        configure_tabs(self.view_tabs)

        self.output_box = QTextBrowser()
        self.output_box.setOpenExternalLinks(True)
        self.output_box.setHtml("<p style='color:#94a3b8;'>Tap a card or sticker on your reader to view decoded NDEF records, links, and raw strings.</p>")
        self.view_tabs.addTab(self.output_box, "Decoded")

        self.hex_box = QPlainTextEdit()
        self.hex_box.setReadOnly(True)
        self.hex_box.setLineWrapMode(QPlainTextEdit.NoWrap)
        fixed_font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        fixed_font.setPointSize(9)
        self.hex_box.setFont(fixed_font)
        self.hex_box.setPlainText("Place a card or sticker on the reader to inspect pages/blocks.")
        self.view_tabs.addTab(self.hex_box, "Hex")

        self._build_history_tab()
        self._build_diff_tab()

        inspect_layout.addWidget(self.view_tabs, stretch=1)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("MIFARE Key:"))
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Optional 12-hex key (auto-tries defaults)")
        key_row.addWidget(self.key_input, stretch=1)
        inspect_layout.addLayout(key_row)

        action_row = QHBoxLayout()
        self.read_btn = QPushButton("Re-Read")
        set_btn_variant(self.read_btn, "primary")
        self.read_btn.clicked.connect(lambda: self.read_card())
        action_row.addWidget(self.read_btn)

        self.save_btn = QPushButton("Save Dump")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_dump)
        action_row.addWidget(self.save_btn)

        self.clone_btn = QPushButton("Clone File")
        self.clone_btn.clicked.connect(self.clone_from_file)
        action_row.addWidget(self.clone_btn)

        self.format_btn = QPushButton("Format / Wipe")
        set_btn_variant(self.format_btn, "danger")
        self.format_btn.clicked.connect(self.format_card)
        action_row.addWidget(self.format_btn)
        inspect_layout.addLayout(action_row)

        left_layout.addWidget(inspect_box, stretch=1)
        splitter.addWidget(left_panel)

        # === RIGHT PANEL: Write, QR Studio, Backup, Restore ===
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(4, 0, 0, 0)

        self.tabs = QTabWidget()
        configure_tabs(self.tabs)
        self._build_write_tab()
        self._build_qr_tab()
        self._build_bulk_backup_tab()
        self._build_bulk_restore_tab()
        right_layout.addWidget(self.tabs, stretch=1)

        splitter.addWidget(right_panel)
        splitter.setSizes([580, 660])
        root_layout.addWidget(splitter, stretch=1)

        # Apply theme & window size
        self.apply_theme(self.theme_combo.currentText())

        geom = self.settings.value("geometry_v15")
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(1260, 840)

        self.refresh_readers(force=True)
        if self.mute_buzzer_chk.isChecked():
            self._buzzer_dirty = True
            self.apply_buzzer_setting()

        self.update_payload_size()
        self.update_qr_preview()
        self._refresh_danger_zone_ui()

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll_reader)
        self.poll_timer.start(450)

    def apply_theme(self, theme_name):
        self.settings.setValue("theme", theme_name)
        app = QApplication.instance()
        if theme_name == "Dark":
            app.setStyle("Fusion")
            app.setStyleSheet(DARK_QSS)
            self.c_link, self.c_ok, self.c_err, self.c_warn, self.c_muted = "#60a5fa", "#4ade80", "#f87171", "#fbbf24", "#94a3b8"
        elif theme_name == "Light":
            app.setStyle("Fusion")
            app.setStyleSheet(LIGHT_QSS)
            self.c_link, self.c_ok, self.c_err, self.c_warn, self.c_muted = "#1d4ed8", "#16a34a", "#dc2626", "#d97706", "#64748b"
        else:
            app.setStyleSheet("")
            is_dark = self.palette().color(QPalette.Window).lightness() < 128
            self.c_link = "#60a5fa" if is_dark else "#1565c0"
            self.c_ok = "#4ade80" if is_dark else "#2e7d32"
            self.c_err = "#f87171" if is_dark else "#c62828"
            self.c_warn = "#fbbf24" if is_dark else "#d97706"
            self.c_muted = "#94a3b8" if is_dark else "#555555"

        self.tag_info_lbl.setStyleSheet(f"color: {self.c_muted}; font-weight: 600;")
        self.update_payload_size()

    # =========================================================================
    # LEFT TABS: History & Tag Diff
    # =========================================================================
    def _build_history_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(6, 8, 6, 6)
        layout.setSpacing(8)

        self.history_table = QTableWidget(0, 4)
        self.history_table.setHorizontalHeaderLabels(["Time", "Type", "UID", "Content"])
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.itemDoubleClicked.connect(self.load_selected_history_entry)
        layout.addWidget(self.history_table, stretch=1)

        btn_row = QHBoxLayout()
        btn_view = QPushButton("Inspect")
        btn_view.clicked.connect(self.load_selected_history_entry)
        btn_row.addWidget(btn_view)

        btn_qr = QPushButton("Send to QR")
        btn_qr.clicked.connect(self.send_history_to_qr)
        btn_row.addWidget(btn_qr)

        btn_save = QPushButton("Save .bin")
        btn_save.clicked.connect(self.save_history_dump)
        btn_row.addWidget(btn_save)

        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.clear_history)
        btn_row.addWidget(btn_clear)
        layout.addLayout(btn_row)

        self.view_tabs.addTab(tab, "History")

    def _build_diff_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(6, 8, 6, 6)
        layout.setSpacing(8)

        row_a = QHBoxLayout()
        row_a.addWidget(QLabel("Source A:"))
        self.diff_combo_a = QComboBox()
        self.diff_combo_a.addItem("Current Read Tag")
        self.diff_combo_a.currentIndexChanged.connect(self.run_tag_diff)
        row_a.addWidget(self.diff_combo_a, stretch=1)
        btn_a = QPushButton("Load .bin...")
        btn_a.clicked.connect(lambda: self.load_diff_file("A"))
        row_a.addWidget(btn_a)
        layout.addLayout(row_a)

        row_b = QHBoxLayout()
        row_b.addWidget(QLabel("Source B:"))
        self.diff_combo_b = QComboBox()
        self.diff_combo_b.addItem("(Choose file or history tag)")
        self.diff_combo_b.currentIndexChanged.connect(self.run_tag_diff)
        row_b.addWidget(self.diff_combo_b, stretch=1)
        btn_b = QPushButton("Load .bin...")
        btn_b.clicked.connect(lambda: self.load_diff_file("B"))
        row_b.addWidget(btn_b)
        layout.addLayout(row_b)

        opt_row = QHBoxLayout()
        self.diff_only_changes_chk = QCheckBox("Only show differences")
        self.diff_only_changes_chk.toggled.connect(self.run_tag_diff)
        opt_row.addWidget(self.diff_only_changes_chk)
        opt_row.addStretch()
        self.diff_summary_lbl = QLabel("Pick two sources to compare.")
        self.diff_summary_lbl.setStyleSheet("font-weight: 600; color: #94a3b8;")
        opt_row.addWidget(self.diff_summary_lbl)
        layout.addLayout(opt_row)

        self.diff_output = QTextBrowser()
        fixed_font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        fixed_font.setPointSize(9)
        self.diff_output.setFont(fixed_font)
        self.diff_output.setHtml("<p style='color:#94a3b8;'>Compare your current tag against a saved .bin backup or another tag from Session History.</p>")
        layout.addWidget(self.diff_output, stretch=1)

        self.view_tabs.addTab(tab, "Diff")

    def _add_to_history(self, uid, card_type, raw_bytes, decoded_summary, qr_text, decoded_html, hex_text, capacity):
        if not raw_bytes:
            return
        if self.scan_history and self.scan_history[0]["uid"] == uid and self.scan_history[0]["raw_bytes"] == raw_bytes:
            return

        entry = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "uid": uid,
            "card_type": card_type,
            "raw_bytes": raw_bytes,
            "decoded_summary": decoded_summary,
            "qr_text": qr_text,
            "decoded_html": decoded_html,
            "hex_text": hex_text,
            "capacity": capacity,
        }
        self.scan_history.insert(0, entry)
        self._refresh_history_and_diff_lists()

    def _refresh_history_and_diff_lists(self):
        self.history_table.setRowCount(0)
        for item in self.scan_history:
            r = self.history_table.rowCount()
            self.history_table.insertRow(r)
            self.history_table.setItem(r, 0, QTableWidgetItem(item["time"]))
            self.history_table.setItem(r, 1, QTableWidgetItem(item["card_type"]))
            self.history_table.setItem(r, 2, QTableWidgetItem(item["uid"]))
            self.history_table.setItem(r, 3, QTableWidgetItem(item["decoded_summary"] or "(raw/blank)"))

        self.view_tabs.setTabText(2, f"History ({len(self.scan_history)})" if self.scan_history else "History")

        for combo, is_a in ((self.diff_combo_a, True), (self.diff_combo_b, False)):
            prev_data = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            if is_a:
                combo.addItem("Current Read Tag", ("current", 0))
                if self.diff_file_a:
                    combo.addItem(f"File: {self.diff_file_a[0]}", ("file_a", 0))
            else:
                combo.addItem("(Choose file or history tag)", ("none", 0))
                if self.diff_file_b:
                    combo.addItem(f"File: {self.diff_file_b[0]}", ("file_b", 0))
                combo.addItem("Current Read Tag", ("current", 0))

            for idx, h in enumerate(self.scan_history):
                label = f"[{h['time']}] {h['card_type']} {h['uid'][-6:]}"
                if h["decoded_summary"]:
                    label += f" — {h['decoded_summary'][:24]}"
                combo.addItem(label, ("history", idx))

            if prev_data is not None:
                found = combo.findData(prev_data)
                if found >= 0:
                    combo.setCurrentIndex(found)
            combo.blockSignals(False)

        self.run_tag_diff()

    def _selected_history_entry(self):
        sel = self.history_table.selectedItems()
        if not sel:
            return None
        row = sel[0].row()
        return self.scan_history[row] if 0 <= row < len(self.scan_history) else None

    def load_selected_history_entry(self):
        entry = self._selected_history_entry()
        if not entry:
            return
        self.last_uid = entry["uid"].replace(" ", "")
        self.last_raw_bytes = entry["raw_bytes"]
        self.last_decoded_summary = entry["decoded_summary"]
        self.last_qr_text = entry["qr_text"]
        self.last_tag_capacity = entry["capacity"]
        self.last_card_label = entry["card_type"]

        self.tag_info_lbl.setText(f"{entry['card_type']}  |  UID: {entry['uid']}  (History {entry['time']})")
        self.output_box.setHtml(entry["decoded_html"])
        self.hex_box.setPlainText(entry["hex_text"])
        self.save_btn.setEnabled(True)
        self.copy_uid_btn.setEnabled(True)
        self.copy_hex_btn.setEnabled(True)
        self.copy_content_btn.setEnabled(bool(entry["decoded_summary"]))
        self.send_qr_btn.setEnabled(bool(entry["qr_text"]))
        self.update_payload_size()
        self.view_tabs.setCurrentIndex(0)

    def send_history_to_qr(self):
        entry = self._selected_history_entry()
        if not entry or not entry["qr_text"]:
            QMessageBox.information(self, "No QR Content", "Select a history item with readable URL, Wi-Fi, vCard, or text content.")
            return
        self.qr_text_input.setPlainText(entry["qr_text"])
        self.tabs.setCurrentIndex(1)

    def save_history_dump(self):
        entry = self._selected_history_entry()
        if not entry:
            return
        uid_clean = entry["uid"].replace(" ", "")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save History Dump", f"nfc_dump_{uid_clean}.bin", "NFC Dump Files (*.bin *.mfd);;All Files (*)"
        )
        if path:
            with open(path, "wb") as f:
                f.write(entry["raw_bytes"])
            self.play_sound("action_ok")

    def clear_history(self):
        self.scan_history.clear()
        self._refresh_history_and_diff_lists()

    def load_diff_file(self, slot):
        path, _ = QFileDialog.getOpenFileName(
            self, f"Load .bin for Source {slot}", self.bulk_folder, "NFC Dump Files (*.bin *.mfd);;All Files (*)"
        )
        if not path:
            return
        with open(path, "rb") as f:
            data = f.read()
        if slot == "A":
            self.diff_file_a = (os.path.basename(path), data)
            self._refresh_history_and_diff_lists()
            idx = self.diff_combo_a.findData(("file_a", 0))
            if idx >= 0:
                self.diff_combo_a.setCurrentIndex(idx)
        else:
            self.diff_file_b = (os.path.basename(path), data)
            self._refresh_history_and_diff_lists()
            idx = self.diff_combo_b.findData(("file_b", 0))
            if idx >= 0:
                self.diff_combo_b.setCurrentIndex(idx)
        self.run_tag_diff()

    def _resolve_diff_source(self, combo):
        meta = combo.currentData()
        if not meta:
            return None, b""
        kind, idx = meta
        if kind == "current":
            return "Current Tag", self.last_raw_bytes
        if kind == "file_a" and self.diff_file_a:
            return self.diff_file_a
        if kind == "file_b" and self.diff_file_b:
            return self.diff_file_b
        if kind == "history" and 0 <= idx < len(self.scan_history):
            h = self.scan_history[idx]
            return f"History {h['uid'][-6:]}", h["raw_bytes"]
        return None, b""

    def run_tag_diff(self):
        name_a, bytes_a = self._resolve_diff_source(self.diff_combo_a)
        name_b, bytes_b = self._resolve_diff_source(self.diff_combo_b)
        if not name_a or not name_b or (not bytes_a and not bytes_b):
            self.diff_summary_lbl.setText("Pick two non-empty sources to compare.")
            self.diff_summary_lbl.setStyleSheet(f"font-weight: 600; color: {self.c_muted};")
            return

        max_len = max(len(bytes_a), len(bytes_b))
        only_diff = self.diff_only_changes_chk.isChecked()
        diff_bytes = 0
        diff_pages = 0

        rows_html = [
            "<pre style='margin:0; font-family:monospace; font-size:9pt;'>",
            f"<b>Page  Source A ({len(bytes_a)} B)        Source B ({len(bytes_b)} B)        Status</b>\n",
            "----  --------------------  --------------------  ------\n",
        ]

        for offset in range(0, max_len, 4):
            page = 4 + (offset // 4)
            ca = bytes_a[offset:offset + 4]
            cb = bytes_b[offset:offset + 4]
            page_diff = False
            hex_a_parts = []
            hex_b_parts = []

            for i in range(4):
                ba = ca[i] if i < len(ca) else None
                bb = cb[i] if i < len(cb) else None
                sa = f"{ba:02X}" if ba is not None else "--"
                sb = f"{bb:02X}" if bb is not None else "--"
                if ba != bb:
                    page_diff = True
                    diff_bytes += 1
                    hex_a_parts.append(f"<span style='background:#7c2d12; color:#fde68a; font-weight:bold;'>{sa}</span>")
                    hex_b_parts.append(f"<span style='background:#1e3a8a; color:#bfdbfe; font-weight:bold;'>{sb}</span>")
                else:
                    hex_a_parts.append(sa)
                    hex_b_parts.append(sb)

            if page_diff:
                diff_pages += 1
            if only_diff and not page_diff:
                continue

            pad_a = " ".join(hex_a_parts)
            pad_b = " ".join(hex_b_parts)
            asc_a = html.escape(bytes_to_ascii(ca))
            asc_b = html.escape(bytes_to_ascii(cb))
            status_tag = (
                f"<span style='color:{self.c_err}; font-weight:bold;'>DIFF</span>"
                if page_diff else f"<span style='color:{self.c_muted};'>same</span>"
            )
            rows_html.append(f"{page:03d}   {pad_a}  {asc_a:<4}  |  {pad_b}  {asc_b:<4}  {status_tag}\n")

        rows_html.append("</pre>")

        if diff_bytes == 0:
            self.diff_summary_lbl.setText(f"Identical ({len(bytes_a)} bytes match 100%)")
            self.diff_summary_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        else:
            self.diff_summary_lbl.setText(f"{diff_bytes} differing byte(s) across {diff_pages} page(s)")
            self.diff_summary_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_err};")

        self.diff_output.setHtml("".join(rows_html))

    # =========================================================================
    # RIGHT TAB 1: Write, Multi-Record Builder, Batch Write & Danger Zone
    # =========================================================================
    def _build_write_tab(self):
        tab = QWidget()
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(6, 8, 6, 6)
        outer.setSpacing(10)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Record:"))
        self.write_type = QComboBox()
        self.write_type.addItems([
            "Web Link (URL)",
            "Plain Text",
            "Wi-Fi Network",
            "Phone Number",
            "Email Address",
            "SMS Message",
            "Contact (vCard)",
            "Android App (AAR)",
        ])
        type_row.addWidget(self.write_type, stretch=1)

        self.size_label = QLabel("Payload: 0 B")
        type_row.addWidget(self.size_label)
        outer.addLayout(type_row)

        self.form_stack = QStackedWidget()
        self._build_write_forms()
        self.write_type.currentIndexChanged.connect(self.form_stack.setCurrentIndex)
        self.write_type.currentIndexChanged.connect(self.update_payload_size)
        outer.addWidget(self.form_stack)

        # Multi-Record Queue Box
        multi_box = QGroupBox("Multi-Record NDEF Builder (Optional)")
        multi_layout = QVBoxLayout(multi_box)
        multi_layout.setSpacing(6)

        m_ctrl = QHBoxLayout()
        self.btn_add_record = QPushButton("+ Add Form to Queue")
        self.btn_add_record.clicked.connect(self.add_record_to_queue)
        m_ctrl.addWidget(self.btn_add_record, stretch=1)

        btn_up = QPushButton("Up")
        btn_up.clicked.connect(lambda: self.move_record(-1))
        m_ctrl.addWidget(btn_up)

        btn_dn = QPushButton("Down")
        btn_dn.clicked.connect(lambda: self.move_record(1))
        m_ctrl.addWidget(btn_dn)

        btn_rm = QPushButton("Remove")
        btn_rm.clicked.connect(self.remove_selected_record)
        m_ctrl.addWidget(btn_rm)

        btn_clr = QPushButton("Clear")
        btn_clr.clicked.connect(self.clear_record_queue)
        m_ctrl.addWidget(btn_clr)
        multi_layout.addLayout(m_ctrl)

        self.record_list = QListWidget()
        self.record_list.setMaximumHeight(92)
        multi_layout.addWidget(self.record_list)
        outer.addWidget(multi_box)

        # Write / Batch Write Controls
        action_row = QHBoxLayout()
        self.write_btn = QPushButton("Write to Card / Sticker")
        set_btn_variant(self.write_btn, "primary")
        self.write_btn.clicked.connect(self.write_card)
        action_row.addWidget(self.write_btn, stretch=1)

        self.batch_write_btn = QPushButton("Start Batch Write")
        self.batch_write_btn.setCheckable(True)
        self.batch_write_btn.toggled.connect(self.toggle_batch_write)
        action_row.addWidget(self.batch_write_btn, stretch=1)
        outer.addLayout(action_row)

        self.batch_status_lbl = QLabel("Writes immediately if a tag is on the reader, or prompts you to approach.")
        self.batch_status_lbl.setWordWrap(True)
        self.batch_status_lbl.setStyleSheet("color: #94a3b8; font-size: 9.5pt;")
        outer.addWidget(self.batch_status_lbl)

        # Danger Zone: Permanent Lock + Session Mass Lock Override
        self.danger_frame = QFrame()
        self.danger_frame.setObjectName("DangerBox")
        d_outer = QVBoxLayout(self.danger_frame)
        d_outer.setContentsMargins(10, 8, 10, 8)
        d_outer.setSpacing(6)

        self.danger_lbl = QLabel("<b>Danger Zone:</b> Make NTAG213/215/216 permanently read-only (irreversible).")
        self.danger_lbl.setWordWrap(True)
        self.danger_lbl.setStyleSheet("font-size: 9.5pt;")
        d_outer.addWidget(self.danger_lbl)

        d_btns = QHBoxLayout()
        self.perm_lock_btn = QPushButton("Permanent Lock...")
        set_btn_variant(self.perm_lock_btn, "danger")
        self.perm_lock_btn.clicked.connect(self.permanent_lock_card)
        d_btns.addWidget(self.perm_lock_btn)

        self.mass_lock_btn = QPushButton("Start Mass Lock (Auto-Tap)")
        self.mass_lock_btn.setCheckable(True)
        self.mass_lock_btn.setVisible(False)
        set_btn_variant(self.mass_lock_btn, "danger_solid")
        self.mass_lock_btn.toggled.connect(self.toggle_mass_lock)
        d_btns.addWidget(self.mass_lock_btn)

        self.danger_session_btn = QPushButton("Disable Confirm (Session)...")
        self.danger_session_btn.clicked.connect(self.toggle_danger_zone_session)
        d_btns.addWidget(self.danger_session_btn)
        d_btns.addStretch()
        d_outer.addLayout(d_btns)

        outer.addWidget(self.danger_frame)
        outer.addStretch()
        self.tabs.addTab(tab, "Write")

    def _refresh_danger_zone_ui(self):
        if self.danger_zone_bypassed:
            self.danger_frame.setObjectName("DangerBoxActive")
            self.perm_lock_btn.setText("Permanent Lock (Instant)")
            set_btn_variant(self.perm_lock_btn, "danger_solid")
            self.mass_lock_btn.setVisible(True)
            self.danger_session_btn.setText("Re-Enable Safety")
            if self.mass_lock_active:
                self.danger_lbl.setText(
                    f"<b>MASS LOCK ACTIVE ({self.mass_lock_count} locked):</b> "
                    "Every NTAG213/215/216 tapped will be PERMANENTLY LOCKED automatically!"
                )
            else:
                self.danger_lbl.setText(
                    "<b>SESSION SAFETY OFF:</b> Permanent Lock confirmations are bypassed until you re-enable safety or restart."
                )
        else:
            self.danger_frame.setObjectName("DangerBox")
            self.perm_lock_btn.setText("Permanent Lock...")
            set_btn_variant(self.perm_lock_btn, "danger")
            self.mass_lock_btn.setVisible(False)
            self.danger_session_btn.setText("Disable Confirm (Session)...")
            self.danger_lbl.setText(
                "<b>Danger Zone:</b> Make NTAG213/215/216 permanently read-only (irreversible)."
            )
        self.danger_frame.style().unpolish(self.danger_frame)
        self.danger_frame.style().polish(self.danger_frame)

    def toggle_danger_zone_session(self):
        if self.danger_zone_bypassed:
            if self.mass_lock_active:
                self.mass_lock_btn.setChecked(False)
            self.danger_zone_bypassed = False
            self._refresh_danger_zone_ui()
            self.status_label.setText("Danger Zone safety confirmations re-enabled.")
        else:
            dlg = PermanentLockDialog(self, session_unlock_only=True)
            if dlg.exec_() == QDialog.Accepted:
                self.danger_zone_bypassed = True
                self._refresh_danger_zone_ui()
                self.status_label.setText("Danger Zone confirmations disabled for this session (Mass Lock ready).")

    def toggle_mass_lock(self, checked):
        if checked:
            if not self.danger_zone_bypassed:
                self.mass_lock_btn.blockSignals(True)
                self.mass_lock_btn.setChecked(False)
                self.mass_lock_btn.blockSignals(False)
                return
            self.stop_other_auto_modes(keep="mass_lock")
            self.mass_lock_active = True
            self.mass_lock_count = 0
            self.mass_lock_seen_uids.clear()
            self.mass_lock_btn.setText("Stop Mass Lock")
            self._refresh_danger_zone_ui()
        else:
            self.mass_lock_active = False
            self.mass_lock_btn.setText("Start Mass Lock (Auto-Tap)")
            self._refresh_danger_zone_ui()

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
        f_wifi.addRow("SSID:", self.wifi_ssid)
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

        p_aar = QWidget()
        f_aar = QFormLayout(p_aar)
        self.aar_pkg = QLineEdit()
        self.aar_pkg.setPlaceholderText("com.example.myapp (launches app on Android tap)")
        self.aar_pkg.textChanged.connect(self.update_payload_size)
        f_aar.addRow("Package:", self.aar_pkg)
        self.form_stack.addWidget(p_aar)

    def build_single_record_from_form(self):
        idx = self.write_type.currentIndex()
        if idx == 0:
            val = self.url_input.text().strip()
            if not val:
                raise ValueError("Enter a URL first.")
            return f"URL: {val}", build_uri_record(val), val
        elif idx == 1:
            val = self.text_input.text().strip()
            if not val:
                raise ValueError("Enter text first.")
            return f"Text: {val[:45]}", build_text_record(val), val
        elif idx == 2:
            ssid = self.wifi_ssid.text().strip()
            if not ssid:
                raise ValueError("Enter a Wi-Fi Network Name (SSID).")
            sec = self.wifi_sec.currentText()
            pw = self.wifi_pass.text()
            return f"Wi-Fi: {ssid} ({sec})", build_wifi_record(ssid, pw, sec), format_wifi_qr(ssid, pw, sec)
        elif idx == 3:
            num = self.phone_input.text().strip()
            if not num:
                raise ValueError("Enter a phone number.")
            uri = num if num.startswith("tel:") else f"tel:{num}"
            return f"Phone: {num}", build_uri_record(uri), uri
        elif idx == 4:
            to_addr = self.email_to.text().strip()
            if not to_addr:
                raise ValueError("Enter an email address.")
            uri = f"mailto:{to_addr}"
            subj = self.email_subj.text().strip()
            if subj:
                uri += f"?subject={subj}"
            return f"Email: {to_addr}", build_uri_record(uri), uri
        elif idx == 5:
            num = self.sms_num.text().strip()
            if not num:
                raise ValueError("Enter a phone number for SMS.")
            uri = f"sms:{num}"
            body = self.sms_body.text().strip()
            if body:
                uri += f"?body={body}"
            return f"SMS: {num}", build_uri_record(uri), uri
        elif idx == 6:
            name = self.vc_name.text().strip()
            phone = self.vc_phone.text().strip()
            email = self.vc_email.text().strip()
            if not (name or phone or email):
                raise ValueError("Enter at least a name, phone, or email for the contact.")
            rec = build_vcard_record(name, phone, email)
            return f"vCard: {name or phone or email}", rec, rec[2].decode("utf-8")
        elif idx == 7:
            pkg = self.aar_pkg.text().strip()
            if not pkg:
                raise ValueError("Enter an Android package name (e.g., com.spotify.music).")
            return f"Android App: {pkg}", build_aar_record(pkg), f"https://play.google.com/store/apps/details?id={pkg}"

    def add_record_to_queue(self):
        try:
            label, rec, qr_text = self.build_single_record_from_form()
        except ValueError as ve:
            QMessageBox.warning(self, "Missing Input", str(ve))
            return
        self.multi_records.append({"label": label, "record": rec, "qr_text": qr_text})
        self._refresh_record_queue_ui()

    def move_record(self, delta):
        row = self.record_list.currentRow()
        if row < 0:
            return
        new_row = row + delta
        if 0 <= new_row < len(self.multi_records):
            self.multi_records[row], self.multi_records[new_row] = self.multi_records[new_row], self.multi_records[row]
            self._refresh_record_queue_ui(select_row=new_row)

    def remove_selected_record(self):
        row = self.record_list.currentRow()
        if 0 <= row < len(self.multi_records):
            self.multi_records.pop(row)
            self._refresh_record_queue_ui(select_row=min(row, len(self.multi_records) - 1))

    def clear_record_queue(self):
        self.multi_records.clear()
        self._refresh_record_queue_ui()

    def _refresh_record_queue_ui(self, select_row=-1):
        self.record_list.clear()
        for idx, item in enumerate(self.multi_records, start=1):
            self.record_list.addItem(f"{idx}. {item['label']}")
        if 0 <= select_row < self.record_list.count():
            self.record_list.setCurrentRow(select_row)
        if self.multi_records:
            self.write_btn.setText(f"Write {len(self.multi_records)} Queued Record(s)")
        else:
            self.write_btn.setText("Write to Card / Sticker")
        self.update_payload_size()

    def build_tlv_from_form(self):
        if self.multi_records:
            return wrap_ndef_records([item["record"] for item in self.multi_records])
        _, rec, _ = self.build_single_record_from_form()
        return wrap_ndef_records([rec])

    # =========================================================================
    # RIGHT TAB 2: QR Studio (No-Clipping Layout, Teardrop, Gradients, Frames)
    # =========================================================================
    def _build_qr_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(6, 8, 6, 8)
        layout.setSpacing(8)

        # Source & Preset row
        top_row = QHBoxLayout()
        btn_from_card = QPushButton("From Card")
        btn_from_card.clicked.connect(self.send_current_to_qr)
        top_row.addWidget(btn_from_card)

        btn_from_form = QPushButton("From Write Form")
        btn_from_form.clicked.connect(self.load_qr_from_write_form)
        top_row.addWidget(btn_from_form)

        top_row.addStretch()
        top_row.addWidget(QLabel("Preset:"))
        self.qr_preset_combo = QComboBox()
        self.qr_preset_combo.addItems(list(QR_PRESETS.keys()))
        self.qr_preset_combo.setCurrentText("Teardrop Ocean")
        self.qr_preset_combo.currentTextChanged.connect(self.apply_qr_preset)
        top_row.addWidget(self.qr_preset_combo)
        layout.addLayout(top_row)

        self.qr_text_input = QPlainTextEdit()
        self.qr_text_input.setMaximumHeight(54)
        self.qr_text_input.setPlaceholderText("Enter URL, Wi-Fi string, vCard, or text...")
        self.qr_text_input.setPlainText("https://github.com/SocialSparky/nfc-studio")
        self.qr_text_input.textChanged.connect(self.update_qr_preview)
        layout.addWidget(self.qr_text_input)

        # Preview + Style Controls (compact so zero horizontal clipping)
        mid_row = QHBoxLayout()
        mid_row.setSpacing(10)

        prev_col = QVBoxLayout()
        prev_col.setSpacing(4)
        self.qr_preview_lbl = QLabel("QR Preview")
        self.qr_preview_lbl.setAlignment(Qt.AlignCenter)
        self.qr_preview_lbl.setFixedSize(224, 248)
        self.qr_preview_lbl.setStyleSheet("border: 1px solid #323846; border-radius: 10px; background: #0f1115;")
        prev_col.addWidget(self.qr_preview_lbl)

        self.qr_scan_lbl = QLabel("Scannability: --")
        self.qr_scan_lbl.setWordWrap(True)
        self.qr_scan_lbl.setFixedWidth(224)
        self.qr_scan_lbl.setAlignment(Qt.AlignCenter)
        self.qr_scan_lbl.setStyleSheet("font-size: 9pt; font-weight: 600;")
        prev_col.addWidget(self.qr_scan_lbl)
        prev_col.addStretch()
        mid_row.addLayout(prev_col)

        style_form = QFormLayout()
        style_form.setSpacing(6)
        style_form.setContentsMargins(0, 0, 0, 0)

        self.qr_module_combo = QComboBox()
        self.qr_module_combo.addItems([
            "Teardrop", "Leaf", "Liquid (Connected)", "Rounded", "Square",
            "Circles / Dots", "Horizontal Bars", "Vertical Bars", "Diamonds", "Stars"
        ])
        self.qr_module_combo.currentIndexChanged.connect(self._on_manual_qr_change)
        style_form.addRow("Dots:", self.qr_module_combo)

        self.qr_eye_combo = QComboBox()
        self.qr_eye_combo.addItems([
            "Teardrop", "Leaf", "Rounded", "Square", "Circle", "Dot in Rounded", "Dot in Square"
        ])
        self.qr_eye_combo.currentIndexChanged.connect(self._on_manual_qr_change)
        style_form.addRow("Eyes:", self.qr_eye_combo)

        self.qr_grad_combo = QComboBox()
        self.qr_grad_combo.addItems(["Diagonal", "Vertical", "Radial", "None"])
        self.qr_grad_combo.currentIndexChanged.connect(self._on_manual_qr_change)
        style_form.addRow("Gradient:", self.qr_grad_combo)

        self.qr_ec_combo = QComboBox()
        self.qr_ec_combo.addItems(["H (30% - Logo)", "Q (25%)", "M (15%)", "L (7%)"])
        self.qr_ec_combo.currentIndexChanged.connect(self.update_qr_preview)
        style_form.addRow("EC Level:", self.qr_ec_combo)

        b_row = QHBoxLayout()
        self.qr_margin_spin = QSpinBox()
        self.qr_margin_spin.setRange(1, 8)
        self.qr_margin_spin.setValue(3)
        self.qr_margin_spin.valueChanged.connect(self.update_qr_preview)
        b_row.addWidget(self.qr_margin_spin)
        b_row.addWidget(QLabel("Size:"))
        self.qr_size_combo = QComboBox()
        self.qr_size_combo.addItems(["512", "1024", "2048", "4096"])
        self.qr_size_combo.setCurrentText("1024")
        b_row.addWidget(self.qr_size_combo)
        style_form.addRow("Border:", b_row)

        color_row = QHBoxLayout()
        color_row.setSpacing(4)
        self.btn_qr_fg = QPushButton("Dot 1")
        self.btn_qr_fg.clicked.connect(lambda: self.pick_qr_color("fg"))
        color_row.addWidget(self.btn_qr_fg)

        self.btn_qr_fg2 = QPushButton("Dot 2")
        self.btn_qr_fg2.clicked.connect(lambda: self.pick_qr_color("fg2"))
        color_row.addWidget(self.btn_qr_fg2)

        self.btn_qr_eye = QPushButton("Eyes")
        self.btn_qr_eye.clicked.connect(lambda: self.pick_qr_color("eye"))
        color_row.addWidget(self.btn_qr_eye)

        self.btn_qr_bg = QPushButton("Bg")
        self.btn_qr_bg.clicked.connect(lambda: self.pick_qr_color("bg"))
        color_row.addWidget(self.btn_qr_bg)
        style_form.addRow("Colors:", color_row)

        chk_row = QHBoxLayout()
        self.qr_custom_eye_chk = QCheckBox("Accent eyes")
        self.qr_custom_eye_chk.setChecked(True)
        self.qr_custom_eye_chk.toggled.connect(self._on_manual_qr_change)
        chk_row.addWidget(self.qr_custom_eye_chk)

        self.qr_trans_bg_chk = QCheckBox("Transparent bg")
        self.qr_trans_bg_chk.toggled.connect(self.update_qr_preview)
        chk_row.addWidget(self.qr_trans_bg_chk)
        style_form.addRow("", chk_row)

        mid_row.addLayout(style_form, stretch=1)
        layout.addLayout(mid_row)

        # Frame & Caption Bar
        frame_box = QGroupBox("Scan Frame & Caption (Optional)")
        f_row = QHBoxLayout(frame_box)
        f_row.setSpacing(8)
        f_row.addWidget(QLabel("Frame:"))
        self.qr_frame_combo = QComboBox()
        self.qr_frame_combo.addItems(["None", "Bottom Label", "Top Label", "Full Card (Bottom)", "Full Card (Top)"])
        self.qr_frame_combo.setCurrentText("Bottom Label")
        self.qr_frame_combo.currentIndexChanged.connect(self._on_manual_qr_change)
        f_row.addWidget(self.qr_frame_combo)

        self.qr_caption_input = QLineEdit("SCAN ME")
        self.qr_caption_input.setPlaceholderText("e.g. SCAN ME, JOIN WI-FI...")
        self.qr_caption_input.textChanged.connect(self.update_qr_preview)
        f_row.addWidget(self.qr_caption_input, stretch=1)
        layout.addWidget(frame_box)

        # Center Logo Box
        logo_box = QGroupBox("Center Logo (Optional)")
        logo_layout = QVBoxLayout(logo_box)
        logo_layout.setSpacing(6)

        l_row1 = QHBoxLayout()
        self.btn_pick_logo = QPushButton("Choose Logo...")
        self.btn_pick_logo.clicked.connect(self.pick_qr_logo)
        l_row1.addWidget(self.btn_pick_logo)

        self.btn_clear_logo = QPushButton("Clear")
        self.btn_clear_logo.setEnabled(False)
        self.btn_clear_logo.clicked.connect(self.clear_qr_logo)
        l_row1.addWidget(self.btn_clear_logo)

        self.qr_logo_lbl = QLabel("No logo selected")
        self.qr_logo_lbl.setStyleSheet("color: #94a3b8;")
        l_row1.addWidget(self.qr_logo_lbl, stretch=1)
        logo_layout.addLayout(l_row1)

        l_row2 = QHBoxLayout()
        l_row2.addWidget(QLabel("Size:"))
        self.qr_logo_slider = QSlider(Qt.Horizontal)
        self.qr_logo_slider.setRange(12, 28)
        self.qr_logo_slider.setValue(22)
        self.qr_logo_slider.valueChanged.connect(self.update_qr_preview)
        l_row2.addWidget(self.qr_logo_slider, stretch=1)
        self.qr_logo_pct_lbl = QLabel("22%")
        l_row2.addWidget(self.qr_logo_pct_lbl)

        l_row2.addSpacing(6)
        l_row2.addWidget(QLabel("Cutout:"))
        self.qr_logo_backdrop = QComboBox()
        self.qr_logo_backdrop.addItems(["Rounded Box", "Circle", "Square", "None"])
        self.qr_logo_backdrop.currentIndexChanged.connect(self.update_qr_preview)
        l_row2.addWidget(self.qr_logo_backdrop)
        logo_layout.addLayout(l_row2)
        layout.addWidget(logo_box)

        # Export Bar
        exp_row = QHBoxLayout()
        self.btn_qr_copy = QPushButton("Copy Image")
        self.btn_qr_copy.clicked.connect(self.copy_qr_image)
        exp_row.addWidget(self.btn_qr_copy)

        self.btn_qr_png = QPushButton("Save PNG...")
        set_btn_variant(self.btn_qr_png, "primary")
        self.btn_qr_png.clicked.connect(self.save_qr_png)
        exp_row.addWidget(self.btn_qr_png, stretch=1)

        self.btn_qr_svg = QPushButton("Save SVG...")
        self.btn_qr_svg.clicked.connect(self.save_qr_svg)
        exp_row.addWidget(self.btn_qr_svg)
        layout.addLayout(exp_row)

        self._refresh_qr_color_buttons()
        layout.addStretch()

        scroll.setWidget(tab)
        self.tabs.addTab(scroll, "QR Studio")

    def _on_manual_qr_change(self):
        if self.qr_preset_combo.currentText() != "Custom":
            self.qr_preset_combo.blockSignals(True)
            self.qr_preset_combo.setCurrentText("Custom")
            self.qr_preset_combo.blockSignals(False)
        self.update_qr_preview()

    def apply_qr_preset(self, preset_name):
        cfg = QR_PRESETS.get(preset_name)
        if not cfg:
            return
        widgets = (
            self.qr_module_combo, self.qr_eye_combo, self.qr_grad_combo,
            self.qr_custom_eye_chk, self.qr_frame_combo, self.qr_caption_input
        )
        for w in widgets:
            w.blockSignals(True)
        self.qr_module_combo.setCurrentText(cfg["module"])
        self.qr_eye_combo.setCurrentText(cfg["eye"])
        self.qr_grad_combo.setCurrentText(cfg["grad"])
        self.qr_fg_color = QColor(cfg["fg"])
        self.qr_fg2_color = QColor(cfg["fg2"])
        self.qr_eye_color = QColor(cfg["eye_col"])
        self.qr_bg_color = QColor(cfg["bg"])
        self.qr_custom_eye_chk.setChecked(cfg["accent_eye"])
        self.qr_frame_combo.setCurrentText(cfg["frame"])
        self.qr_caption_input.setText(cfg["caption"])
        for w in widgets:
            w.blockSignals(False)
        self._refresh_qr_color_buttons()
        self.update_qr_preview()

    def _refresh_qr_color_buttons(self):
        for btn, col in (
            (self.btn_qr_fg, self.qr_fg_color),
            (self.btn_qr_fg2, self.qr_fg2_color),
            (self.btn_qr_eye, self.qr_eye_color),
            (self.btn_qr_bg, self.qr_bg_color),
        ):
            text_col = "#ffffff" if col.lightness() < 128 else "#111827"
            btn.setStyleSheet(
                f"background-color: {col.name()}; color: {text_col}; "
                f"border: 1px solid #64748b; border-radius: 5px; padding: 4px 6px; font-size: 9pt;"
            )

    def pick_qr_color(self, target):
        cmap = {
            "fg": self.qr_fg_color, "fg2": self.qr_fg2_color,
            "eye": self.qr_eye_color, "bg": self.qr_bg_color
        }
        chosen = QColorDialog.getColor(cmap[target], self, "Choose QR Color")
        if chosen.isValid():
            if target == "fg":
                self.qr_fg_color = chosen
            elif target == "fg2":
                self.qr_fg2_color = chosen
                if self.qr_grad_combo.currentText() == "None":
                    self.qr_grad_combo.setCurrentText("Diagonal")
            elif target == "eye":
                self.qr_eye_color = chosen
                self.qr_custom_eye_chk.setChecked(True)
            else:
                self.qr_bg_color = chosen
            self._refresh_qr_color_buttons()
            self._on_manual_qr_change()

    def pick_qr_logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Center Logo", "", "Images (*.png *.jpg *.jpeg *.svg *.webp);;All Files (*)"
        )
        if path:
            self.qr_logo_path = path
            self.qr_logo_lbl.setText(os.path.basename(path))
            self.btn_clear_logo.setEnabled(True)
            self.qr_ec_combo.setCurrentIndex(0)
            self.update_qr_preview()

    def clear_qr_logo(self):
        self.qr_logo_path = ""
        self.qr_logo_lbl.setText("No logo selected")
        self.btn_clear_logo.setEnabled(False)
        self.update_qr_preview()

    def send_current_to_qr(self):
        if not self.last_qr_text:
            QMessageBox.information(self, "No Card Data", "Tap a card with a URL, Wi-Fi, vCard, or readable text first.")
            return
        self.qr_text_input.setPlainText(self.last_qr_text)
        self.tabs.setCurrentIndex(1)

    def load_qr_from_write_form(self):
        try:
            if self.multi_records:
                qr_text = self.multi_records[0]["qr_text"]
            else:
                _, _, qr_text = self.build_single_record_from_form()
            self.qr_text_input.setPlainText(qr_text)
            self.tabs.setCurrentIndex(1)
        except ValueError as ve:
            QMessageBox.warning(self, "Write Form Empty", str(ve))

    def _current_qr_render_args(self, size_px):
        eye_col = self.qr_eye_color if self.qr_custom_eye_chk.isChecked() else self.qr_fg_color
        return dict(
            size_px=size_px,
            module_style=self.qr_module_combo.currentText(),
            eye_style=self.qr_eye_combo.currentText(),
            fg_color=self.qr_fg_color,
            fg_color2=self.qr_fg2_color,
            gradient_mode=self.qr_grad_combo.currentText(),
            bg_color=self.qr_bg_color,
            eye_color=eye_col,
            transparent_bg=self.qr_trans_bg_chk.isChecked(),
            quiet_zone=self.qr_margin_spin.value(),
            logo_path=self.qr_logo_path,
            logo_scale_pct=self.qr_logo_slider.value(),
            logo_backdrop=self.qr_logo_backdrop.currentText(),
            frame_style=self.qr_frame_combo.currentText(),
            caption_text=self.qr_caption_input.text(),
        )

    def _update_qr_scannability_label(self):
        has_logo = bool(self.qr_logo_path and os.path.isfile(self.qr_logo_path))
        ec = self.qr_ec_combo.currentText()
        if self.qr_trans_bg_chk.isChecked():
            self.qr_scan_lbl.setText("Transparent bg — ensure light print surface")
            self.qr_scan_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 600; color: {self.c_warn};")
            return

        r1 = contrast_ratio(self.qr_fg_color, self.qr_bg_color)
        r2 = contrast_ratio(self.qr_fg2_color, self.qr_bg_color) if self.qr_grad_combo.currentText() != "None" else r1
        min_ratio = min(r1, r2)

        if rel_luminance(self.qr_fg_color) > rel_luminance(self.qr_bg_color):
            self.qr_scan_lbl.setText(f"Inverted colors ({min_ratio:.1f}:1) — may fail on older phones")
            self.qr_scan_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 600; color: {self.c_warn};")
        elif min_ratio < 3.5:
            self.qr_scan_lbl.setText(f"Low contrast ({min_ratio:.1f}:1) — darken dots or lighten bg")
            self.qr_scan_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 600; color: {self.c_err};")
        elif has_logo and not ec.startswith(("H", "Q")):
            self.qr_scan_lbl.setText("Logo active — raise EC Level to H (30%)")
            self.qr_scan_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 600; color: {self.c_warn};")
        else:
            self.qr_scan_lbl.setText(f"Scannability: Great ({min_ratio:.1f}:1 contrast)")
            self.qr_scan_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 600; color: {self.c_ok};")

    def update_qr_preview(self):
        self.qr_logo_pct_lbl.setText(f"{self.qr_logo_slider.value()}%")
        if qrcode is None:
            self.qr_preview_lbl.setPixmap(QPixmap())
            self.qr_preview_lbl.setText("Install python3-qrcode:\nsudo apt install python3-qrcode")
            self.btn_qr_copy.setEnabled(False)
            self.btn_qr_png.setEnabled(False)
            self.btn_qr_svg.setEnabled(False)
            return

        text = self.qr_text_input.toPlainText().strip()
        if not text:
            self.last_qr_matrix = None
            self.qr_preview_lbl.setPixmap(QPixmap())
            self.qr_preview_lbl.setText("Enter content above\nto generate QR code")
            self.qr_scan_lbl.setText("Scannability: --")
            self.btn_qr_copy.setEnabled(False)
            self.btn_qr_png.setEnabled(False)
            self.btn_qr_svg.setEnabled(False)
            return

        try:
            matrix = build_qr_matrix(text, self.qr_ec_combo.currentText())
            self.last_qr_matrix = matrix
            img = render_styled_qr_image(matrix, **self._current_qr_render_args(520))
            pix = QPixmap.fromImage(img).scaled(214, 238, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.qr_preview_lbl.setPixmap(pix)
            self._update_qr_scannability_label()
            self.btn_qr_copy.setEnabled(True)
            self.btn_qr_png.setEnabled(True)
            self.btn_qr_svg.setEnabled(True)
        except Exception as e:
            self.last_qr_matrix = None
            self.qr_preview_lbl.setPixmap(QPixmap())
            self.qr_preview_lbl.setText(f"QR Error:\n{e}")

    def copy_qr_image(self):
        if not self.last_qr_matrix:
            return
        sz = int(self.qr_size_combo.currentText())
        img = render_styled_qr_image(self.last_qr_matrix, **self._current_qr_render_args(sz))
        QApplication.clipboard().setImage(img)
        self.status_label.setText(f"Copied {sz}px QR code image to clipboard.")
        self.play_sound("action_ok")

    def save_qr_png(self):
        if not self.last_qr_matrix:
            return
        sz = int(self.qr_size_combo.currentText())
        path, _ = QFileDialog.getSaveFileName(self, "Save QR Code PNG", "nfc_qr_code.png", "PNG Image (*.png)")
        if path:
            img = render_styled_qr_image(self.last_qr_matrix, **self._current_qr_render_args(sz))
            img.save(path, "PNG")
            self.play_sound("action_ok")
            self.status_label.setText(f"Saved {sz}px QR PNG: {os.path.basename(path)}")

    def save_qr_svg(self):
        if not self.last_qr_matrix:
            return
        sz = int(self.qr_size_combo.currentText())
        path, _ = QFileDialog.getSaveFileName(self, "Save QR Code SVG", "nfc_qr_code.svg", "SVG Vector (*.svg)")
        if path:
            eye_col = self.qr_eye_color if self.qr_custom_eye_chk.isChecked() else self.qr_fg_color
            svg_text = render_styled_qr_svg(
                self.last_qr_matrix,
                size_px=sz,
                module_style=self.qr_module_combo.currentText(),
                eye_style=self.qr_eye_combo.currentText(),
                fg_hex=self.qr_fg_color.name(),
                fg2_hex=self.qr_fg2_color.name(),
                gradient_mode=self.qr_grad_combo.currentText(),
                bg_hex=self.qr_bg_color.name(),
                eye_hex=eye_col.name(),
                transparent_bg=self.qr_trans_bg_chk.isChecked(),
                quiet_zone=self.qr_margin_spin.value(),
                logo_path=self.qr_logo_path,
                logo_scale_pct=self.qr_logo_slider.value(),
                logo_backdrop=self.qr_logo_backdrop.currentText(),
                frame_style=self.qr_frame_combo.currentText(),
                caption_text=self.qr_caption_input.text(),
            )
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg_text)
            self.play_sound("action_ok")
            self.status_label.setText(f"Saved QR SVG: {os.path.basename(path)}")

    # =========================================================================
    # RIGHT TABS 3 & 4: Bulk Backup & Bulk Restore
    # =========================================================================
    def _build_bulk_backup_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(12)

        desc = QLabel(
            "Tap cards one by one to archive raw .bin dumps and append each card to a master collection.csv catalog. "
            "Incomplete reads are automatically rejected."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #94a3b8;")
        layout.addWidget(desc)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Save Folder:"))
        self.bulk_folder_input = QLineEdit(self.bulk_folder)
        self.bulk_folder_input.setReadOnly(True)
        folder_row.addWidget(self.bulk_folder_input, stretch=1)
        self.browse_btn = QPushButton("Choose...")
        self.browse_btn.clicked.connect(self.choose_bulk_folder)
        folder_row.addWidget(self.browse_btn)
        layout.addLayout(folder_row)

        self.bulk_prompt_chk = QCheckBox("Prompt for Card Name on each tap")
        self.bulk_prompt_chk.setChecked(True)
        layout.addWidget(self.bulk_prompt_chk)

        self.bulk_skip_csv_chk = QCheckBox("Skip UIDs already saved in collection.csv")
        self.bulk_skip_csv_chk.setChecked(True)
        layout.addWidget(self.bulk_skip_csv_chk)

        ctrl_row = QHBoxLayout()
        self.bulk_toggle_btn = QPushButton("Start Bulk Backup")
        self.bulk_toggle_btn.setCheckable(True)
        set_btn_variant(self.bulk_toggle_btn, "primary")
        self.bulk_toggle_btn.toggled.connect(self.toggle_bulk_mode)
        ctrl_row.addWidget(self.bulk_toggle_btn)
        layout.addLayout(ctrl_row)

        banner = QFrame()
        banner.setObjectName("BannerBox")
        b_layout = QVBoxLayout(banner)
        self.bulk_status_lbl = QLabel("Bulk Backup: Idle")
        self.bulk_status_lbl.setWordWrap(True)
        self.bulk_status_lbl.setStyleSheet("font-weight: bold;")
        b_layout.addWidget(self.bulk_status_lbl)
        layout.addWidget(banner)

        layout.addStretch()
        self.tabs.addTab(tab, "Backup")

    def _build_bulk_restore_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(10)

        load_row = QHBoxLayout()
        self.btn_load_csv = QPushButton("Load collection.csv...")
        self.btn_load_csv.clicked.connect(self.load_restore_csv)
        load_row.addWidget(self.btn_load_csv)

        self.btn_load_bins = QPushButton("Load .bin Folder...")
        self.btn_load_bins.clicked.connect(self.load_restore_bin_folder)
        load_row.addWidget(self.btn_load_bins)

        self.btn_restore_reset = QPushButton("Reset")
        self.btn_restore_reset.setEnabled(False)
        self.btn_restore_reset.clicked.connect(self.reset_restore_queue)
        load_row.addWidget(self.btn_restore_reset)
        layout.addLayout(load_row)

        banner = QFrame()
        banner.setObjectName("BannerBox")
        b_layout = QVBoxLayout(banner)
        b_layout.setContentsMargins(12, 10, 12, 10)
        self.restore_banner_lbl = QLabel("Load a collection.csv or folder of .bin dumps to restore onto blank tags.")
        self.restore_banner_lbl.setWordWrap(True)
        self.restore_banner_lbl.setStyleSheet("font-weight: bold;")
        b_layout.addWidget(self.restore_banner_lbl)
        layout.addWidget(banner)

        self.restore_table = QTableWidget(0, 4)
        self.restore_table.setHorizontalHeaderLabels(["#", "Card Name", "Source", "Status"])
        self.restore_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.restore_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.restore_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.restore_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.restore_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.restore_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.restore_table.setAlternatingRowColors(True)
        layout.addWidget(self.restore_table, stretch=1)

        ctrl_row = QHBoxLayout()
        self.btn_restore_toggle = QPushButton("Start Bulk Restore")
        self.btn_restore_toggle.setCheckable(True)
        self.btn_restore_toggle.setEnabled(False)
        set_btn_variant(self.btn_restore_toggle, "primary")
        self.btn_restore_toggle.toggled.connect(self.toggle_bulk_restore)
        ctrl_row.addWidget(self.btn_restore_toggle, stretch=1)

        self.btn_restore_skip = QPushButton("Skip")
        self.btn_restore_skip.setEnabled(False)
        self.btn_restore_skip.clicked.connect(self.skip_restore_current)
        ctrl_row.addWidget(self.btn_restore_skip)

        self.btn_restore_jump = QPushButton("Write Selected Next")
        self.btn_restore_jump.setEnabled(False)
        self.btn_restore_jump.clicked.connect(self.jump_restore_selected)
        ctrl_row.addWidget(self.btn_restore_jump)
        layout.addLayout(ctrl_row)

        self.tabs.addTab(tab, "Restore")

    # =========================================================================
    # CORE READER, WRITE, LOCK & BACKUP LOGIC
    # =========================================================================
    def closeEvent(self, event):
        self.settings.setValue("geometry_v15", self.saveGeometry())
        self.settings.setValue("bulk_folder", self.bulk_folder)
        self.settings.setValue("selected_reader", self.reader_combo.currentText())
        self.settings.setValue("mute_buzzer", self.mute_buzzer_chk.isChecked())
        self.settings.setValue("audio_feedback", self.audio_feedback_chk.isChecked())
        self.settings.setValue("theme", self.theme_combo.currentText())
        super().closeEvent(event)

    def play_sound(self, kind):
        self.audio.play(kind, enabled=self.audio_feedback_chk.isChecked())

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
            pass

    def copy_uid(self):
        if self.last_uid:
            QApplication.clipboard().setText(self.last_uid)
            self.status_label.setText(f"Copied UID to clipboard: {self.last_uid}")

    def copy_content(self):
        if self.last_decoded_summary:
            QApplication.clipboard().setText(self.last_decoded_summary)
            self.status_label.setText("Copied decoded content to clipboard.")

    def copy_hex(self):
        hex_text = self.hex_box.toPlainText()
        if hex_text:
            QApplication.clipboard().setText(hex_text)
            self.status_label.setText("Copied Hex Inspector table to clipboard.")

    def update_payload_size(self):
        try:
            tlv = self.build_tlv_from_form()
            nbytes = len(tlv)
        except ValueError:
            nbytes = 0

        if self.last_tag_capacity > 0:
            label = f"Payload: {nbytes} / {self.last_tag_capacity} B ({self.last_card_label})"
            color = self.c_err if nbytes > self.last_tag_capacity else self.c_ok
        else:
            label = f"Payload: {nbytes} B"
            color = self.c_muted

        self.size_label.setText(label)
        self.size_label.setStyleSheet(f"font-weight: bold; color: {color};")

    def stop_other_auto_modes(self, keep=""):
        if keep != "bulk_backup" and self.bulk_active:
            self.bulk_toggle_btn.setChecked(False)
        if keep != "batch_write" and self.batch_write_active:
            self.batch_write_btn.setChecked(False)
        if keep != "bulk_restore" and self.bulk_restore_active:
            self.btn_restore_toggle.setChecked(False)
        if keep != "mass_lock" and self.mass_lock_active:
            self.mass_lock_btn.setChecked(False)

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
        if checked:
            self.stop_other_auto_modes(keep="bulk_backup")
            os.makedirs(self.bulk_folder, exist_ok=True)
            self.bulk_seen_uids = self._load_existing_csv_uids() if self.bulk_skip_csv_chk.isChecked() else set()
            existing_n = len(self.bulk_seen_uids)
            self.bulk_count = 0
            self.bulk_active = True
            self.bulk_toggle_btn.setText("Stop Bulk Backup")
            set_btn_variant(self.bulk_toggle_btn, "success")
            extra = f" ({existing_n} already in CSV)" if existing_n else ""
            self.bulk_status_lbl.setText(f"Active — 0 new saved{extra}. Tap a card to archive.")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        else:
            self.bulk_active = False
            self.bulk_toggle_btn.setText("Start Bulk Backup")
            set_btn_variant(self.bulk_toggle_btn, "primary")
            self.bulk_status_lbl.setText(f"Stopped ({self.bulk_count} saved this session)")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")

    def toggle_batch_write(self, checked):
        if checked:
            self.stop_other_auto_modes(keep="batch_write")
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
            set_btn_variant(self.batch_write_btn, "success")
            self.batch_status_lbl.setText(f"Batch Write ACTIVE ({len(self.batch_payload)} B) — tap blank tags to stamp...")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        else:
            self.batch_write_active = False
            self.batch_write_btn.setText("Start Batch Write")
            set_btn_variant(self.batch_write_btn, "")
            self.batch_status_lbl.setText(f"Batch Write stopped ({self.batch_count} written)")
            self.batch_status_lbl.setStyleSheet(f"color: {self.c_muted};")

    def _populate_restore_table(self):
        self.restore_table.setRowCount(0)
        for idx, item in enumerate(self.restore_items):
            r = self.restore_table.rowCount()
            self.restore_table.insertRow(r)
            self.restore_table.setItem(r, 0, QTableWidgetItem(str(idx + 1)))
            self.restore_table.setItem(r, 1, QTableWidgetItem(item["name"]))
            self.restore_table.setItem(r, 2, QTableWidgetItem(item["source_label"]))
            self.restore_table.setItem(r, 3, QTableWidgetItem(item["status"]))

        has_items = len(self.restore_items) > 0
        self.btn_restore_toggle.setEnabled(has_items)
        self.btn_restore_skip.setEnabled(has_items)
        self.btn_restore_jump.setEnabled(has_items)
        self.btn_restore_reset.setEnabled(has_items)
        self.restore_index = 0
        self.restore_done_count = 0
        self._update_restore_banner()

    def load_restore_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Backup collection.csv", self.bulk_folder, "CSV Files (*.csv)"
        )
        if not path:
            return
        if self.bulk_restore_active:
            self.btn_restore_toggle.setChecked(False)

        csv_dir = os.path.dirname(path)
        loaded = []
        try:
            with open(path, "r", encoding="utf-8", newline="") as cf:
                for row in csv.DictReader(cf):
                    name = (row.get("Card Name") or row.get("UID") or "Unnamed").strip()
                    dump_file = (row.get("Dump File") or "").strip()
                    content = (row.get("Content / URL") or "").strip()

                    payload = b""
                    source_label = ""
                    bin_path = os.path.join(csv_dir, dump_file) if dump_file else ""
                    if bin_path and os.path.isfile(bin_path):
                        with open(bin_path, "rb") as bf:
                            payload = bf.read()
                        source_label = f".bin ({len(payload)} B)"
                    elif content:
                        first_val = content.split(" | ")[0].strip()
                        if first_val.startswith(("http://", "https://", "tel:", "mailto:", "sms:")):
                            payload = encode_uri_tlv(first_val)
                            source_label = f"URL ({len(payload)} B)"
                        else:
                            payload = encode_text_tlv(first_val)
                            source_label = f"Text ({len(payload)} B)"

                    if payload:
                        loaded.append({
                            "name": name,
                            "payload": payload,
                            "source_label": source_label,
                            "status": "Pending",
                        })
        except Exception as e:
            QMessageBox.critical(self, "CSV Load Error", str(e))
            return

        if not loaded:
            QMessageBox.warning(self, "No Writable Cards", "No valid .bin files or NDEF content found in that CSV.")
            return

        self.restore_items = loaded
        self.restore_written_uids.clear()
        self._populate_restore_table()

    def load_restore_bin_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder with .bin Dumps", self.bulk_folder)
        if not folder:
            return
        if self.bulk_restore_active:
            self.btn_restore_toggle.setChecked(False)

        loaded = []
        for fname in sorted(os.listdir(folder)):
            if fname.lower().endswith((".bin", ".mfd")):
                fpath = os.path.join(folder, fname)
                if os.path.isfile(fpath):
                    with open(fpath, "rb") as bf:
                        payload = bf.read()
                    if payload:
                        loaded.append({
                            "name": os.path.splitext(fname)[0],
                            "payload": payload,
                            "source_label": f".bin ({len(payload)} B)",
                            "status": "Pending",
                        })

        if not loaded:
            QMessageBox.warning(self, "Empty Folder", "No .bin or .mfd dump files found in that folder.")
            return

        self.restore_items = loaded
        self.restore_written_uids.clear()
        self._populate_restore_table()

    def _find_next_pending_restore(self, start_idx=0):
        for i in range(start_idx, len(self.restore_items)):
            if self.restore_items[i]["status"] == "Pending":
                return i
        return -1

    def _update_restore_banner(self):
        if not self.restore_items:
            self.restore_banner_lbl.setText("Load a collection.csv or folder of .bin dumps to restore onto blank tags.")
            self.restore_banner_lbl.setStyleSheet("font-weight: bold;")
            return

        nxt = self._find_next_pending_restore(self.restore_index)
        if nxt == -1:
            nxt = self._find_next_pending_restore(0)

        if nxt == -1:
            self.restore_banner_lbl.setText(f"Queue complete! {self.restore_done_count} of {len(self.restore_items)} cards written.")
            self.restore_banner_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
            if self.bulk_restore_active:
                self.btn_restore_toggle.setChecked(False)
            return

        self.restore_index = nxt
        self.restore_table.selectRow(nxt)
        self.restore_table.scrollToItem(self.restore_table.item(nxt, 0))
        item = self.restore_items[nxt]

        if self.bulk_restore_active:
            self.restore_banner_lbl.setText(f"TAP BLANK TAG ({nxt + 1}/{len(self.restore_items)}):  {item['name']}  [{item['source_label']}]")
            self.restore_banner_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
        else:
            self.restore_banner_lbl.setText(f"Ready ({len(self.restore_items)} loaded). Next: #{nxt + 1} {item['name']}.")
            self.restore_banner_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_link};")

    def toggle_bulk_restore(self, checked):
        if checked:
            if not self.restore_items:
                self.btn_restore_toggle.setChecked(False)
                return
            self.stop_other_auto_modes(keep="bulk_restore")
            self.bulk_restore_active = True
            self.btn_restore_toggle.setText("Stop Bulk Restore")
            set_btn_variant(self.btn_restore_toggle, "success")
            self._update_restore_banner()
        else:
            self.bulk_restore_active = False
            self.btn_restore_toggle.setText("Start Bulk Restore")
            set_btn_variant(self.btn_restore_toggle, "primary")
            self._update_restore_banner()

    def skip_restore_current(self):
        if not self.restore_items or self.restore_index >= len(self.restore_items):
            return
        self.restore_items[self.restore_index]["status"] = "Skipped"
        st_item = self.restore_table.item(self.restore_index, 3)
        st_item.setText("Skipped")
        st_item.setForeground(QColor(self.c_muted))
        self.restore_index += 1
        self._update_restore_banner()

    def jump_restore_selected(self):
        sel = self.restore_table.selectedItems()
        if not sel:
            return
        row = sel[0].row()
        self.restore_items[row]["status"] = "Pending"
        st_item = self.restore_table.item(row, 3)
        st_item.setText("Pending")
        st_item.setForeground(QColor(self.c_link))
        self.restore_index = row
        self._update_restore_banner()

    def reset_restore_queue(self):
        if self.bulk_restore_active:
            self.btn_restore_toggle.setChecked(False)
        self.restore_written_uids.clear()
        self.restore_done_count = 0
        self.restore_index = 0
        for i, item in enumerate(self.restore_items):
            item["status"] = "Pending"
            st_item = self.restore_table.item(i, 3)
            st_item.setText("Pending")
            st_item.setForeground(QColor(self.c_muted))
        self._update_restore_banner()

    def _handle_bulk_restore_tap(self, reader, conn):
        self.is_busy = True
        try:
            nxt = self._find_next_pending_restore(self.restore_index)
            if nxt == -1:
                conn.disconnect()
                self._update_restore_banner()
                return

            card_type, uid, _ = self.detect_card(conn)
            uid_clean = uid.replace(" ", "")
            if uid_clean in self.restore_written_uids:
                self.restore_banner_lbl.setText(f"Tag {uid_clean} already written this session — tap a fresh blank tag!")
                self.restore_banner_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
                conn.disconnect()
                self.play_sound("read_ok")
                return

            item = self.restore_items[nxt]
            self.write_raw_payload(conn, card_type, item["payload"])
            conn.disconnect()

            self.restore_written_uids.add(uid_clean)
            self.restore_done_count += 1
            item["status"] = f"Written ({uid_clean[-6:]})"
            st_item = self.restore_table.item(nxt, 3)
            st_item.setText(item["status"])
            st_item.setForeground(QColor(self.c_ok))

            self.restore_index = nxt + 1
            self.play_sound("action_ok")
            self._update_restore_banner()
        except Exception as e:
            try:
                conn.disconnect()
            except Exception:
                pass
            if self.restore_index < len(self.restore_items):
                st_item = self.restore_table.item(self.restore_index, 3)
                st_item.setText("Error (Retry)")
                st_item.setForeground(QColor(self.c_err))
            self.restore_banner_lbl.setText(f"Write error: {e} — tap tag again to retry.")
            self.restore_banner_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_err};")
            self.play_sound("error")
        finally:
            self.is_busy = False
            self.read_card(silent=True)

    def _handle_bulk_save(self, uid_clean, card_type, raw_bytes, decoded_summary):
        if uid_clean in self.bulk_seen_uids:
            self.bulk_status_lbl.setText(f"Skipped existing ({uid_clean}) | {self.bulk_count} new saved")
            self.bulk_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
            self.play_sound("read_ok")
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
        self.play_sound("action_ok")

    def _execute_ntag_lock(self, conn, card_type, uid):
        if "MIFARE Classic" in card_type:
            raise RuntimeError("Permanent Lock only supports NTAG213, NTAG215, and NTAG216 tags.")

        cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
        if (sw1, sw2) != (0x90, 0x00) or len(cc_data) != 4 or cc_data[0] != 0xE1:
            raise RuntimeError("Unrecognized or uninitialized Capability Container (Page 3). Refusing to lock.")

        if (cc_data[3] & 0x0F) == 0x0F:
            return f"Already locked read-only ({uid})."

        size_byte = cc_data[2]
        if size_byte == 0x12:
            dyn_page, dyn_bytes, label = 40, [0xFF, 0x0F, 0x00, 0x00], "NTAG213"
        elif size_byte in (0x3E, 0x3F):
            dyn_page, dyn_bytes, label = 130, [0xFF, 0x0F, 0x00, 0x00], "NTAG215"
        elif size_byte in (0x6D, 0x6E, 0x6F):
            dyn_page, dyn_bytes, label = 226, [0xFF, 0x3F, 0x7F, 0x00], "NTAG216"
        else:
            raise RuntimeError(f"Unsupported NTAG size byte (0x{size_byte:02X}). Only NTAG213/215/216 are supported.")

        new_cc = [cc_data[0], cc_data[1], cc_data[2], (cc_data[3] & 0xF0) | 0x0F]
        _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, 0x03, 0x04] + new_cc)
        if (sw1, sw2) != (0x90, 0x00):
            raise RuntimeError(f"Failed to set CC read-only byte (SW={sw1:02X}{sw2:02X}).")

        _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, dyn_page, 0x04] + dyn_bytes)
        if (sw1, sw2) != (0x90, 0x00):
            raise RuntimeError(f"Failed to write Dynamic Lock Bytes at page {dyn_page} (SW={sw1:02X}{sw2:02X}).")

        _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, 0x02, 0x04, 0x00, 0x00, 0xFF, 0xFF])
        if (sw1, sw2) != (0x90, 0x00):
            raise RuntimeError(f"Failed to write Static Lock Bytes at page 2 (SW={sw1:02X}{sw2:02X}).")

        return f"{label} ({uid}) is now permanently locked Read-Only."

    def _handle_mass_lock_tap(self, reader, conn):
        self.is_busy = True
        try:
            card_type, uid, _ = self.detect_card(conn)
            uid_clean = uid.replace(" ", "")
            if uid_clean in self.mass_lock_seen_uids:
                conn.disconnect()
                self.status_label.setText(f"Mass Lock: Skipped already locked tag ({uid_clean}).")
                self.play_sound("read_ok")
                return

            msg = self._execute_ntag_lock(conn, card_type, uid)
            conn.disconnect()
            self.mass_lock_seen_uids.add(uid_clean)
            if "Already locked" not in msg:
                self.mass_lock_count += 1
            self.status_label.setText(f"Mass Lock: {msg}")
            self._refresh_danger_zone_ui()
            self.play_sound("action_ok")
        except Exception as e:
            try:
                conn.disconnect()
            except Exception:
                pass
            self.status_label.setText(f"Mass Lock error: {e}")
            self.play_sound("error")
        finally:
            self.is_busy = False
            self.read_card(silent=True)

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
                time.sleep(0.12)
                if self._buzzer_dirty:
                    self.apply_buzzer_setting(conn)
                if self.mass_lock_active:
                    self._handle_mass_lock_tap(reader, conn)
                elif self.bulk_restore_active:
                    self._handle_bulk_restore_tap(reader, conn)
                elif self.batch_write_active:
                    self._handle_batch_write_tap(reader, conn)
                else:
                    self.read_card(existing_reader=reader, existing_conn=conn)
            else:
                conn.disconnect()
        except Exception:
            pass

    def run_card_action(self, title, prompt_text, action_fn):
        self.is_busy = True
        acted = False
        try:
            reader = self.get_selected_reader()
            if reader is None:
                raise RuntimeError("No PC/SC reader found. Check your USB connection.")

            conn = reader.createConnection()
            try:
                conn.connect()
                immediate = True
            except (NoCardException, CardConnectionException):
                immediate = False

            if immediate:
                try:
                    if self._buzzer_dirty:
                        self.apply_buzzer_setting(conn)
                    card_type, uid, _ = self.detect_card(conn)
                    msg = action_fn(conn, card_type, uid)
                    conn.disconnect()
                    acted = True
                    self.card_present = True
                    self.play_sound("action_ok")
                    QMessageBox.information(self, "Success", msg)
                except Exception as e:
                    try:
                        conn.disconnect()
                    except Exception:
                        pass
                    self.play_sound("error")
                    QMessageBox.critical(self, f"{title} Error", str(e))
            else:
                dlg = TapWaitDialog(self, title, prompt_text, action_fn)
                if dlg.exec_() == QDialog.Accepted:
                    acted = True
                    self.card_present = True
                    self.play_sound("action_ok")
                    QMessageBox.information(self, "Success", dlg.result_msg)
                elif dlg.error_msg:
                    self.play_sound("error")
                    QMessageBox.critical(self, f"{title} Error", dlg.error_msg)
        except Exception as e:
            self.play_sound("error")
            QMessageBox.critical(self, f"{title} Error", str(e))
        finally:
            self.is_busy = False
            if acted:
                self.read_card(silent=True)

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
        cc_bytes = b""
        cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
        if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4:
            cc_bytes = bytes(cc_data)
            if cc_data[0] == 0xE1 and cc_data[2] > 0:
                expected_pages = cc_data[2] * 2

        max_pages = expected_pages if expected_pages else 222
        raw = bytearray()
        incomplete = False
        page = 4
        end_page = 4 + max_pages

        while page < end_page:
            remaining = end_page - page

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
        return bytes(raw), incomplete, capacity_bytes, cc_bytes

    def write_raw_payload(self, conn, card_type, payload_bytes):
        if "MIFARE Classic" in card_type:
            keys = self.get_candidate_keys()
            data_blocks = [b for b in range(4, 64) if (b + 1) % 4 != 0]
            max_bytes = len(data_blocks) * 16
            if len(payload_bytes) > max_bytes:
                trimmed = payload_bytes.rstrip(b"\x00")
                if len(trimmed) <= max_bytes:
                    payload_bytes = trimmed
                else:
                    raise RuntimeError(f"Data ({len(trimmed)} B) exceeds MIFARE Classic 1K capacity ({max_bytes} B).")

            padded = payload_bytes + b"\x00" * ((16 - len(payload_bytes) % 16) % 16)
            chunks = [list(padded[i:i + 16]) for i in range(0, len(padded), 16)]
            for idx, chunk in enumerate(chunks):
                blk = data_blocks[idx]
                k, _ = self.auth_mifare_block(conn, blk, keys)
                if not k:
                    raise RuntimeError(f"Authentication failed on block {blk}. Enter the card's key.")
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, blk, 0x10] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at block {blk} (SW={sw1:02X}{sw2:02X}).")
                vdata, vsw1, vsw2 = conn.transmit([0xFF, 0xB0, 0x00, blk, 0x10])
                if (vsw1, vsw2) != (0x90, 0x00) or list(vdata) != chunk:
                    raise RuntimeError(f"Verification mismatch at block {blk} — keep card steady and retry.")
        else:
            cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
            if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4:
                if cc_data == [0x00, 0x00, 0x00, 0x00]:
                    conn.transmit([0xFF, 0xD6, 0x00, 0x03, 0x04, 0xE1, 0x10, 0x12, 0x00])
                    cc_data = [0xE1, 0x10, 0x12, 0x00]
                if cc_data[0] == 0xE1 and (cc_data[3] & 0x0F) == 0x0F:
                    raise RuntimeError("Tag is permanently read-only (locked).")
                if cc_data[0] == 0xE1 and cc_data[2] > 0:
                    max_bytes = cc_data[2] * 8
                    if len(payload_bytes) > max_bytes:
                        trimmed = payload_bytes.rstrip(b"\x00")
                        if len(trimmed) <= max_bytes:
                            payload_bytes = trimmed
                        else:
                            raise RuntimeError(f"Data ({len(trimmed)} B) exceeds tag capacity ({max_bytes} B).")

            padded = payload_bytes + b"\x00" * ((4 - len(payload_bytes) % 4) % 4)
            for i in range(0, len(padded), 4):
                page = 4 + (i // 4)
                chunk = list(padded[i:i + 4])
                _, sw1, sw2 = conn.transmit([0xFF, 0xD6, 0x00, page, 0x04] + chunk)
                if (sw1, sw2) != (0x90, 0x00):
                    raise RuntimeError(f"Write failed at page {page} (SW={sw1:02X}{sw2:02X}). Tag may be locked or full.")

            verified = bytearray()
            total_pages = len(padded) // 4
            for offset in range(total_pages):
                vdata, vsw1, vsw2 = conn.transmit([0xFF, 0xB0, 0x00, 4 + offset, 0x04])
                if (vsw1, vsw2) != (0x90, 0x00):
                    raise RuntimeError("Write verification failed — card moved during write. Tap again.")
                verified.extend(vdata)
            if bytes(verified) != padded:
                raise RuntimeError("Write verification mismatch — tag may be write-protected or moved early.")

    def permanent_lock_card(self):
        self.stop_other_auto_modes()
        if not self.danger_zone_bypassed:
            current_info = f"{self.last_card_label} (UID: {self.last_uid})" if self.last_uid else ""
            dlg = PermanentLockDialog(self, current_info=current_info)
            if dlg.exec_() != QDialog.Accepted:
                return
            if dlg.bypass_session():
                self.danger_zone_bypassed = True
                self._refresh_danger_zone_ui()

        self.run_card_action(
            "Permanent Read-Only Lock",
            "Approach the reader with the NTAG213/215/216 tag to PERMANENTLY LOCK.",
            self._execute_ntag_lock,
        )

    def _handle_batch_write_tap(self, reader, conn):
        self.is_busy = True
        try:
            card_type, uid, _ = self.detect_card(conn)
            uid_clean = uid.replace(" ", "")
            if uid_clean in self.batch_written_uids:
                self.batch_status_lbl.setText(f"Skipped already written ({uid_clean}) | {self.batch_count} total")
                self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_muted};")
                conn.disconnect()
                self.play_sound("read_ok")
                return

            self.write_raw_payload(conn, card_type, self.batch_payload)
            conn.disconnect()
            self.batch_written_uids.add(uid_clean)
            self.batch_count += 1
            self.batch_status_lbl.setText(f"Written & verified: {uid_clean} ({self.batch_count} total)")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_ok};")
            self.play_sound("action_ok")
        except Exception as e:
            try:
                conn.disconnect()
            except Exception:
                pass
            self.batch_status_lbl.setText(f"Batch write error: {e}")
            self.batch_status_lbl.setStyleSheet(f"font-weight: bold; color: {self.c_err};")
            self.play_sound("error")
        finally:
            self.is_busy = False
            self.read_card(silent=True)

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

        def _do_format(conn, card_type, uid):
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
                return f"MIFARE Classic formatted ({wiped} data blocks cleared)."
            else:
                cc_data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, 0x03, 0x04])
                user_pages = 36
                if (sw1, sw2) == (0x90, 0x00) and len(cc_data) == 4:
                    if cc_data == [0x00, 0x00, 0x00, 0x00]:
                        conn.transmit([0xFF, 0xD6, 0x00, 0x03, 0x04, 0xE1, 0x10, 0x12, 0x00])
                    elif cc_data[0] == 0xE1 and (cc_data[3] & 0x0F) == 0x0F:
                        raise RuntimeError("Tag is permanently read-only and cannot be formatted.")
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
                return f"Tag formatted cleanly ({user_pages} pages cleared)."

        self.run_card_action(
            "Format Card",
            "Approach the reader with the card or sticker you want to format / wipe.",
            _do_format,
        )

    def read_card(self, existing_reader=None, existing_conn=None, silent=False):
        self.is_busy = True
        self.last_raw_bytes = b""
        self.last_decoded_summary = ""
        self.last_qr_text = ""
        self.save_btn.setEnabled(False)
        self.copy_uid_btn.setEnabled(False)
        self.copy_content_btn.setEnabled(False)
        self.copy_hex_btn.setEnabled(False)
        self.send_qr_btn.setEnabled(False)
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
            cc_bytes = b""
            mifare_blocks = []

            if "MIFARE Classic" in card_type:
                keys = self.get_candidate_keys()
                capacity_bytes = 720
                for sector in range(1, 16):
                    first_block = sector * 4
                    k, _ = self.auth_mifare_block(conn, first_block, keys)
                    if not k:
                        locked_sectors += 1
                        for offset in range(3):
                            mifare_blocks.append((sector, first_block + offset, None))
                        continue
                    for offset in range(3):
                        b_num = first_block + offset
                        data, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, b_num, 0x10])
                        if (sw1, sw2) == (0x90, 0x00):
                            blk_bytes = bytes(data)
                            raw.extend(blk_bytes)
                            mifare_blocks.append((sector, b_num, blk_bytes))
                        else:
                            read_incomplete = True
                            mifare_blocks.append((sector, b_num, b""))
                hex_dump_text = format_mifare_hex(mifare_blocks)
            else:
                ntag_bytes, read_incomplete, capacity_bytes, cc_bytes = self.read_ntag_safe(conn)
                raw.extend(ntag_bytes)
                card_type = ntag_label_from_bytes(capacity_bytes)
                hex_dump_text = format_ntag_hex(cc_bytes, ntag_bytes)

            self.last_raw_bytes = bytes(raw)
            self.last_tag_capacity = capacity_bytes
            self.last_card_label = card_type
            self.update_payload_size()

            used_b = used_byte_count(self.last_raw_bytes)
            if capacity_bytes > 0:
                pct = min(100, int((used_b / capacity_bytes) * 100))
                self.mem_bar.setValue(pct)
                self.mem_bar.setFormat(f"{used_b} / {capacity_bytes} bytes used ({pct}%)")
            else:
                self.mem_bar.setValue(0)
                self.mem_bar.setFormat(f"{len(self.last_raw_bytes)} bytes read")

            is_ro = bool(len(cc_bytes) == 4 and cc_bytes[0] == 0xE1 and (cc_bytes[3] & 0x0F) == 0x0F)
            ro_badge = "  [LOCKED READ-ONLY]" if is_ro else ""

            self.hex_box.setPlainText(hex_dump_text)
            self.copy_hex_btn.setEnabled(True)
            self.copy_uid_btn.setEnabled(bool(self.last_uid))
            self.tag_info_lbl.setText(f"{card_type}  |  UID: {uid}{ro_badge}")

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
                if not silent:
                    self.play_sound("error")
                return

            self.status_label.setText(f"Reader: {reader}  |  Ready")
            self.save_btn.setEnabled(len(self.last_raw_bytes) > 0)

            parts = [
                f"<div style='font-family:monospace;'>"
                f"<b>Card Type:</b> {html.escape(card_type)}{html.escape(ro_badge)}<br>"
                f"<b>UID:</b> {html.escape(uid)}<br>"
                f"<b>Data Read:</b> {len(self.last_raw_bytes)} bytes ({used_b} bytes used)"
            ]
            if locked_sectors:
                parts.append(f"<br><b>Note:</b> {locked_sectors} encrypted sector(s) skipped (key required).")
            parts.append("</div><hr>")

            ndef_records = parse_ndef_from_bytes(self.last_raw_bytes)
            decoded_summary = ""
            qr_candidate = ""

            if ndef_records:
                decoded_summary = " | ".join(val for _, val, _ in ndef_records)
                qr_candidate = next((q for _, _, q in ndef_records if q), "")
                parts.append(f"<p><b>Decoded NDEF Records ({len(ndef_records)}):</b></p><ul>")
                for kind, val, _ in ndef_records:
                    if kind == "url":
                        parts.append(f"<li><b>Link / URI:</b> {self.format_link_html(val)}</li>")
                    elif kind == "text":
                        parts.append(f"<li><b>Text:</b> {self.linkify_text(val)}</li>")
                    elif kind == "wifi":
                        parts.append(f"<li><b>Wi-Fi Credentials:</b> {html.escape(val)}</li>")
                    elif kind == "vcard":
                        vc_html = html.escape(val).replace("\n", "<br>")
                        parts.append(f"<li><b>Contact (vCard):</b><br><code>{vc_html}</code></li>")
                    elif kind == "aar":
                        parts.append(f"<li><b>Android App (AAR):</b> <code>{html.escape(val)}</code></li>")
                    else:
                        parts.append(f"<li><code>{html.escape(val)}</code></li>")
                parts.append("</ul>")
            else:
                strings = extract_ascii_strings(self.last_raw_bytes)
                if strings:
                    decoded_summary = " | ".join(strings)
                    qr_candidate = strings[0]
                    parts.append("<p><b>Raw Readable Strings (Non-NDEF):</b></p><ul>")
                    for s in strings:
                        parts.append(f"<li>{self.linkify_text(s)}</li>")
                    parts.append("</ul>")
                else:
                    parts.append("<p><i>No NDEF records or readable text found (tag is blank, formatted, or encrypted).</i></p>")

            decoded_html = "".join(parts)
            self.last_decoded_summary = decoded_summary
            self.last_qr_text = qr_candidate
            self.copy_content_btn.setEnabled(bool(decoded_summary))
            self.send_qr_btn.setEnabled(bool(qr_candidate))
            self.output_box.setHtml(decoded_html)

            self._add_to_history(
                uid, card_type, self.last_raw_bytes, decoded_summary,
                qr_candidate, decoded_html, hex_dump_text, capacity_bytes
            )

            if self.bulk_active and len(self.last_raw_bytes) > 0:
                self._handle_bulk_save(self.last_uid, card_type, self.last_raw_bytes, decoded_summary)
            elif not silent:
                self.play_sound("read_ok")

        except Exception as e:
            self.status_label.setText(f"Error: {e}")
            if not silent:
                self.play_sound("error")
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
            self.play_sound("action_ok")
            QMessageBox.information(self, "Saved", f"Saved {len(self.last_raw_bytes)} bytes to:\n{path}")

    def clone_from_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select NFC Dump to Clone", "", "NFC Dump Files (*.bin *.mfd);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                dump_bytes = f.read()
            if not dump_bytes:
                raise RuntimeError("Selected file is empty.")
        except Exception as e:
            QMessageBox.critical(self, "File Error", str(e))
            return

        def _do_clone(conn, card_type, uid):
            self.write_raw_payload(conn, card_type, dump_bytes)
            return f"Cloned and verified {os.path.basename(path)} onto {card_type} ({uid})!"

        self.run_card_action(
            "Clone Dump to Card",
            f"Approach the reader with a blank tag to clone:\n{os.path.basename(path)}",
            _do_clone,
        )

    def write_card(self):
        try:
            tlv = self.build_tlv_from_form()
        except ValueError as ve:
            QMessageBox.warning(self, "Missing Input", str(ve))
            return

        rec_note = f"{len(self.multi_records)} records, " if self.multi_records else ""

        def _do_write(conn, card_type, uid):
            self.write_raw_payload(conn, card_type, tlv)
            return f"Written and verified ({rec_note}{len(tlv)} bytes) on {card_type} ({uid})!"

        self.run_card_action(
            "Write to Card",
            f"Approach the reader with your NFC card or sticker to write ({rec_note}{len(tlv)} bytes).",
            _do_write,
        )


if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    win = NFCStudio()
    win.show()
    sys.exit(app.exec_())
