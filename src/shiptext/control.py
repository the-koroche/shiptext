from __future__ import annotations

import os
import socket
import stat


class ControlServer:
    """Single-client, non-blocking Unix-domain control socket."""

    def __init__(self, path: str = "") -> None:
        self.path = path
        self.server: socket.socket | None = None
        self.client: socket.socket | None = None
        self.buffer = ""
        self.outgoing = bytearray()
        self.bound = False
        if not path:
            return
        if not hasattr(socket, "AF_UNIX"):
            raise OSError("Unix-domain sockets are not supported on this platform")

        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.setblocking(False)
        try:
            try:
                mode = os.stat(path).st_mode
            except FileNotFoundError:
                mode = None
            if mode is not None:
                if not stat.S_ISSOCK(mode):
                    raise FileExistsError(f"refusing to replace non-socket path: {path}")
                os.unlink(path)
            self.server.bind(path)
            self.bound = True
            self.server.listen(4)
        except OSError:
            self.server.close()
            self.server = None
            raise

    def poll(self) -> list[str]:
        if self.server is None:
            return []
        if self.client is None:
            try:
                self.client, _ = self.server.accept()
                self.client.setblocking(False)
                self.buffer = ""
                self.outgoing.clear()
            except BlockingIOError:
                return []

        commands: list[str] = []
        try:
            while True:
                chunk = self.client.recv(4096)
                if not chunk:
                    self._close_client()
                    break
                self.buffer += chunk.decode("utf-8", errors="replace")
                if len(self.buffer) > 16384:
                    self.send("ERR command buffer too large")
                    self._close_client()
                    break
                while "\\n" in self.buffer:
                    line, self.buffer = self.buffer.split("\\n", 1)
                    commands.append(line.rstrip("\\r"))
                if len(chunk) < 4096:
                    break
        except BlockingIOError:
            pass
        except OSError:
            self._close_client()
        self._flush()
        return commands

    def send(self, message: str) -> None:
        if self.client is None:
            return
        self.outgoing.extend((message + "\\n").encode("utf-8"))
        self._flush()

    def _flush(self) -> None:
        if self.client is None or not self.outgoing:
            return
        try:
            sent = self.client.send(self.outgoing)
            del self.outgoing[:sent]
        except BlockingIOError:
            pass
        except OSError:
            self._close_client()

    def _close_client(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            finally:
                self.client = None
        self.buffer = ""
        self.outgoing.clear()

    def close(self) -> None:
        self._close_client()
        if self.server is not None:
            self.server.close()
            self.server = None
        if self.bound:
            try:
                os.unlink(self.path)
            except FileNotFoundError:
                pass
            self.bound = False

    def __enter__(self) -> "ControlServer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
