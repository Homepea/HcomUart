# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import queue
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyqtgraph as pg
import serial
from serial.tools import list_ports

from PyQt6.QtCore import QDateTime, QSize, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCloseEvent, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR

USER_CONFIG_DIR = Path.home() / ".hcom"
CONFIG_PATH = USER_CONFIG_DIR / "hcom_uart_config.json"
COMMANDS_PATH = USER_CONFIG_DIR / "quick_commands.json"
LEGACY_CONFIG_PATH = APP_DIR / "hcom_uart_config.json"
LEGACY_COMMANDS_PATH = APP_DIR / "quick_commands.json"
ICON_PATH = RESOURCE_DIR / "icon.ico"
C_DEMO_PATH = RESOURCE_DIR / "wave_protocol_demo.c"
WAVE_COLORS = ["#ef4444", "#f97316", "#eab308", "#22c55e", "#06b6d4", "#3b82f6", "#8b5cf6", "#ec4899"]

WAVE_TIMER_MS = 20  # plot/parse timer tick
WAVE_REFRESH_MS = 18  # repaint threshold, kept below the tick so no frame is skipped (~50 fps)
WAVE_AUTO_AXIS_INTERVAL = 0.5  # seconds between automatic axis range updates
WAVE_QUEUE_CHUNK = 64 * 1024  # max bytes parsed per plot tick
SERIAL_BATCH_BYTES = 4096  # coalesce small serial reads before emitting
SERIAL_BATCH_SECONDS = 0.01


LIGHT_QSS = """
QWidget {
    background: #f5f6f8;
    color: #1f2933;
    font-family: "Arial", "Microsoft YaHei UI", "Microsoft YaHei";
    font-size: 10pt;
    font-weight: 600;
}
QMainWindow, QStatusBar {
    background: #f5f6f8;
}
QLabel, QCheckBox {
    background: transparent;
}
QPlainTextEdit, QTextEdit, QLineEdit, QComboBox, QSpinBox, QTableWidget {
    background: #ffffff;
    color: #111827;
    border: 1px solid #c9d0d8;
    border-radius: 6px;
    padding: 5px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QPushButton, QToolButton {
    background: #fdfefe;
    border: 1px solid #bcc6d2;
    border-radius: 6px;
    padding: 7px 12px;
    min-height: 20px;
}
QPushButton:hover, QToolButton:hover {
    background: #e9f1ff;
    border-color: #3b82f6;
}
QPushButton:pressed, QToolButton:pressed {
    background: #dbeafe;
}
QPushButton:disabled, QToolButton:disabled {
    color: #8a94a3;
    background: #eef1f5;
}
QGroupBox {
    background: #ffffff;
    border: 1px solid #d5dbe3;
    border-radius: 8px;
    margin-top: 14px;
    padding: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #334155;
}
QTabWidget::pane {
    border: 1px solid #d5dbe3;
    border-radius: 8px;
    background: #ffffff;
    top: -1px;
}
QTabBar::tab {
    background: #e8edf4;
    border: 1px solid #cfd6df;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #ffffff;
    color: #1d4ed8;
}
QHeaderView::section {
    background: #edf1f7;
    border: 1px solid #c9d0d8;
    padding: 4px;
}
QWidget#TopBar, QWidget#PanelSurface {
    background: #ffffff;
    border: 1px solid #d5dbe3;
    border-radius: 8px;
}
QLabel#AppTitle {
    color: #0f172a;
    font-size: 13pt;
    font-weight: 800;
}
QLabel#SectionTitle {
    color: #334155;
    font-size: 11pt;
    font-weight: 800;
}
QPushButton#PrimaryButton {
    background: #2563eb;
    border-color: #1d4ed8;
    color: #ffffff;
}
QPushButton#PrimaryButton:hover {
    background: #1d4ed8;
}
"""


DARK_QSS = """
QWidget {
    background: #1f2329;
    color: #e5e7eb;
    font-family: "Arial", "Microsoft YaHei UI", "Microsoft YaHei";
    font-size: 10pt;
    font-weight: 600;
}
QMainWindow, QStatusBar {
    background: #1f2329;
}
QLabel, QCheckBox {
    background: transparent;
}
QPlainTextEdit, QTextEdit, QLineEdit, QComboBox, QSpinBox, QTableWidget {
    background: #111827;
    color: #f3f4f6;
    border: 1px solid #4b5563;
    border-radius: 6px;
    padding: 5px;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
}
QPushButton, QToolButton {
    background: #2b313a;
    color: #f3f4f6;
    border: 1px solid #4b5563;
    border-radius: 6px;
    padding: 7px 12px;
    min-height: 20px;
}
QPushButton:hover, QToolButton:hover {
    background: #374151;
    border-color: #60a5fa;
}
QPushButton:pressed, QToolButton:pressed {
    background: #1d4ed8;
}
QPushButton:disabled, QToolButton:disabled {
    color: #6b7280;
    background: #242933;
}
QGroupBox {
    background: #242a33;
    border: 1px solid #4b5563;
    border-radius: 8px;
    margin-top: 14px;
    padding: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #d1d5db;
}
QTabWidget::pane {
    border: 1px solid #4b5563;
    border-radius: 8px;
    background: #111827;
    top: -1px;
}
QTabBar::tab {
    background: #2b313a;
    border: 1px solid #4b5563;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #111827;
    color: #93c5fd;
}
QHeaderView::section {
    background: #2b313a;
    color: #e5e7eb;
    border: 1px solid #4b5563;
    padding: 4px;
}
QWidget#TopBar, QWidget#PanelSurface {
    background: #242a33;
    border: 1px solid #4b5563;
    border-radius: 8px;
}
QLabel#AppTitle {
    color: #f8fafc;
    font-size: 13pt;
    font-weight: 800;
}
QLabel#SectionTitle {
    color: #e5e7eb;
    font-size: 11pt;
    font-weight: 800;
}
QPushButton#PrimaryButton {
    background: #2563eb;
    border-color: #60a5fa;
    color: #ffffff;
}
QPushButton#PrimaryButton:hover {
    background: #1d4ed8;
}
"""


DEFAULT_CONFIG: dict[str, Any] = {
    "theme": "light",
    "baudrate": 115200,
    "data_bits": 8,
    "stop_bits": "1",
    "parity": "None",
    "flow_control": "None",
    "encoding": "GBK",
    "display_mode": "Text",
    "timestamp": False,
    "auto_scroll": True,
    "send_hex": False,
    "send_crlf": True,
    "send_clear_after": False,
    "timer_hex": False,
    "timer_crlf": True,
    "timer_interval": 1000,
    "max_lines": 3000,
    "packet_grouping": False,
    "packet_timeout_ms": 30,
    "rts": False,
    "dtr": False,
    "window_geometry": None,
}


DEFAULT_COMMANDS: dict[str, list[dict[str, Any]]] = {
    "常用": [
        {"name": "AT", "content": "AT", "hex": False, "crlf": True},
        {"name": "复位", "content": "AT+RST", "hex": False, "crlf": True},
        {"name": "查询版本", "content": "AT+GMR", "hex": False, "crlf": True},
    ]
}


@dataclass
class SerialSettings:
    port: str
    baudrate: int
    bytesize: int
    stopbits: float
    parity: str
    flow_control: str
    rts: bool
    dtr: bool


