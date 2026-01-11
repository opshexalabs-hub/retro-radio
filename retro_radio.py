import sys
import csv
import json
import time
import random
import platform
import shutil
import subprocess
from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QPushButton,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QSlider,
    QMessageBox,
)
from PyQt5.QtCore import Qt, QTimer, QRect
from PyQt5.QtGui import QFont, QFontInfo, QPainter, QColor

CSV_FILE = "streams.csv"
SETTINGS_FILE = "settings.json"
DEFAULT_META_DEBOUNCE_SEC = 3.0


# -----------------------------
# Utilities
# -----------------------------
def mono_font(size=13, weight=QFont.DemiBold):
    for name in ("JetBrains Mono", "Menlo", "SF Mono", "Courier New"):
        f = QFont(name, size, weight)
        if QFontInfo(f).family() == name:
            return f
    return QFont(size=size, weight=weight)


def check_vlc_and_libvlc():
    system = platform.system()

    # -----------------------------
    # macOS
    # -----------------------------
    if system == "Darwin":
        vlc_app = Path("/Applications/VLC.app")

        if not vlc_app.exists():
            QMessageBox.critical(
                None,
                "VLC Required",
                "VLC Media Player is required.\n\n"
                "Please install VLC from:\n"
                "https://www.videolan.org\n\n"
                "Make sure it is installed at:\n"
                "/Applications/VLC.app"
            )
            return False

        libvlc = vlc_app / "Contents/MacOS/lib/libvlc.dylib"
        if not libvlc.exists():
            QMessageBox.critical(
                None,
                "VLC Error",
                "VLC is installed, but its libraries could not be found.\n\n"
                "Please reinstall VLC."
            )
            return False

        # Architecture check
        try:
            info = subprocess.check_output(["file", str(libvlc)], text=True)
        except Exception:
            QMessageBox.critical(
                None,
                "VLC Error",
                "Unable to inspect VLC installation.\n\n"
                "Please reinstall VLC."
            )
            return False

        python_arch = platform.machine()

        if python_arch == "x86_64" and "arm64" in info:
            QMessageBox.critical(
                None,
                "VLC Architecture Mismatch",
                "You are running the Intel (x86_64) version of this app under Rosetta,\n"
                "but VLC installed on your system is Apple Silicon (arm64).\n\n"
                "Please choose ONE of the following:\n\n"
                "• Install the Intel (x86_64) version of VLC\n"
                "• OR install/run the Apple Silicon (arm64) version of this app"
            )
            return False

        if python_arch == "arm64" and "x86_64" in info:
            QMessageBox.critical(
                None,
                "VLC Architecture Mismatch",
                "You are running the Apple Silicon (arm64) version of this app,\n"
                "but VLC installed on your system is Intel (x86_64).\n\n"
                "Please choose ONE of the following:\n\n"
                "• Install the Apple Silicon (arm64) version of VLC\n"
                "• OR install/run the Intel (x86_64) version of this app"
            )
            return False

        try:
            import vlc  # noqa
        except Exception as e:
            QMessageBox.critical(
                None,
                "VLC Error",
                "VLC is installed but could not be loaded.\n\n"
                f"{e}\n\n"
                "If you have multiple VLC installations, keep only one at:\n"
                "/Applications/VLC.app"
            )
            return False

        return True

    # -----------------------------
    # Windows
    # -----------------------------
    if system == "Windows":
        if shutil.which("vlc"):
            return True

        QMessageBox.critical(
            None,
            "VLC Required",
            "VLC Media Player was not found.\n\n"
            "Please install it from:\n"
            "https://www.videolan.org"
        )
        return False

    # -----------------------------
    # Linux
    # -----------------------------
    if system == "Linux":
        if shutil.which("vlc"):
            return True

        QMessageBox.critical(
            None,
            "VLC Required",
            "VLC Media Player was not found.\n\n"
            "Install it using your package manager, for example:\n"
            "sudo apt install vlc"
        )
        return False

    QMessageBox.critical(
        None,
        "Unsupported Platform",
        f"{system} is not supported."
    )
    return False


