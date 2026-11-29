"""Programmatic tray / window icons (a microphone on a coloured disc)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from ..state import State

_COLORS = {
    State.IDLE: "#2b8a3e",  # green: ready to record (same as the record button)
    State.RECORDING: "#e5383b",  # red
    State.TRANSCRIBING: "#f4a300",  # amber
    State.LOADING: "#f4a300",
    State.ERROR: "#7a1f23",
}


def make_icon(state: State, size: int = 64) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 64.0
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(_COLORS.get(state, "#5f6b7a")))
    p.drawEllipse(QRectF(2 * s, 2 * s, 60 * s, 60 * s))
    white = QColor("white")
    p.setBrush(white)
    p.drawRoundedRect(QRectF(25 * s, 12 * s, 14 * s, 26 * s), 7 * s, 7 * s)  # capsule
    pen = QPen(white, 3.5 * s, Qt.SolidLine, Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(19 * s, 22 * s, 26 * s, 24 * s), 180 * 16, 180 * 16)  # cradle
    p.drawLine(QPointF(32 * s, 46 * s), QPointF(32 * s, 53 * s))  # stem
    p.drawLine(QPointF(25 * s, 53 * s), QPointF(39 * s, 53 * s))  # base
    p.end()
    return QIcon(pm)


def all_icons() -> dict:
    return {state: make_icon(state) for state in State}
