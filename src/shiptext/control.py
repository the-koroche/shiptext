from __future__ import annotations

import os
import socket


class ControlServer:
    """Single-client, non-blocking Unix-domain control socket."""

    def __init__(self, path: str = "") -> None:
        self.path = path
        self.server: socket.socket | None = None
        self.client: socket.socket | None = None
        self.buffer = ""
        if not path:
            return

        if hasattr(socket, "AF_UNIX"):
            self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.server.setblocking(False)
            try:
                try:
                    os.unlink(path)
                except FileNotFoundError:
                    pass
                self.server.bind(path)
                self.server.listen(4)
            except OSError:
                self.server.close()
                self.server = None
                raise
        else:
            raise OSError("Unix-domain sockets are not supported on this platform")

    def poll(self) -> list[str]:
        if self.server is None:
            return []
        if self.client is None:
            try:
                self.client, _ = self.server.accept()
                self.client.setblocking(False)
                self.buffer = ""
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
                while "\n" in self.buffer:
                    line, self.buffer = self.buffer.split("\n", 1)
                    commands.append(line.rstrip("\r"))
                if len(chunk) < 4096:
                    break
        except BlockingIOError:
            pass
        except OSError:
            self._close_client()
        return commands

    def send(self, message: str) -> None:
        if self.client is None:
            return
        try:
            self.client.sendall((message + "\n").encode("utf-8"))
        except (BlockingIOError, BrokenPipeError, OSError):
            self._close_client()

    def _close_client(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            finally:
                self.client = None
        self.buffer = ""

    def close(self) -> None:
        self._close_client()
        if self.server is not None:
            self.server.close()
            self.server = None
        if self.path:
            try:
                os.unlink(self.path)
            except FileNotFoundError:
                pass

    def __enter__(self) -> "ControlServer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