class SerialWorker(QThread):
    data_received = pyqtSignal(bytes)
    opened = pyqtSignal()
    closed = pyqtSignal()
    error = pyqtSignal(str)
    lines_changed = pyqtSignal(bool, bool, bool)

    def __init__(self, settings: SerialSettings, parent: QWidget | None = None):
        super().__init__(parent)
        self.settings = settings
        self._commands: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._running = True
        self._serial: serial.Serial | None = None

    def run(self) -> None:
        try:
            xonxoff = self.settings.flow_control == "XON/XOFF"
            rtscts = self.settings.flow_control == "RTS/CTS"
            self._serial = serial.Serial(
                port=self.settings.port,
                baudrate=self.settings.baudrate,
                bytesize=self.settings.bytesize,
                stopbits=self.settings.stopbits,
                parity=self.settings.parity,
                timeout=0.05,
                write_timeout=1,
                xonxoff=xonxoff,
                rtscts=rtscts,
            )
            self._serial.rts = self.settings.rts
            self._serial.dtr = self.settings.dtr
            self.opened.emit()
        except Exception as exc:
            self.error.emit(f"打开串口失败: {exc}")
            self.closed.emit()
            return

        last_line_poll = 0.0
        last_emit = time.monotonic()
        pending = bytearray()
        try:
            while self._running and self._serial:
                self._drain_commands()
                try:
                    waiting = self._serial.in_waiting
                    data = self._serial.read(waiting or 1)
                except Exception as exc:
                    self.error.emit(f"读取串口失败: {exc}")
                    break

                now = time.monotonic()
                if data:
                    pending.extend(data)
                if pending and (
                    len(pending) >= SERIAL_BATCH_BYTES or now - last_emit >= SERIAL_BATCH_SECONDS
                ):
                    self.data_received.emit(bytes(pending))
                    pending.clear()
                    last_emit = now

                if now - last_line_poll >= 0.2:
                    last_line_poll = now
                    self._emit_line_status()
        finally:
            if pending:
                self.data_received.emit(bytes(pending))
            try:
                if self._serial and self._serial.is_open:
                    self._serial.close()
            except Exception:
                pass
            self.closed.emit()

    def _drain_commands(self) -> None:
        while True:
            try:
                name, payload = self._commands.get_nowait()
            except queue.Empty:
                return

            if not self._serial:
                continue

            try:
                if name == "write":
                    self._serial.write(payload)
                elif name == "rts":
                    self._serial.rts = bool(payload)
                elif name == "dtr":
                    self._serial.dtr = bool(payload)
                elif name == "close":
                    self._running = False
                    return
            except Exception as exc:
                self.error.emit(f"串口操作失败: {exc}")

    def _emit_line_status(self) -> None:
        if not self._serial:
            return
        try:
            self.lines_changed.emit(bool(self._serial.cts), bool(self._serial.dsr), bool(self._serial.cd))
        except Exception:
            pass

    def write(self, data: bytes) -> None:
        self._commands.put(("write", data))

    def set_rts(self, value: bool) -> None:
        self._commands.put(("rts", value))

    def set_dtr(self, value: bool) -> None:
        self._commands.put(("dtr", value))

    def stop(self) -> None:
        self._running = False
        self._commands.put(("close", None))


class PortScanner(QThread):
    ports_changed = pyqtSignal(list)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._running = True
        self._last_snapshot: list[tuple[str, str]] = []

    def run(self) -> None:
        while self._running:
            snapshot: list[tuple[str, str]] = []
            try:
                snapshot = [(port.device, port.description) for port in list_ports.comports()]
            except Exception:
                snapshot = []
            if snapshot != self._last_snapshot:
                self._last_snapshot = snapshot
                self.ports_changed.emit(snapshot)
            self.msleep(1000)

    def stop(self) -> None:
        self._running = False


class WaveBuffer:
    def __init__(self, channels: int = 8, capacity: int = 20000):
        self.channels = channels
        self.capacity = capacity
        self.data = np.full((channels, capacity), np.nan, dtype=np.float32)
        self.write_index = 0
        self.total_samples = 0
        self.frame_x = np.array([], dtype=np.float32)
        self.frame_y = np.array([], dtype=np.float32)
        self.frame_channel = 0

    def append_sample(self, values: list[float]) -> None:
        for ch in range(self.channels):
            self.data[ch, self.write_index] = values[ch] if ch < len(values) else np.nan
        self.write_index = (self.write_index + 1) % self.capacity
        self.total_samples += 1

    def rolling_view(self, points: int) -> tuple[np.ndarray, np.ndarray]:
        count = min(max(1, points), self.capacity, self.total_samples)
        if count <= 0:
            return np.array([], dtype=np.float32), np.empty((self.channels, 0), dtype=np.float32)

        start = (self.write_index - count) % self.capacity
        if start < self.write_index or self.total_samples < self.capacity:
            y = self.data[:, start : start + count]
        else:
            y = np.concatenate((self.data[:, start:], self.data[:, : self.write_index]), axis=1)
        x = np.arange(-count + 1, 1, dtype=np.float32)
        return x, y

    def set_frame(self, channel: int, x0: float, dx: float, values: list[float]) -> None:
        y = np.asarray(values, dtype=np.float32)
        x = x0 + np.arange(y.size, dtype=np.float32) * dx
        self.frame_channel = channel
        self.frame_x = x
        self.frame_y = y

    def rolling_pixels(self, points: int, buckets: int) -> tuple[np.ndarray, np.ndarray]:
        """Rolling window reduced to min/max pairs, ~2 points per bucket."""
        x, y = self.rolling_view(points)
        n = y.shape[1]
        buckets = max(1, min(int(buckets), n))
        if n <= buckets * 2:
            return x, y
        bucket_starts = np.linspace(0, n, buckets + 1, dtype=np.int64)[:-1]
        valid = np.isfinite(y)
        lo = np.minimum.reduceat(np.where(valid, y, np.inf), bucket_starts, axis=1)
        hi = np.maximum.reduceat(np.where(valid, y, -np.inf), bucket_starts, axis=1)
        lo[~np.isfinite(lo)] = np.nan
        hi[~np.isfinite(hi)] = np.nan
        out = np.empty((self.channels, buckets * 2), dtype=np.float32)
        out[:, 0::2] = lo
        out[:, 1::2] = hi
        xx = np.linspace(float(x[0]), float(x[-1]), buckets * 2, dtype=np.float32)
        return xx, out


def downsample_minmax(x: np.ndarray, y: np.ndarray, buckets: int) -> tuple[np.ndarray, np.ndarray]:
    """Reduce a single series to min/max pairs to keep peaks while drawing less."""
    n = y.size
    buckets = max(1, min(int(buckets), n))
    if n <= buckets * 2:
        return x, y
    bucket_starts = np.linspace(0, n, buckets + 1, dtype=np.int64)[:-1]
    valid = np.isfinite(y)
    lo = np.minimum.reduceat(np.where(valid, y, np.inf), bucket_starts)
    hi = np.maximum.reduceat(np.where(valid, y, -np.inf), bucket_starts)
    lo[~np.isfinite(lo)] = np.nan
    hi[~np.isfinite(hi)] = np.nan
    out = np.empty(buckets * 2, dtype=np.float32)
    out[0::2] = lo
    out[1::2] = hi
    xx = np.linspace(float(x[0]), float(x[-1]), buckets * 2, dtype=np.float32)
    return xx, out


class WaveParser:
    def __init__(self):
        self._buffer = ""

    def feed(self, data: bytes) -> tuple[list[list[float]], list[tuple[int, float, float, list[float]]]]:
        self._buffer += data.decode("ascii", errors="ignore")
        if "\n" not in self._buffer:
            self._buffer = self._buffer[-8192:]
            return [], []

        parts = self._buffer.splitlines(keepends=True)
        if parts and not parts[-1].endswith(("\n", "\r")):
            self._buffer = parts.pop()
        else:
            self._buffer = ""

        samples: list[list[float]] = []
        frames: list[tuple[int, float, float, list[float]]] = []
        for raw_line in parts:
            line = raw_line.strip()
            if not line:
                continue
            parsed = self._parse_line(line)
            if not parsed:
                continue
            kind, payload = parsed
            if kind == "S":
                samples.append(payload)
            elif kind == "F":
                frames.append(payload)
        return samples, frames

    def _parse_line(self, line: str) -> tuple[str, Any] | None:
        tokens = [token.strip() for token in line.replace(";", ",").split(",") if token.strip()]
        if not tokens:
            return None
        head = tokens[0].upper()
        try:
            if head == "S" and len(tokens) >= 2:
                return "S", [float(token) for token in tokens[1:9]]
            if head == "F" and len(tokens) >= 5:
                channel = int(float(tokens[1]))
                x0 = float(tokens[2])
                dx = float(tokens[3])
                values = [float(token) for token in tokens[4:]]
                return "F", (channel, x0, dx, values)
            if len(tokens) == 8:
                return "S", [float(token) for token in tokens]
        except ValueError:
            return None
        return None


