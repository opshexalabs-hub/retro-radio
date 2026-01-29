from PyQt5.QtGui import QFont, QFontInfo

def mono_font(size=13, weight=QFont.DemiBold):
    for name in ("JetBrains Mono", "Menlo", "SF Mono", "Courier New"):
        f = QFont(name, size, weight)
        if QFontInfo(f).family() == name:
            return f
    return QFont(size=size, weight=weight)