# -----------------------------
# Neon Equalizer (visual only)
# -----------------------------
class NeonEqualizer(QWidget):
    def __init__(self, bars=28):
        super().__init__()
        self.bars = bars
        self.levels = [0.0] * bars
        self.volume = 0.8
        self.active = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_safe)
        self.timer.start(80)

        self.setFixedHeight(48)

    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, value / 100.0))

    def set_active(self, active):
        self.active = active

    def _tick_safe(self):
        try:
            if not self.active:
                self.levels = [l * 0.85 for l in self.levels]
            else:
                for i in range(self.bars):
                    target = random.uniform(0.25, 1.0) * self.volume
                    self.levels[i] += (target - self.levels[i]) * 0.4
            self.update()
        except Exception:
            pass

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()
        bar_w = rect.width() // self.bars

        on = QColor("#39ff14")
        off = QColor("#0b1f0b")

        for i, level in enumerate(self.levels):
            h = int(level * rect.height())
            r = QRect(i * bar_w + 2, rect.height() - h, bar_w - 4, h)
            painter.fillRect(r, on if h > 2 else off)


# -----------------------------
# Main Application
# -----------------------------
class RetroRadio(QMainWindow):
    def __init__(self):
        super().__init__()
        import vlc

        self.setWindowTitle("Retro Radio")
        self.setFixedSize(440, 360)

        self.streams = self.load_streams(CSV_FILE)
        if not self.streams:
            raise RuntimeError("No streams found")

        self.settings = self.load_settings()
        self.current_index = self.restore_last_station()

        self.vlc_instance = vlc.Instance(
            "--no-video",
            "--quiet",
            "--no-stats",
            "--no-osd",
        )
        self.player = self.vlc_instance.media_player_new()

        self.last_played = None
        self.now_playing = None
        self._pending_meta = None
        self._pending_since = 0.0
        self.playing = False

        self.init_ui()

        self.volume_slider.setValue(self.settings.get("volume", 80))
        self.eq.set_volume(self.volume_slider.value())

        self.meta_timer = QTimer(self)
        self.meta_timer.timeout.connect(self._update_metadata_safe)
        self.meta_timer.start(1500)

    # ---------- CSV ----------
    def load_streams(self, filename):
        streams = []
        with Path(filename).open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row.get("url"):
                    continue
                try:
                    debounce = float(row.get("debounce", DEFAULT_META_DEBOUNCE_SEC))
                except Exception:
                    debounce = DEFAULT_META_DEBOUNCE_SEC
                streams.append({
                    "name": row.get("name", row["url"]),
                    "url": row["url"],
                    "debounce": debounce,
                })
        return streams

    @property
    def meta_debounce(self):
        return self.streams[self.current_index]["debounce"]

    # ---------- Settings ----------
    def load_settings(self):
        if Path(SETTINGS_FILE).exists():
            try:
                return json.loads(Path(SETTINGS_FILE).read_text())
            except Exception:
                pass
        return {}

    def restore_last_station(self):
        last = self.settings.get("last_url")
        for i, s in enumerate(self.streams):
            if s["url"] == last:
                return i
        return 0

    def save_settings(self):
        Path(SETTINGS_FILE).write_text(json.dumps({
            "last_url": self.streams[self.current_index]["url"],
            "volume": self.volume_slider.value(),
        }, indent=2))

    # ---------- UI ----------
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout()
        layout.setSpacing(8)

        self.last_label = QLabel("")
        self.now_label = QLabel("Tuned to station")
        self.next_label = QLabel("")

        for lbl in (self.last_label, self.now_label, self.next_label):
            lbl.setAlignment(Qt.AlignCenter)

        self.last_label.setStyleSheet("color:#9aa4b2;font-size:10px;")
        self.now_label.setStyleSheet("color:#e6f1ff;font-size:15px;font-weight:600;")
        self.next_label.setStyleSheet("color:#9aa4b2;font-size:10px;")
        self.now_label.setFont(mono_font(13))

        layout.addWidget(self.last_label)
        layout.addWidget(self.now_label)
        layout.addWidget(self.next_label)

        self.eq = NeonEqualizer()
        layout.addWidget(self.eq)

        controls = QHBoxLayout()
        self.prev_btn = QPushButton("⏮")
        self.toggle_btn = QPushButton("▶")
        self.next_btn = QPushButton("⏭")
        self.mute_btn = QPushButton("🔇")

        for b in (self.prev_btn, self.toggle_btn, self.next_btn, self.mute_btn):
            b.setFixedSize(60, 42)
            controls.addWidget(b)

        self.prev_btn.clicked.connect(self.prev_stream)
        self.next_btn.clicked.connect(self.next_stream)
        self.toggle_btn.clicked.connect(self.toggle_playback)
        self.mute_btn.clicked.connect(self.toggle_mute)

        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.valueChanged.connect(self.set_volume)

        layout.addLayout(controls)
        layout.addWidget(self.volume_slider)

        central.setLayout(layout)
        central.setStyleSheet("background:#0b0f14;")

    # ---------- Playback ----------
    def toggle_playback(self):
        self.stop_stream() if self.playing else self.play_stream()

    def play_stream(self):
        self.reset_metadata()
        stream = self.streams[self.current_index]
        media = self.vlc_instance.media_new(stream["url"])
        self.player.set_media(media)
        self.player.play()
        self.set_volume(self.volume_slider.value())

        self.playing = True
        self.toggle_btn.setText("⏹")
        self.eq.set_active(True)

    def stop_stream(self):
        self.playing = False
        self.player.stop()
        self.toggle_btn.setText("▶")
        self.eq.set_active(False)
        self.reset_metadata()

    def next_stream(self):
        self.current_index = (self.current_index + 1) % len(self.streams)
        if self.playing:
            self.play_stream()

    def prev_stream(self):
        self.current_index = (self.current_index - 1) % len(self.streams)
        if self.playing:
            self.play_stream()

    def set_volume(self, value):
        self.player.audio_set_volume(value)
        self.eq.set_volume(value)

    def toggle_mute(self):
        muted = self.player.audio_get_mute()
        self.player.audio_set_mute(not muted)
        self.mute_btn.setText("🔊" if not muted else "🔇")

    # ---------- Metadata ----------
    def reset_metadata(self):
        self.last_played = None
        self.now_playing = None
        self._pending_meta = None
        self._pending_since = 0.0
        self.last_label.setText("")
        self.now_label.setText("Tuning…")
        self.next_label.setText("")

    def _update_metadata_safe(self):
        try:
            self.update_metadata()
        except Exception:
            pass

    def update_metadata(self):
        import vlc

        if not self.playing:
            return

        media = self.player.get_media()
        if media is None:
            return

        title = media.get_meta(vlc.Meta.NowPlaying)
        if not title:
            return

        now = time.time()

        if self.now_playing is None:
            self.now_playing = title
            self.now_label.setText(title)
            return

        if title == self.now_playing:
            self._pending_meta = None
            self.next_label.setText("")
            return

        if title != self._pending_meta:
            self._pending_meta = title
            self._pending_since = now
            self.next_label.setText(f"Next: {title}")
            return

        if now - self._pending_since >= self.meta_debounce:
            self.last_played = self.now_playing
            self.now_playing = title
            self._pending_meta = None

            self.last_label.setText(f"Last: {self.last_played}")
            self.now_label.setText(self.now_playing)
            self.next_label.setText("")

    # ---------- Exit ----------
    def closeEvent(self, event):
        self.playing = False
        try:
            self.meta_timer.stop()
            self.eq.timer.stop()
        except Exception:
            pass
        self.save_settings()
        self.player.stop()
        event.accept()


# -----------------------------
# Entry Point
# -----------------------------
def main():
    app = QApplication(sys.argv)

    app.setStyleSheet("""
    QPushButton {
        background:#121821;
        border:1px solid #2de2e6;
        color:#2de2e6;
        border-radius:8px;
        font-size:14px;
    }
    QPushButton:hover { background:#2de2e6; color:#0b0f14; }
    QSlider::groove:horizontal { height:4px; background:#1c2430; }
    QSlider::handle:horizontal { width:14px; background:#2de2e6; }
    """)

    if not check_vlc_and_libvlc():
        sys.exit(1)

    w = RetroRadio()
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
