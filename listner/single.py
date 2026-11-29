"""Single-instance guard over a local socket."""

from __future__ import annotations

import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    """`acquire()` returns False when another instance runs (and asks it to show its window)."""

    showRequested = Signal()

    def __init__(self, name: str | None = None, parent=None):
        super().__init__(parent)
        self._name = name or f"listner-{os.getuid()}"
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        sock = QLocalSocket()
        sock.connectToServer(self._name)
        if sock.waitForConnected(300):
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(300)
            sock.disconnectFromServer()
            return False
        QLocalServer.removeServer(self._name)  # stale socket from a crashed run
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_connection)
        return self._server.listen(self._name)

    def _on_connection(self) -> None:
        assert self._server is not None
        conn = self._server.nextPendingConnection()
        if conn is None:
            return
        conn.readyRead.connect(lambda c=conn: (c.readAll(), self.showRequested.emit()))
        conn.disconnected.connect(conn.deleteLater)
