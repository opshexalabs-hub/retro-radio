import time

from PyQt5.QtWidgets import (
    QMainWindow,
    QWidget,
    QPushButton,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QSlider,
)
from PyQt5.QtCore import Qt, QTimer

from core.constants import WINDOW_TITLE, WINDOW_SIZE
from ui.fonts import mono_font
from ui.equalizer import NeonEqualizer
from media.player import VLCPlayer


class RetroRadioWindow(QMainWindow):
    def __init__(self, streams, settings):
        super().__init__()

        self.streams = streams
        self.settings = settings

        self.current_index = self._restore_last_station()
        self.playing = False

        # VLC player wrapper
        self.player = VLCPlayer()

        # Metadata state
        self.last_played = None
        self.now_playing = None
        self._pending_meta = None
        self._pending_since = 0.0

        self._init_window()
        self._init_ui()
        self._init_timers()

        self.volume_slider.setValue(self.settings.data.get("volume", 80))
        self.eq.set_volume(self.volume_slider.value())

    # -----------------------------
    # Window / UI setup
    # -----------------------------
    def _init_window(self):
        self.setWindowTitle(WINDOW_TITLE)
        self.setFixedSize(*WINDOW_SIZE)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Labels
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

        # Equalizer
        self.eq = NeonEqualizer()
        layout.addWidget(self.eq)

        # Controls
        controls = QHBoxLayout()

        self.prev_btn = QPushButton("⏮")
        self.toggle_btn = QPushButton("▶")
        self.next_btn = QPushButton("⏭")
        self.mute_btn = QPushButton("🔊")

        for b in (self.prev_btn, self.toggle_btn, self.next_btn, self.mute_btn):
            b.setFixedSize(60, 42)
            controls.addWidget(b)

        self.prev_btn.clicked.connect(self.prev_stream)
        self.next_btn.clicked.connect(self.next_stream)
        self.toggle_btn.clicked.connect(self.toggle_playback)
        self.mute_btn.clicked.connect(self.toggle_mute)

        # Volume
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.valueChanged.connect(self.set_volume)

        layout.addLayout(controls)
        layout.addWidget(self.volume_slider)

        central.setLayout(layout)
        central.setStyleSheet("background:#0b0f14;")
        self.setStyleSheet("""
            QPushButton {
                background-color: #121821;
                color: #e6f1ff;
                border: 1px solid #2de2e6;
                border-radius: 8px;
                font-size: 14px;
            }

            QPushButton:hover {
                background-color: #2de2e6;
                color: #0b0f14;
            }
            """)
        self.setStyleSheet(self.styleSheet() + """
            QSlider::groove:horizontal {
                height: 4px;
                background: #1c2430;
            }
            QSlider::handle:horizontal {
                width: 14px;
                background: #2de2e6;
                margin: -6px 0;
            }
            """)



    def _init_timers(self):
        self.meta_timer = QTimer(self)
        self.meta_timer.timeout.connect(self._update_metadata_safe)
        self.meta_timer.start(1500)

    # -----------------------------
    # Playback controls
    # -----------------------------
    def toggle_playback(self):
        self.stop_stream() if self.playing else self.play_stream()

    def play_stream(self):
        self._reset_metadata()
        stream = self.streams[self.current_index]

        self.player.play(stream["url"])
        self.set_volume(self.volume_slider.value())

        self.playing = True
        self.toggle_btn.setText("⏹")
        self.eq.set_active(True)
        stream_name = self.streams[self.current_index]["name"]
        self.now_playing = stream_name
        self.now_label.setText(stream_name)

    def stop_stream(self):
        self.playing = False
        self.player.stop()
        self.toggle_btn.setText("▶")
        self.eq.set_active(False)
        self._reset_metadata()

    def next_stream(self):
        self.current_index = (self.current_index + 1) % len(self.streams)
        if self.playing:
            self.play_stream()

    def prev_stream(self):
        self.current_index = (self.current_index - 1) % len(self.streams)
        if self.playing:
            self.play_stream()

    def set_volume(self, value):
        self.player.set_volume(value)
        self.eq.set_volume(value)

    def toggle_mute(self):
        self.player.toggle_mute()
        muted = self.player.player.audio_get_mute()
        self.mute_btn.setText("🔊" if not muted else "🔇")

    # -----------------------------
    # Metadata handling
    # -----------------------------
    def _reset_metadata(self):
        self.last_played = None
        self.now_playing = None
        self._pending_meta = None
        self._pending_since = 0.0

        self.last_label.setText("")
        self.now_label.setText("Tuning…")
        self.next_label.setText("")

    def _update_metadata_safe(self):
        try:
            self._update_metadata()
        except Exception:
            pass

    def _update_metadata(self):
        import vlc

        if not self.playing:
            return

        media = self.player.player.get_media()
        if media is None:
            return

        title = (
            media.get_meta(vlc.Meta.NowPlaying)
            # or media.get_meta(vlc.Meta.Title)
        )

        

        now = time.time()
        debounce = self.streams[self.current_index]["debounce"]

        station_name = self.streams[self.current_index]["name"]
        # print("_update_metadata debug",self.now_playing,title,station_name)
        if not title:
            return
        if self.now_playing is None or title == station_name or self.now_playing==station_name:
            # print("in self.now_playing is None","title,station_name",title,station_name)
            if title == station_name or title=="stream":
                return  # ignore station metadata
            self.now_playing = title
            self.now_label.setText(title)
            return
        
        if title == station_name or title == "stream":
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

        if now - self._pending_since >= debounce:
            self.last_played = self.now_playing
            self.now_playing = title
            self._pending_meta = None

            self.last_label.setText(f"Last: {self.last_played}")
            self.now_label.setText(self.now_playing)
            self.next_label.setText("")


    def _restore_last_station(self):
        last_url = self.settings.data.get("last_url")
        for i, s in enumerate(self.streams):
            if s["url"] == last_url:
                return i
        return 0