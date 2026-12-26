from __future__ import annotations

import json
import os
import socket
import stat


MAX_MESSAGE_BYTES = 65536


class ControlServer:
    """Single-client, non-blocking JSON-lines Unix-domain control socket."""

    def __init__(self, path: str = "") -> None:
        self.path = path
        self.server: socket.socket | None = None
        self.client: socket.socket | None = None
        self.buffer = bytearray()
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
            os.chmod(path, 0o600)
            self.bound = True
            self.server.listen(4)
        except OSError:
            self.server.close()
            self.server = None
            raise

    def poll(self) -> list[dict]:
        if self.server is None:
            return []
        if self.client is None:
            try:
                self.client, _ = self.server.accept()
                self.client.setblocking(False)
                self.buffer.clear()
                self.outgoing.clear()
            except BlockingIOError:
                return []
        requests: list[dict] = []
        try:
            while True:
                chunk = self.client.recv(4096)
                if not chunk:
                    if self.buffer:
                        self.send_error(None, "INCOMPLETE_MESSAGE", "connection closed before newline")
                    self._close_client()
                    break
                self.buffer.extend(chunk)
                if len(self.buffer) > MAX_MESSAGE_BYTES and b"\n" not in self.buffer:
                    self.send_error(None, "MESSAGE_TOO_LARGE", "JSON message exceeds size limit")
                    self._close_client()
                    break
                while b"\n" in self.buffer:
                    raw, _, remainder = self.buffer.partition(b"\n")
                    self.buffer = bytearray(remainder)
                    if len(raw) > MAX_MESSAGE_BYTES:
                        self.send_error(None, "MESSAGE_TOO_LARGE", "JSON message exceeds size limit")
                        continue
                    if raw.endswith(b"\r"):
                        raw = raw[:-1]
                    if not raw.strip():
                        continue
                    try:
                        request = json.loads(raw.decode("utf-8"))
                        if not isinstance(request, dict):
                            raise ValueError("each JSON message must be an object")
                        requests.append(request)
                    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
                        self.send_error(None, "INVALID_JSON", str(error))
                if len(chunk) < 4096:
                    break
        except BlockingIOError:
            pass
        except OSError:
            self._close_client()
        self._flush()
        return requests

    def send_response(self, request_id, status: str, data=None, error=None) -> None:
        payload = {"request_id": request_id, "status": status}
        if status == "ok":
            payload["data"] = {} if data is None else data
        else:
            payload["error"] = error or {"code": "INTERNAL_ERROR", "message": "request failed"}
        self._queue(payload)

    def send_error(self, request_id, code: str, message: str) -> None:
        self.send_response(request_id, "error", error={"code": code, "message": message})

    def _queue(self, payload: dict) -> None:
        if self.client is None:
            return
        self.outgoing.extend(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n")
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
        self.buffer.clear()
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
