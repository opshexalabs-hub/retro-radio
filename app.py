import sys
from PyQt5.QtWidgets import QApplication
from core.vlc_check import VLCChecker
from core.streams import StreamRepository
from core.settings import Settings
from core.constants import CSV_FILE
from ui.main_window import RetroRadioWindow

def main():
    app = QApplication(sys.argv)

    if not VLCChecker.check():
        sys.exit(1)

    streams = StreamRepository(CSV_FILE).streams
    settings = Settings()

    window = RetroRadioWindow(streams, settings)
    window.show()

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
