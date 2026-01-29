import platform
import shutil
import subprocess
from pathlib import Path
from PyQt5.QtWidgets import QMessageBox

class VLCChecker:
    @staticmethod
    def check():
        system = platform.system()

        if system == "Darwin":
            return VLCChecker._macos()
        if system == "Windows":
            return VLCChecker._windows()
        if system == "Linux":
            return VLCChecker._linux()

        QMessageBox.critical(None, "Unsupported Platform", system)
        return False

    @staticmethod
    def _macos():
        vlc_app = Path("/Applications/VLC.app")
        libvlc = vlc_app / "Contents/MacOS/lib/libvlc.dylib"

        if not vlc_app.exists():
            QMessageBox.critical(
                None,
                "VLC Required",
                "VLC Media Player is required.\n\n"
                "Install from https://www.videolan.org\n\n"
                "Ensure it is located at:\n/Applications/VLC.app"
            )
            return False

        if not libvlc.exists():
            QMessageBox.critical(None, "VLC Error", "VLC installation is corrupted.")
            return False

        info = subprocess.check_output(["file", str(libvlc)], text=True)
        python_arch = platform.machine()

        if python_arch == "x86_64" and "arm64" in info:
            QMessageBox.critical(
                None,
                "Architecture Mismatch",
                "You are running the Intel (x86_64) version under Rosetta,\n"
                "but VLC is Apple Silicon (arm64).\n\n"
                "Install x86 VLC OR run the arm64 version of this app."
            )
            return False

        if python_arch == "arm64" and "x86_64" in info:
            QMessageBox.critical(
                None,
                "Architecture Mismatch",
                "You are running the Apple Silicon (arm64) version,\n"
                "but VLC is Intel (x86_64).\n\n"
                "Install arm64 VLC OR run the x86 version of this app."
            )
            return False

        try:
            import vlc  # noqa
        except Exception as e:
            QMessageBox.critical(None, "VLC Error", str(e))
            return False

        return True

    @staticmethod
    def _windows():
        if shutil.which("vlc"):
            return True
        QMessageBox.critical(None, "VLC Required", "Install VLC from https://www.videolan.org")
        return False

    @staticmethod
    def _linux():
        if shutil.which("vlc"):
            return True
        QMessageBox.critical(
            None,
            "VLC Required",
            "Install VLC using your package manager:\n"
            "sudo apt install vlc"
        )
        return False
