import sys
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QPixmap, QColor
from PySide6.QtCore import QTimer
app = QApplication(sys.argv)
print("tray available:", QSystemTrayIcon.isSystemTrayAvailable(), "platform:", app.platformName())
pm = QPixmap(64,64); pm.fill(QColor("red"))
t = QSystemTrayIcon(QIcon(pm)); m = QMenu(); m.addAction("Выход", app.quit); t.setContextMenu(m); t.show()
print("visible:", t.isVisible())
cb = app.clipboard(); cb.setText("тест буфера"); print("clip:", cb.text())
QTimer.singleShot(1500, app.quit); app.exec()