class BinaryFrameParser:
    def __init__(self):
        self._buffer = bytearray()
        self._locked = False
        self._frame_bytes = 0

    def reset(self) -> None:
        self._buffer.clear()
        self._locked = False

    def feed(self, data: bytes, frame_bytes: int, dtype_name: str, endian: str) -> list[np.ndarray]:
        if frame_bytes < 4:
            return []
        if frame_bytes != self._frame_bytes:
            self._frame_bytes = frame_bytes
            self.reset()
        self._buffer.extend(data)

        frames: list[np.ndarray] = []
        terminator = b"\xff\xff"
        while len(self._buffer) >= frame_bytes:
            if self._buffer[frame_bytes - 2 : frame_bytes] == terminator:
                raw = bytes(self._buffer[:frame_bytes])
                del self._buffer[:frame_bytes]
                self._locked = True
                frames.append(decode_binary_payload(raw[:-2], dtype_name, endian))
                continue

            if self._locked:
                self._locked = False
                del self._buffer[0]
                continue

            tail_index = self._buffer.find(terminator)
            while tail_index >= 0 and tail_index < frame_bytes - 2:
                del self._buffer[: tail_index + 2]
                tail_index = self._buffer.find(terminator)

            if tail_index < 0:
                if len(self._buffer) > frame_bytes - 1:
                    del self._buffer[: -(frame_bytes - 1)]
                break

            start = tail_index - (frame_bytes - 2)
            if start > 0:
                del self._buffer[:start]

        if len(self._buffer) > frame_bytes * 64:
            del self._buffer[: -frame_bytes * 2]
            self._locked = False
        return frames


class CommandDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, command: dict[str, Any] | None = None):
        super().__init__(parent)
        self.setWindowTitle("快捷指令")
        self.resize(460, 260)
        command = command or {"name": "", "content": "", "hex": False, "crlf": True}

        self.name_edit = QLineEdit(str(command.get("name", "")))
        self.content_edit = QTextEdit(str(command.get("content", "")))
        self.hex_check = QCheckBox("HEX")
        self.hex_check.setChecked(bool(command.get("hex", False)))
        self.crlf_check = QCheckBox("追加 CRLF")
        self.crlf_check.setChecked(bool(command.get("crlf", True)))

        form = QFormLayout()
        form.addRow("名称", self.name_edit)
        form.addRow("内容", self.content_edit)

        options = QHBoxLayout()
        options.addWidget(self.hex_check)
        options.addWidget(self.crlf_check)
        options.addStretch(1)

        ok_btn = QPushButton("确定")
        cancel_btn = QPushButton("取消")
        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(ok_btn)
        buttons.addWidget(cancel_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(options)
        layout.addLayout(buttons)

    def command(self) -> dict[str, Any]:
        return {
            "name": self.name_edit.text().strip() or "未命名",
            "content": self.content_edit.toPlainText(),
            "hex": self.hex_check.isChecked(),
            "crlf": self.crlf_check.isChecked(),
        }


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        prepare_user_config()
        self.setWindowTitle("串口助手")
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1180, 760)

        self.config = load_json(CONFIG_PATH, DEFAULT_CONFIG)
        self.commands = load_json(COMMANDS_PATH, DEFAULT_COMMANDS)
        self.worker: SerialWorker | None = None
        self.port_scanner: PortScanner | None = None
        self.pending_ports: list[tuple[str, str]] = []
        self.wave_buffer = WaveBuffer()
        self.wave_parser = WaveParser()
        self.binary_frame_parser = BinaryFrameParser()
        self.wave_rx_queue = bytearray()
        self.wave_dirty = False
        self.frame_dirty = False
        self.rx_count = 0
        self.tx_count = 0
        self.rx_buffer = bytearray()
        self.receive_display_queue = bytearray()
        self.receive_inline_has_text = False
        self.receive_text_line_start = True
        self.receive_line_count = 0
        self.last_wave_paint = 0.0
        self.last_auto_axis = 0.0
        self._rolling_x_span: tuple[float, float] | None = None

        self.rx_flush_timer = QTimer(self)
        self.rx_flush_timer.setSingleShot(True)
        self.rx_flush_timer.timeout.connect(self.flush_receive_buffer)
        self.receive_display_timer = QTimer(self)
        self.receive_display_timer.timeout.connect(self.flush_receive_display)
        self.receive_display_timer.start(30)
        self.send_timer = QTimer(self)
        self.send_timer.timeout.connect(self.send_timer_content)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.wave_update_timer = QTimer(self)
        self.wave_update_timer.timeout.connect(self.update_wave_plots)
        self.wave_update_timer.start(WAVE_TIMER_MS)

        self.build_ui()
        self.restore_config()
        self.start_port_scanner()
        self.apply_theme(str(self.config.get("theme", "light")))
        self.update_connection_state(False)
        self.update_clock()

    def build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(12, 10, 12, 6)
        root_layout.setSpacing(10)

        root_layout.addWidget(self.build_top_bar())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.build_main_display_panel())
        splitter.addWidget(self.build_right_panel())
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([850, 360])
        root_layout.addWidget(splitter, 1)

        root_layout.addWidget(self.build_send_panel())
        self.setCentralWidget(root)
        self.build_status_bar()

    def build_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        bar.setMinimumHeight(58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(170)
        self.port_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.open_btn = QPushButton("打开串口")
        self.open_btn.setObjectName("PrimaryButton")
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["浅色", "深色"])
        self.theme_combo.currentTextChanged.connect(self.on_theme_changed)
        self.save_receive_tool_btn = QPushButton("保存接收")
        self.export_cmd_tool_btn = QPushButton("导出指令")
        self.import_cmd_tool_btn = QPushButton("导入指令")
        self.open_btn.clicked.connect(self.toggle_serial)
        self.save_receive_tool_btn.clicked.connect(self.save_receive)
        self.export_cmd_tool_btn.clicked.connect(self.export_commands)
        self.import_cmd_tool_btn.clicked.connect(self.import_commands)

        layout.addWidget(QLabel("串口"))
        layout.addWidget(self.port_combo, 1)
        layout.addWidget(self.open_btn)
        layout.addSpacing(18)
        layout.addWidget(QLabel("主题"))
        layout.addWidget(self.theme_combo)
        layout.addWidget(self.save_receive_tool_btn)
        layout.addWidget(self.export_cmd_tool_btn)
        layout.addWidget(self.import_cmd_tool_btn)
        layout.addStretch(1)
        return bar

    def build_main_display_panel(self) -> QWidget:
        tabs = QTabWidget()
        tabs.setObjectName("PanelSurface")
        self.main_tabs = tabs
        self.rolling_panel = self.build_rolling_wave_panel()
        self.frame_panel = self.build_frame_wave_panel()
        tabs.addTab(self.build_receive_panel(), "接收")
        tabs.addTab(self.rolling_panel, "滚动波形")
        tabs.addTab(self.frame_panel, "整帧波形")
        tabs.addTab(self.build_c_demo_panel(), "C Demo")
        tabs.currentChanged.connect(self.on_main_tab_changed)
        return tabs

    def build_receive_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        tools = QHBoxLayout()
        self.display_combo = QComboBox()
        self.display_combo.addItems(["Text", "HEX", "HEX + Text"])
        self.display_combo.currentTextChanged.connect(self.on_display_mode_changed)
        self.encoding_combo = QComboBox()
        self.encoding_combo.addItems(["GBK", "UTF-8", "ASCII", "原始字节"])
        self.timestamp_check = QCheckBox("时间戳")
        self.auto_scroll_check = QCheckBox("自动滚动")
        self.clear_receive_btn = QPushButton("清空接收")
        self.save_receive_btn = QPushButton("保存接收")
        self.clear_receive_btn.clicked.connect(self.clear_receive)
        self.save_receive_btn.clicked.connect(self.save_receive)

        tools.addWidget(QLabel("显示"))
        tools.addWidget(self.display_combo)
        tools.addWidget(QLabel("编码"))
        tools.addWidget(self.encoding_combo)
        tools.addWidget(self.timestamp_check)
        tools.addWidget(self.auto_scroll_check)
        tools.addStretch(1)
        tools.addWidget(self.save_receive_btn)
        tools.addWidget(self.clear_receive_btn)
        layout.addLayout(tools)

        self.receive_edit = QPlainTextEdit()
        self.receive_edit.setReadOnly(True)
        self.receive_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.receive_edit, 1)
        return panel

    def build_rolling_wave_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        controls = QHBoxLayout()
        self.wave_points_spin = QSpinBox()
        self.wave_points_spin.setRange(100, 20000)
        self.wave_points_spin.setSingleStep(500)
        self.wave_points_spin.setValue(5000)
        self.wave_auto_y_check = QCheckBox("自动Y轴")
        self.wave_auto_y_check.setChecked(True)
        self.wave_y_min_spin = make_double_spin(-1000000, 1000000, -1200, 100)
        self.wave_y_max_spin = make_double_spin(-1000000, 1000000, 1200, 100)
        controls.addWidget(compact_pair("滚动点数", self.wave_points_spin))
        controls.addWidget(self.wave_auto_y_check)
        controls.addWidget(compact_pair("Y最小", self.wave_y_min_spin))
        controls.addWidget(compact_pair("Y最大", self.wave_y_max_spin))
        controls.addStretch(1)
        layout.addLayout(controls)

        channel_grid = QGridLayout()
        self.wave_channel_checks: list[QCheckBox] = []
        self.wave_color_combos: list[QComboBox] = []
        for ch in range(8):
            check = QCheckBox(f"CH{ch}")
            check.setChecked(True)
            color_combo = color_combo_box(WAVE_COLORS[ch])
            color_combo.currentIndexChanged.connect(self.update_wave_pens)
            check.toggled.connect(self.update_wave_pens)
            self.wave_channel_checks.append(check)
            self.wave_color_combos.append(color_combo)
            col = (ch % 4) * 2
            row = ch // 4
            channel_grid.addWidget(check, row, col)
            channel_grid.addWidget(color_combo, row, col + 1)
        layout.addLayout(channel_grid)

        self.rolling_plot = pg.PlotWidget()
        self.rolling_plot.showGrid(x=True, y=True, alpha=0.25)
        self.rolling_plot.setLabel("bottom", "samples")
        self.rolling_plot.setLabel("left", "value")
        self.rolling_plot.setMouseEnabled(x=True, y=True)
        self.rolling_plot.setClipToView(True)
        self.rolling_plot.setDownsampling(auto=True, mode="peak")
        self.rolling_curves = [self.rolling_plot.plot(pen=pg.mkPen(WAVE_COLORS[ch], width=1.6)) for ch in range(8)]
        layout.addWidget(self.rolling_plot, 1)
        return panel

    def build_frame_wave_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        controls = QVBoxLayout()
        self.frame_channel_label = QLabel("CH0")
        self.frame_color_combo = color_combo_box("#3b82f6")
        self.frame_color_combo.currentIndexChanged.connect(self.update_wave_pens)
        self.binary_frame_bytes_spin = QSpinBox()
        self.binary_frame_bytes_spin.setRange(4, 4096)
        self.binary_frame_bytes_spin.setValue(130)
        self.binary_frame_dtype_combo = QComboBox()
        self.binary_frame_dtype_combo.addItems(["u8", "s8", "u16", "s16", "u32", "s32"])
        self.binary_frame_endian_combo = QComboBox()
        self.binary_frame_endian_combo.addItems(["Little", "Big"])
        self.binary_frame_bytes_spin.valueChanged.connect(self.on_binary_frame_config_changed)
        self.binary_frame_dtype_combo.currentTextChanged.connect(self.on_binary_frame_config_changed)
        self.binary_frame_endian_combo.currentTextChanged.connect(self.on_binary_frame_config_changed)
        self.frame_auto_axis_check = QCheckBox("自动坐标")
        self.frame_auto_axis_check.setChecked(True)
        self.frame_x_min_spin = make_double_spin(-1000000, 1000000, 0, 1)
        self.frame_x_max_spin = make_double_spin(-1000000, 1000000, 255, 1)
        self.frame_y_min_spin = make_double_spin(-1000000, 1000000, -1200, 100)
        self.frame_y_max_spin = make_double_spin(-1000000, 1000000, 1200, 100)

        binary_row = QHBoxLayout()
        binary_row.setSpacing(14)
        binary_row.addWidget(compact_pair("长度", self.binary_frame_bytes_spin))
        binary_row.addWidget(compact_pair("格式", self.binary_frame_dtype_combo))
        binary_row.addWidget(compact_pair("端序", self.binary_frame_endian_combo))
        binary_row.addStretch(1)

        frame_row = QHBoxLayout()
        frame_row.setSpacing(14)
        frame_row.addWidget(compact_pair("当前帧", self.frame_channel_label))
        frame_row.addWidget(compact_pair("颜色", self.frame_color_combo))
        frame_row.addWidget(self.frame_auto_axis_check)
        frame_row.addStretch(1)

        axis_row = QHBoxLayout()
        axis_row.setSpacing(14)
        axis_row.addWidget(compact_pair("X最小", self.frame_x_min_spin))
        axis_row.addWidget(compact_pair("X最大", self.frame_x_max_spin))
        axis_row.addWidget(compact_pair("Y最小", self.frame_y_min_spin))
        axis_row.addWidget(compact_pair("Y最大", self.frame_y_max_spin))
        axis_row.addStretch(1)

        controls.addLayout(binary_row)
        controls.addLayout(frame_row)
        controls.addLayout(axis_row)
        layout.addLayout(controls)

        self.frame_plot = pg.PlotWidget()
        self.frame_plot.showGrid(x=True, y=True, alpha=0.25)
        self.frame_plot.setLabel("bottom", "x")
        self.frame_plot.setLabel("left", "value")
        self.frame_plot.setMouseEnabled(x=True, y=True)
        self.frame_curve = self.frame_plot.plot(pen=pg.mkPen("#3b82f6", width=1.8))
        layout.addWidget(self.frame_plot, 1)
        return panel

    def build_c_demo_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        self.c_demo_edit = QPlainTextEdit()
        self.c_demo_edit.setReadOnly(True)
        self.c_demo_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        if C_DEMO_PATH.exists():
            self.c_demo_edit.setPlainText(C_DEMO_PATH.read_text(encoding="utf-8"))
        else:
            self.c_demo_edit.setPlainText("wave_protocol_demo.c not found")
        layout.addWidget(self.c_demo_edit, 1)
        return panel

    def build_right_panel(self) -> QWidget:
        tabs = QTabWidget()
        tabs.setMinimumWidth(260)
        tabs.addTab(self.build_serial_options_panel(), "串口参数")
        tabs.addTab(self.build_quick_commands_panel(), "快捷指令")
        return tabs

    def build_serial_options_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(10)

        serial_group = QGroupBox("通信参数")
        form = QFormLayout(serial_group)
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"])
        self.baud_combo.setEditable(True)
        self.data_bits_combo = QComboBox()
        self.data_bits_combo.addItems(["5", "6", "7", "8"])
        self.stop_bits_combo = QComboBox()
        self.stop_bits_combo.addItems(["1", "1.5", "2"])
        self.parity_combo = QComboBox()
        self.parity_combo.addItems(["None", "Odd", "Even", "Mark", "Space"])
        self.flow_combo = QComboBox()
        self.flow_combo.addItems(["None", "RTS/CTS", "XON/XOFF"])
        form.addRow("波特率", self.baud_combo)
        form.addRow("数据位", self.data_bits_combo)
        form.addRow("停止位", self.stop_bits_combo)
        form.addRow("校验位", self.parity_combo)
        form.addRow("流控制", self.flow_combo)

        option_group = QGroupBox("接收与控制")
        option_layout = QFormLayout(option_group)
        self.packet_group_check = QCheckBox("启用分包")
        self.packet_group_check.toggled.connect(self.on_packet_grouping_changed)
        self.packet_timeout_spin = QSpinBox()
        self.packet_timeout_spin.setRange(0, 5000)
        self.packet_timeout_spin.setSuffix(" ms")
        self.max_lines_spin = QSpinBox()
        self.max_lines_spin.setRange(200, 200000)
        self.max_lines_spin.setSingleStep(500)
        self.max_lines_spin.valueChanged.connect(self.on_max_lines_changed)
        self.rts_check = QCheckBox("RTS")
        self.dtr_check = QCheckBox("DTR")
        self.rts_check.toggled.connect(self.on_rts_changed)
        self.dtr_check.toggled.connect(self.on_dtr_changed)
        line_layout = QHBoxLayout()
        line_layout.addWidget(self.rts_check)
        line_layout.addWidget(self.dtr_check)
        line_layout.addStretch(1)
        packet_layout = QHBoxLayout()
        packet_layout.addWidget(self.packet_group_check)
        packet_layout.addWidget(self.packet_timeout_spin)
        packet_layout.addStretch(1)
        option_layout.addRow("分包", packet_layout)
        option_layout.addRow("最大行数", self.max_lines_spin)
        option_layout.addRow("控制线", line_layout)

        layout.addWidget(serial_group)
        layout.addWidget(option_group)
        layout.addStretch(1)
        return panel

    def build_quick_commands_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(6)

        group_row = QHBoxLayout()
        self.command_group_combo = QComboBox()
        self.command_group_combo.currentTextChanged.connect(self.reload_command_table)
        add_group_btn = QToolButton()
        add_group_btn.setText("+组")
        rename_group_btn = QToolButton()
        rename_group_btn.setText("改名")
        del_group_btn = QToolButton()
        del_group_btn.setText("-组")
        add_group_btn.clicked.connect(self.add_group)
        rename_group_btn.clicked.connect(self.rename_group)
        del_group_btn.clicked.connect(self.delete_group)
        group_row.addWidget(QLabel("分组"))
        group_row.addWidget(self.command_group_combo, 1)
        group_row.addWidget(add_group_btn)
        group_row.addWidget(rename_group_btn)
        group_row.addWidget(del_group_btn)
        layout.addLayout(group_row)

        self.command_table = QTableWidget(0, 4)
        self.command_table.setHorizontalHeaderLabels(["名称", "内容", "HEX", "CRLF"])
        self.command_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.command_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.command_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.command_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.command_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.command_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.command_table.doubleClicked.connect(self.edit_command)
        layout.addWidget(self.command_table, 1)

        buttons = QGridLayout()
        send_btn = QPushButton("发送")
        add_btn = QPushButton("新增")
        edit_btn = QPushButton("编辑")
        delete_btn = QPushButton("删除")
        send_btn.clicked.connect(self.send_selected_command)
        add_btn.clicked.connect(self.add_command)
        edit_btn.clicked.connect(self.edit_command)
        delete_btn.clicked.connect(self.delete_command)
        buttons.addWidget(send_btn, 0, 0)
        buttons.addWidget(add_btn, 0, 1)
        buttons.addWidget(edit_btn, 1, 0)
        buttons.addWidget(delete_btn, 1, 1)
        layout.addLayout(buttons)

        self.reload_command_groups()
        return panel

    def build_send_panel(self) -> QWidget:
        tabs = QTabWidget()
        tabs.setObjectName("PanelSurface")
        tabs.setMaximumHeight(220)
        tabs.addTab(self.build_single_send_tab(), "单条发送")
        tabs.addTab(self.build_timer_send_tab(), "定时发送")
        return tabs

    def build_single_send_tab(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)

        self.send_edit = QTextEdit()
        self.send_edit.setPlaceholderText("输入要发送的内容")
        layout.addWidget(self.send_edit, 1)

        row = QHBoxLayout()
        self.send_hex_check = QCheckBox("HEX发送")
        self.send_crlf_check = QCheckBox("追加CRLF")
        self.send_clear_after_check = QCheckBox("发送后清空")
        send_btn = QPushButton("发送")
        send_btn.setObjectName("PrimaryButton")
        clear_btn = QPushButton("清空发送")
        send_btn.clicked.connect(self.send_normal_content)
        clear_btn.clicked.connect(self.send_edit.clear)
        row.addWidget(self.send_hex_check)
        row.addWidget(self.send_crlf_check)
        row.addWidget(self.send_clear_after_check)
        row.addStretch(1)
        row.addWidget(clear_btn)
        row.addWidget(send_btn)
        layout.addLayout(row)
        return panel

    def build_timer_send_tab(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)

        self.timer_send_edit = QTextEdit()
        self.timer_send_edit.setPlaceholderText("这里是独立的定时发送内容，不影响单条发送输入框")
        layout.addWidget(self.timer_send_edit, 1)

        row = QHBoxLayout()
        self.timer_hex_check = QCheckBox("HEX发送")
        self.timer_crlf_check = QCheckBox("追加CRLF")
        self.timer_interval_spin = QSpinBox()
        self.timer_interval_spin.setRange(10, 24 * 60 * 60 * 1000)
        self.timer_interval_spin.setSingleStep(100)
        self.timer_interval_spin.setSuffix(" ms")
        self.timer_start_btn = QPushButton("开始定时")
        self.timer_start_btn.setObjectName("PrimaryButton")
        self.timer_stop_btn = QPushButton("停止定时")
        self.timer_start_btn.clicked.connect(self.start_timed_send)
        self.timer_stop_btn.clicked.connect(self.stop_timed_send)
        row.addWidget(self.timer_hex_check)
        row.addWidget(self.timer_crlf_check)
        row.addWidget(QLabel("周期"))
        row.addWidget(self.timer_interval_spin)
        row.addStretch(1)
        row.addWidget(self.timer_stop_btn)
        row.addWidget(self.timer_start_btn)
        layout.addLayout(row)
        return panel

    def build_status_bar(self) -> None:
        bar = QStatusBar()
        self.setStatusBar(bar)
        self.status_label = QLabel("未打开")
        self.tx_label = QLabel("S:0")
        self.rx_label = QLabel("R:0")
        self.line_label = QLabel("CTS=0 DSR=0 DCD=0")
        self.time_label = QLabel("")
        bar.addWidget(self.status_label, 1)
        bar.addPermanentWidget(self.tx_label)
        bar.addPermanentWidget(self.rx_label)
        bar.addPermanentWidget(self.line_label)
        bar.addPermanentWidget(self.time_label)

    def restore_config(self) -> None:
        cfg = DEFAULT_CONFIG | self.config
        self.config = cfg
        set_combo_text(self.baud_combo, str(cfg["baudrate"]))
        set_combo_text(self.data_bits_combo, str(cfg["data_bits"]))
        set_combo_text(self.stop_bits_combo, str(cfg["stop_bits"]))
        set_combo_text(self.parity_combo, str(cfg["parity"]))
        set_combo_text(self.flow_combo, str(cfg["flow_control"]))
        set_combo_text(self.encoding_combo, str(cfg["encoding"]))
        set_combo_text(self.display_combo, str(cfg["display_mode"]))
        self.timestamp_check.setChecked(bool(cfg["timestamp"]))
        self.auto_scroll_check.setChecked(bool(cfg["auto_scroll"]))
        self.send_hex_check.setChecked(bool(cfg["send_hex"]))
        self.send_crlf_check.setChecked(bool(cfg["send_crlf"]))
        self.send_clear_after_check.setChecked(bool(cfg["send_clear_after"]))
        self.timer_hex_check.setChecked(bool(cfg["timer_hex"]))
        self.timer_crlf_check.setChecked(bool(cfg["timer_crlf"]))
        self.timer_interval_spin.setValue(int(cfg["timer_interval"]))
        self.max_lines_spin.setValue(int(cfg["max_lines"]))
        self.receive_edit.document().setMaximumBlockCount(int(cfg["max_lines"]))
        self.packet_group_check.setChecked(bool(cfg["packet_grouping"]))
        self.packet_timeout_spin.setValue(int(cfg["packet_timeout_ms"]))
        self.packet_timeout_spin.setEnabled(self.packet_group_check.isChecked())
        self.rts_check.setChecked(bool(cfg["rts"]))
        self.dtr_check.setChecked(bool(cfg["dtr"]))
        self.theme_combo.setCurrentText("深色" if cfg["theme"] == "dark" else "浅色")
        self.on_display_mode_changed(self.display_combo.currentText())

    def collect_config(self) -> dict[str, Any]:
        return {
            "theme": "dark" if self.theme_combo.currentText() == "深色" else "light",
            "baudrate": int(self.baud_combo.currentText() or 115200),
            "data_bits": int(self.data_bits_combo.currentText()),
            "stop_bits": self.stop_bits_combo.currentText(),
            "parity": self.parity_combo.currentText(),
            "flow_control": self.flow_combo.currentText(),
            "encoding": self.encoding_combo.currentText(),
            "display_mode": self.display_combo.currentText(),
            "timestamp": self.timestamp_check.isChecked(),
            "auto_scroll": self.auto_scroll_check.isChecked(),
            "send_hex": self.send_hex_check.isChecked(),
            "send_crlf": self.send_crlf_check.isChecked(),
            "send_clear_after": self.send_clear_after_check.isChecked(),
            "timer_hex": self.timer_hex_check.isChecked(),
            "timer_crlf": self.timer_crlf_check.isChecked(),
            "timer_interval": self.timer_interval_spin.value(),
            "max_lines": self.max_lines_spin.value(),
            "packet_grouping": self.packet_group_check.isChecked(),
            "packet_timeout_ms": self.packet_timeout_spin.value(),
            "rts": self.rts_check.isChecked(),
            "dtr": self.dtr_check.isChecked(),
        }

    def on_max_lines_changed(self, value: int) -> None:
        self.receive_edit.document().setMaximumBlockCount(value)

    def on_packet_grouping_changed(self, enabled: bool) -> None:
        self.packet_timeout_spin.setEnabled(enabled)
        if not enabled:
            self.rx_flush_timer.stop()
            self.flush_receive_buffer()

    def on_display_mode_changed(self, mode: str) -> None:
        if hasattr(self, "receive_edit"):
            if mode == "Text":
                self.receive_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            else:
                self.receive_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)

    def on_binary_frame_config_changed(self, *_args: Any) -> None:
        self.binary_frame_parser.reset()
        self.wave_rx_queue.clear()

    def refresh_ports(self) -> None:
        try:
            ports = [(port.device, port.description) for port in list_ports.comports()]
        except Exception:
            ports = []
        self.apply_ports(ports)

    def start_port_scanner(self) -> None:
        self.port_scanner = PortScanner(self)
        self.port_scanner.ports_changed.connect(self.on_ports_changed)
        self.port_scanner.start()
        self.refresh_ports()

    def on_ports_changed(self, ports: list[tuple[str, str]]) -> None:
        if self.is_serial_open() or self.port_combo.view().isVisible():
            self.pending_ports = ports
            return
        self.apply_ports(ports)

    def apply_ports(self, ports: list[tuple[str, str]]) -> None:
        current = self.port_combo.currentData() or self.port_combo.currentText()
        self.port_combo.blockSignals(True)
        self.port_combo.clear()
        for device, description in ports:
            label = f"{device}: {description}"
            self.port_combo.addItem(label, device)
        if self.port_combo.count() == 0:
            self.port_combo.addItem("未发现串口", "")
        else:
            idx = self.port_combo.findData(current)
            if idx >= 0:
                self.port_combo.setCurrentIndex(idx)
        self.port_combo.blockSignals(False)

    def toggle_serial(self) -> None:
        if self.worker and self.worker.isRunning():
            self.close_serial()
        else:
            self.open_serial()

    def open_serial(self) -> None:
        port = self.port_combo.currentData()
        if not port:
            QMessageBox.warning(self, "提示", "没有可用串口")
            return
        try:
            settings = SerialSettings(
                port=str(port),
                baudrate=int(self.baud_combo.currentText()),
                bytesize=int(self.data_bits_combo.currentText()),
                stopbits=float(self.stop_bits_combo.currentText()),
                parity=parity_value(self.parity_combo.currentText()),
                flow_control=self.flow_combo.currentText(),
                rts=self.rts_check.isChecked(),
                dtr=self.dtr_check.isChecked(),
            )
        except ValueError:
            QMessageBox.warning(self, "提示", "波特率必须是数字")
            return

        self.worker = SerialWorker(settings, self)
        self.worker.data_received.connect(self.on_data_received)
        self.worker.opened.connect(lambda: self.update_connection_state(True))
        self.worker.closed.connect(lambda: self.update_connection_state(False))
        self.worker.error.connect(self.show_error)
        self.worker.lines_changed.connect(self.on_lines_changed)
        self.worker.start()

    def close_serial(self) -> None:
        self.stop_timed_send()
        self.flush_receive_buffer()
        self.flush_receive_display()
        self.process_wave_queue()
        if self.worker:
            self.worker.stop()
            self.worker.wait(1200)
        self.worker = None
        self.update_connection_state(False)

    def update_connection_state(self, opened: bool) -> None:
        self.open_btn.setText("关闭串口" if opened else "打开串口")
        self.status_label.setText("已打开" if opened else "未打开")
        for widget in [
            self.port_combo,
            self.baud_combo,
            self.data_bits_combo,
            self.stop_bits_combo,
            self.parity_combo,
            self.flow_combo,
        ]:
            widget.setEnabled(not opened)
        if not opened and self.pending_ports:
            ports = self.pending_ports
            self.pending_ports = []
            self.apply_ports(ports)

    def on_data_received(self, data: bytes) -> None:
        self.rx_count += len(data)
        self.rx_label.setText(f"R:{self.rx_count}")
        self.queue_wave_data(data)
        if not self.packet_group_check.isChecked():
            self.queue_receive_display(data)
            return
        timeout_ms = self.packet_timeout_spin.value()
        if timeout_ms <= 0:
            self.queue_receive_display(data)
            return
        self.rx_buffer.extend(data)
        if len(self.rx_buffer) >= 4096:
            self.rx_flush_timer.stop()
            self.flush_receive_buffer()
            return
        self.rx_flush_timer.start(timeout_ms)

    def queue_wave_data(self, data: bytes) -> None:
        self.wave_rx_queue.extend(data)
        max_queue = 256 * 1024
        if len(self.wave_rx_queue) > max_queue:
            del self.wave_rx_queue[: len(self.wave_rx_queue) - max_queue]

    def queue_receive_display(self, data: bytes) -> None:
        self.receive_display_queue.extend(data)
        max_queue = 1024 * 1024
        if len(self.receive_display_queue) > max_queue:
            del self.receive_display_queue[: len(self.receive_display_queue) - max_queue]

    def process_wave_queue(self) -> None:
        if not self.wave_rx_queue:
            return
        if len(self.wave_rx_queue) > WAVE_QUEUE_CHUNK:
            data = bytes(self.wave_rx_queue[:WAVE_QUEUE_CHUNK])
            del self.wave_rx_queue[:WAVE_QUEUE_CHUNK]
        else:
            data = bytes(self.wave_rx_queue)
            self.wave_rx_queue.clear()
        self.feed_wave_data(data)

    def feed_wave_data(self, data: bytes) -> None:
        if hasattr(self, "binary_frame_bytes_spin"):
            frames = self.binary_frame_parser.feed(
                data,
                self.binary_frame_bytes_spin.value(),
                self.binary_frame_dtype_combo.currentText(),
                self.binary_frame_endian_combo.currentText(),
            )
            if frames:
                values = frames[-1]
                self.wave_buffer.set_frame(0, 0.0, 1.0, values.astype(np.float32).tolist())
                self.frame_dirty = True

        if not looks_like_text_wave_data(data):
            return

        samples, frames = self.wave_parser.feed(data)
        for values in samples:
            self.wave_buffer.append_sample(values)
            self.wave_dirty = True
        for channel, x0, dx, values in frames:
            self.wave_buffer.set_frame(channel, x0, dx, values)
            self.frame_dirty = True

    def update_wave_plots(self) -> None:
        self.process_wave_queue()
        current = self.main_tabs.currentWidget()
        if current is not self.rolling_panel and current is not self.frame_panel:
            return
        now = time.monotonic()
        if now - self.last_wave_paint < WAVE_REFRESH_MS / 1000.0:
            return
        self.last_wave_paint = now
        update_axis = now - self.last_auto_axis >= WAVE_AUTO_AXIS_INTERVAL
        if update_axis:
            self.last_auto_axis = now
        if current is self.rolling_panel:
            self.render_rolling_wave(update_axis)
        else:
            self.render_frame_wave(update_axis)

    def on_main_tab_changed(self, _index: int) -> None:
        if self.main_tabs.currentWidget() in (self.rolling_panel, self.frame_panel):
            self.last_wave_paint = 0.0
            self.last_auto_axis = 0.0

    def render_rolling_wave(self, update_axis: bool) -> None:
        if not self.wave_dirty:
            return
        buckets = max(200, self.rolling_plot.width() // 2)
        x, y = self.wave_buffer.rolling_pixels(self.wave_points_spin.value(), buckets)
        visible = [
            ch
            for ch in range(len(self.rolling_curves))
            if self.wave_channel_checks[ch].isChecked() and y.shape[1] > 0
        ]
        for ch, curve in enumerate(self.rolling_curves):
            if ch in visible:
                curve.setData(x, y[ch], skipFiniteCheck=True)
            else:
                curve.clear()
        if self.wave_auto_y_check.isChecked():
            if update_axis and visible:
                values = np.concatenate([y[ch] for ch in visible])
                finite = values[np.isfinite(values)]
                if finite.size:
                    lo = float(finite.min())
                    hi = float(finite.max())
                    pad = max(1.0, (hi - lo) * 0.05)
                    self.rolling_plot.setYRange(lo - pad, hi + pad, padding=0)
        else:
            self.rolling_plot.setYRange(self.wave_y_min_spin.value(), self.wave_y_max_spin.value(), padding=0)
        if x.size:
            span = (float(x[0]), float(x[-1]))
            if span != self._rolling_x_span:
                self._rolling_x_span = span
                self.rolling_plot.setXRange(span[0], span[1], padding=0)
        self.wave_dirty = False

    def render_frame_wave(self, update_axis: bool) -> None:
        if not self.frame_dirty:
            return
        self.frame_channel_label.setText(f"CH{self.wave_buffer.frame_channel}")
        x = self.wave_buffer.frame_x
        y = self.wave_buffer.frame_y
        if x.size and y.size:
            buckets = max(200, self.frame_plot.width() // 2)
            x, y = downsample_minmax(x, y, buckets)
        self.frame_curve.setData(x, y, skipFiniteCheck=True)
        if self.frame_auto_axis_check.isChecked():
            if update_axis and x.size and y.size:
                finite = y[np.isfinite(y)]
                if finite.size:
                    lo = float(finite.min())
                    hi = float(finite.max())
                    pad = max(1.0, (hi - lo) * 0.05)
                    self.frame_plot.setXRange(float(x[0]), float(x[-1]), padding=0)
                    self.frame_plot.setYRange(lo - pad, hi + pad, padding=0)
        else:
            self.frame_plot.setXRange(self.frame_x_min_spin.value(), self.frame_x_max_spin.value(), padding=0)
            self.frame_plot.setYRange(self.frame_y_min_spin.value(), self.frame_y_max_spin.value(), padding=0)
        self.frame_dirty = False

    def update_wave_pens(self) -> None:
        if hasattr(self, "rolling_curves"):
            for ch, curve in enumerate(self.rolling_curves):
                color = self.wave_color_combos[ch].currentData()
                curve.setPen(pg.mkPen(color, width=1.6))
                curve.setVisible(self.wave_channel_checks[ch].isChecked())
        if hasattr(self, "frame_curve"):
            self.frame_curve.setPen(pg.mkPen(self.frame_color_combo.currentData(), width=1.8))

    def flush_receive_buffer(self) -> None:
        if not self.rx_buffer:
            return
        data = bytes(self.rx_buffer)
        self.rx_buffer.clear()
        self.queue_receive_display(data)

    def flush_receive_display(self) -> None:
        if not self.receive_display_queue:
            return
        mode = self.display_combo.currentText()
        base = 8192 if mode == "HEX" else 4096
        chunk_size = min(max(base, len(self.receive_display_queue) // 4), 32 * 1024)
        data = bytes(self.receive_display_queue[:chunk_size])
        del self.receive_display_queue[:chunk_size]
        self.append_receive(data)

    def append_receive(self, data: bytes) -> None:
        mode = self.display_combo.currentText()
        if mode == "Text" and not self.packet_group_check.isChecked():
            self.insert_receive_text(self.format_received_data(data), self.timestamp_check.isChecked())
        else:
            text = self.format_received_data(data)
            if self.timestamp_check.isChecked():
                prefix = QDateTime.currentDateTime().toString("[HH:mm:ss.zzz] ")
                text = prefix + text
            self.receive_edit.appendPlainText(text)
            self.receive_inline_has_text = bool(text)
        if self.auto_scroll_check.isChecked():
            bar = self.receive_edit.verticalScrollBar()
            bar.setValue(bar.maximum())

    def insert_receive_text(self, text: str, timestamp: bool = False) -> None:
        cursor = self.receive_edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        if timestamp:
            out: list[str] = []
            for char in text:
                if self.receive_text_line_start and char not in "\r\n":
                    out.append(QDateTime.currentDateTime().toString("[HH:mm:ss.zzz] "))
                    self.receive_text_line_start = False
                out.append(char)
                if char == "\n":
                    self.receive_text_line_start = True
                elif char not in "\r":
                    self.receive_text_line_start = False
            cursor.insertText("".join(out))
        else:
            cursor.insertText(text)
            if text:
                self.receive_text_line_start = text.endswith("\n")
        self.receive_edit.setTextCursor(cursor)

    def format_received_data(self, data: bytes) -> str:
        mode = self.display_combo.currentText()
        if mode == "HEX":
            return bytes_to_hex(data)
        if mode == "HEX + Text":
            return f"{bytes_to_hex(data)}    |    {decode_bytes(data, self.encoding_combo.currentText())}"
        return decode_bytes(data, self.encoding_combo.currentText())

    def clear_receive(self) -> None:
        self.rx_flush_timer.stop()
        self.rx_buffer.clear()
        self.receive_display_queue.clear()
        self.wave_rx_queue.clear()
        self.receive_edit.clear()
        self.receive_inline_has_text = False
        self.receive_text_line_start = True
        self.receive_line_count = 0
        self.rx_count = 0
        self.rx_label.setText("R:0")

    def save_receive(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "保存接收窗口", str(APP_DIR / "receive_log.txt"), "Text (*.txt);;All (*.*)")
        if filename:
            Path(filename).write_text(self.receive_edit.toPlainText(), encoding="utf-8")

    def send_normal_content(self) -> None:
        text = self.send_edit.toPlainText()
        ok = self.send_payload(text, self.send_hex_check.isChecked(), self.send_crlf_check.isChecked())
        if ok and self.send_clear_after_check.isChecked():
            self.send_edit.clear()

    def start_timed_send(self) -> None:
        if not self.is_serial_open():
            QMessageBox.warning(self, "提示", "请先打开串口")
            return
        if not self.timer_send_edit.toPlainText():
            QMessageBox.warning(self, "提示", "定时发送内容为空")
            return
        self.send_timer.start(self.timer_interval_spin.value())
        self.timer_start_btn.setEnabled(False)
        self.timer_stop_btn.setEnabled(True)
        self.send_timer_content()

    def stop_timed_send(self) -> None:
        self.send_timer.stop()
        if hasattr(self, "timer_start_btn"):
            self.timer_start_btn.setEnabled(True)
            self.timer_stop_btn.setEnabled(True)

    def send_timer_content(self) -> None:
        self.send_payload(
            self.timer_send_edit.toPlainText(),
            self.timer_hex_check.isChecked(),
            self.timer_crlf_check.isChecked(),
            show_error=False,
        )

    def send_selected_command(self) -> None:
        row = self.command_table.currentRow()
        if row < 0:
            return
        group = self.command_group_combo.currentText()
        command = self.commands[group][row]
        self.send_payload(str(command.get("content", "")), bool(command.get("hex", False)), bool(command.get("crlf", False)))

    def send_payload(self, text: str, is_hex: bool, append_crlf: bool, show_error: bool = True) -> bool:
        if not self.is_serial_open():
            if show_error:
                QMessageBox.warning(self, "提示", "请先打开串口")
            return False
        try:
            data = parse_hex(text) if is_hex else text.encode(resolve_encoding(self.encoding_combo.currentText()), errors="replace")
            if append_crlf:
                data += b"\r\n"
        except ValueError as exc:
            if show_error:
                QMessageBox.warning(self, "HEX格式错误", str(exc))
            return False
        if not data:
            return False
        assert self.worker is not None
        self.worker.write(data)
        self.tx_count += len(data)
        self.tx_label.setText(f"S:{self.tx_count}")
        return True

    def reload_command_groups(self) -> None:
        self.command_group_combo.blockSignals(True)
        self.command_group_combo.clear()
        self.command_group_combo.addItems(list(self.commands.keys()))
        self.command_group_combo.blockSignals(False)
        self.reload_command_table()

    def reload_command_table(self, *_args: Any) -> None:
        group = self.command_group_combo.currentText()
        rows = self.commands.get(group, [])
        self.command_table.setRowCount(len(rows))
        for row, command in enumerate(rows):
            values = [
                str(command.get("name", "")),
                str(command.get("content", "")).replace("\n", "\\n"),
                "是" if command.get("hex", False) else "否",
                "是" if command.get("crlf", False) else "否",
            ]
            for col, value in enumerate(values):
                self.command_table.setItem(row, col, QTableWidgetItem(value))

    def add_group(self) -> None:
        name, ok = simple_text_dialog(self, "新增分组", "分组名称")
        if ok and name:
            if name in self.commands:
                QMessageBox.warning(self, "提示", "分组已存在")
                return
            self.commands[name] = []
            self.reload_command_groups()
            self.command_group_combo.setCurrentText(name)

    def rename_group(self) -> None:
        old = self.command_group_combo.currentText()
        if not old:
            return
        name, ok = simple_text_dialog(self, "分组改名", "分组名称", old)
        if ok and name and name != old:
            if name in self.commands:
                QMessageBox.warning(self, "提示", "分组已存在")
                return
            self.commands[name] = self.commands.pop(old)
            self.reload_command_groups()
            self.command_group_combo.setCurrentText(name)

    def delete_group(self) -> None:
        group = self.command_group_combo.currentText()
        if len(self.commands) <= 1:
            QMessageBox.warning(self, "提示", "至少保留一个分组")
            return
        if QMessageBox.question(self, "删除分组", f"确认删除分组 {group} ?") == QMessageBox.StandardButton.Yes:
            self.commands.pop(group, None)
            self.reload_command_groups()

    def add_command(self) -> None:
        group = self.command_group_combo.currentText()
        dialog = CommandDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.commands.setdefault(group, []).append(dialog.command())
            self.reload_command_table()

    def edit_command(self, *_args: Any) -> None:
        row = self.command_table.currentRow()
        group = self.command_group_combo.currentText()
        if row < 0 or group not in self.commands:
            return
        dialog = CommandDialog(self, self.commands[group][row])
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.commands[group][row] = dialog.command()
            self.reload_command_table()

    def delete_command(self) -> None:
        row = self.command_table.currentRow()
        group = self.command_group_combo.currentText()
        if row < 0 or group not in self.commands:
            return
        self.commands[group].pop(row)
        self.reload_command_table()

    def export_commands(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "导出快捷指令", str(APP_DIR / "quick_commands_export.json"), "JSON (*.json)")
        if filename:
            Path(filename).write_text(json.dumps(self.commands, ensure_ascii=False, indent=2), encoding="utf-8")

    def import_commands(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "导入快捷指令", str(APP_DIR), "JSON (*.json)")
        if not filename:
            return
        try:
            data = json.loads(Path(filename).read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("文件格式不是分组字典")
            self.commands = normalize_commands(data)
            self.reload_command_groups()
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", str(exc))

    def on_rts_changed(self, value: bool) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.set_rts(value)

    def on_dtr_changed(self, value: bool) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.set_dtr(value)

    def on_lines_changed(self, cts: bool, dsr: bool, dcd: bool) -> None:
        self.line_label.setText(f"CTS={int(cts)} DSR={int(dsr)} DCD={int(dcd)}")

    def on_theme_changed(self, value: str) -> None:
        self.apply_theme("dark" if value == "深色" else "light")

    def apply_theme(self, theme: str) -> None:
        QApplication.instance().setStyleSheet(DARK_QSS if theme == "dark" else LIGHT_QSS)
        self.apply_plot_theme(theme)

    def apply_plot_theme(self, theme: str) -> None:
        if theme == "dark":
            bg = "#111827"
            fg = "#e5e7eb"
        else:
            bg = "#ffffff"
            fg = "#1f2933"
        for plot_name in ("rolling_plot", "frame_plot"):
            if not hasattr(self, plot_name):
                continue
            plot = getattr(self, plot_name)
            plot.setBackground(bg)
            plot.getAxis("bottom").setPen(fg)
            plot.getAxis("left").setPen(fg)
            plot.getAxis("bottom").setTextPen(fg)
            plot.getAxis("left").setTextPen(fg)

    def update_clock(self) -> None:
        self.time_label.setText("当前时间 " + QDateTime.currentDateTime().toString("HH:mm:ss"))

    def is_serial_open(self) -> bool:
        return bool(self.worker and self.worker.isRunning())

    def show_error(self, message: str) -> None:
        self.status_label.setText(message)
        QMessageBox.warning(self, "串口错误", message)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.config = self.collect_config()
        save_json(CONFIG_PATH, self.config)
        save_json(COMMANDS_PATH, self.commands)
        self.close_serial()
        if self.port_scanner:
            self.port_scanner.stop()
            self.port_scanner.wait(1200)
        event.accept()


def prepare_user_config() -> None:
    """Create ~/.hcom and seed it from config files next to the app, once."""
    try:
        USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    for target, legacy in (
        (CONFIG_PATH, LEGACY_CONFIG_PATH),
        (COMMANDS_PATH, LEGACY_COMMANDS_PATH),
    ):
        if target.exists() or not legacy.exists():
            continue
        try:
            target.write_text(legacy.read_text(encoding="utf-8"), encoding="utf-8")
        except OSError:
            pass


def load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(default, ensure_ascii=False))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if path == COMMANDS_PATH:
                return normalize_commands(data)
            return default | data
    except Exception:
        pass
    return json.loads(json.dumps(default, ensure_ascii=False))


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_commands(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    normalized: dict[str, list[dict[str, Any]]] = {}
    for group, commands in data.items():
        if not isinstance(commands, list):
            continue
        rows: list[dict[str, Any]] = []
        for item in commands:
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "name": str(item.get("name", "未命名")),
                    "content": str(item.get("content", "")),
                    "hex": bool(item.get("hex", False)),
                    "crlf": bool(item.get("crlf", False)),
                }
            )
        normalized[str(group)] = rows
    return normalized or json.loads(json.dumps(DEFAULT_COMMANDS, ensure_ascii=False))


def set_combo_text(combo: QComboBox, text: str) -> None:
    idx = combo.findText(text)
    if idx >= 0:
        combo.setCurrentIndex(idx)
    elif combo.isEditable():
        combo.setCurrentText(text)


def make_double_spin(minimum: float, maximum: float, value: float, step: float) -> QDoubleSpinBox:
    spin = QDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setDecimals(3)
    spin.setSingleStep(step)
    spin.setValue(value)
    spin.setMaximumWidth(100)
    return spin


def color_combo_box(default: str) -> QComboBox:
    combo = QComboBox()
    combo.setFixedWidth(48)
    combo.setIconSize(QSize(30, 16))
    for color in WAVE_COLORS:
        pixmap = QPixmap(28, 14)
        pixmap.fill(QColor(color))
        combo.addItem(QIcon(pixmap), "", color)
    index = combo.findData(default)
    if index >= 0:
        combo.setCurrentIndex(index)
    return combo


def compact_pair(label_text: str, widget: QWidget) -> QWidget:
    box = QWidget()
    box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    label = QLabel(label_text)
    label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    layout.addWidget(label)
    layout.addWidget(widget)
    return box


def decode_binary_payload(payload: bytes, dtype_name: str, endian: str) -> np.ndarray:
    dtype_map = {
        "u8": "u1",
        "s8": "i1",
        "u16": "u2",
        "s16": "i2",
        "u32": "u4",
        "s32": "i4",
    }
    base = dtype_map.get(dtype_name, "u1")
    width = int(base[-1])
    usable = len(payload) - (len(payload) % width)
    if usable <= 0:
        return np.array([], dtype=np.float32)
    if width == 1:
        dtype = np.dtype(base)
    else:
        dtype = np.dtype(("<" if endian == "Little" else ">") + base)
    return np.frombuffer(payload[:usable], dtype=dtype).astype(np.float32, copy=False)


def looks_like_text_wave_data(data: bytes) -> bool:
    return b"S," in data or b"F," in data or data.startswith((b"S", b"F"))


def parity_value(name: str) -> str:
    return {
        "None": serial.PARITY_NONE,
        "Odd": serial.PARITY_ODD,
        "Even": serial.PARITY_EVEN,
        "Mark": serial.PARITY_MARK,
        "Space": serial.PARITY_SPACE,
    }.get(name, serial.PARITY_NONE)


def resolve_encoding(name: str) -> str:
    if name == "UTF-8":
        return "utf-8"
    if name == "ASCII":
        return "ascii"
    return "gbk"


def decode_bytes(data: bytes, encoding_name: str) -> str:
    if encoding_name == "原始字节":
        return repr(data)
    return data.decode(resolve_encoding(encoding_name), errors="replace")


def bytes_to_hex(data: bytes) -> str:
    return " ".join(f"{byte:02X}" for byte in data)


def parse_hex(text: str) -> bytes:
    compact = re.sub(r"[\s,;:]+", "", text)
    if not compact:
        return b""
    if len(compact) % 2:
        raise ValueError("HEX 字符数量必须是偶数")
    if re.search(r"[^0-9a-fA-F]", compact):
        raise ValueError("HEX 内容只能包含 0-9 A-F")
    return bytes.fromhex(compact)


def simple_text_dialog(parent: QWidget, title: str, label: str, default: str = "") -> tuple[str, bool]:
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    edit = QLineEdit(default)
    form = QFormLayout()
    form.addRow(label, edit)
    ok_btn = QPushButton("确定")
    cancel_btn = QPushButton("取消")
    ok_btn.clicked.connect(dialog.accept)
    cancel_btn.clicked.connect(dialog.reject)
    buttons = QHBoxLayout()
    buttons.addStretch(1)
    buttons.addWidget(ok_btn)
    buttons.addWidget(cancel_btn)
    layout = QVBoxLayout(dialog)
    layout.addLayout(form)
    layout.addLayout(buttons)
    ok = dialog.exec() == QDialog.DialogCode.Accepted
    return edit.text().strip(), ok


def main() -> int:
    pg.setConfigOptions(antialias=False)
    app = QApplication(sys.argv)
    app.setApplicationName("串口助手")
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    app.setFont(QFont("Arial", 10, QFont.Weight.DemiBold))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
