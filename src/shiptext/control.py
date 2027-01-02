from __future__ import annotations

from dataclasses import dataclass
import errno
import json
import math
import os
import socket
import stat


MAX_MESSAGE_BYTES = 65536


@dataclass(frozen=True)
class ProtocolError:
    code: str
    message: str


def _invalid_constant(value: str):
    raise ValueError(f"non-finite JSON number: {value}")


def _finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite JSON number")
    return result


class ControlServer:
    """Single-client, non-blocking JSON-lines Unix-domain control socket."""

    def __init__(self, path: str = "") -> None:
        self.path = path
        self.server: socket.socket | None = None
        self.client: socket.socket | None = None
        self.buffer = bytearray()
        self.outgoing = bytearray()
        self.discarding = False
        self.read_eof = False
        self.bound = False
        if not path:
            return
        if not hasattr(socket, "AF_UNIX"):
            raise OSError("Unix-domain sockets are not supported on this platform")
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.setblocking(False)
        try:
            try:
                mode = os.lstat(path).st_mode
            except FileNotFoundError:
                mode = None
            if mode is not None:
                if not stat.S_ISSOCK(mode):
                    raise FileExistsError(f"refusing to replace non-socket path: {path}")
                # Only remove a stale socket, never disconnect a running server.
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
                    probe.setblocking(False)
                    if probe.connect_ex(path) != errno.ECONNREFUSED:
                        raise FileExistsError(f"control socket already in use: {path}")
                os.unlink(path)
            self.server.bind(path)
            self.bound = True
            os.chmod(path, 0o600)
            self.server.listen(4)
        except OSError:
            self.close()
            raise

    def _feed(self, chunk: bytes) -> list[dict | ProtocolError]:
        """Parse complete lines in order; discard an oversized line through its newline."""
        events: list[dict | ProtocolError] = []
        for index, part in enumerate(chunk.split(b"\n")):
            if index:
                if not self.discarding:
                    raw = bytes(self.buffer)
                    if raw.strip():
                        try:
                            request = json.loads(raw.decode("utf-8"),
                                                 parse_constant=_invalid_constant,
                                                 parse_float=_finite_float)
                            if not isinstance(request, dict):
                                raise ValueError("each JSON message must be an object")
                            events.append(request)
                        except (ValueError, RecursionError) as error:
                            events.append(ProtocolError("INVALID_JSON", str(error)))
                self.buffer.clear()
                self.discarding = False
            if self.discarding:
                continue
            if len(self.buffer) + len(part) > MAX_MESSAGE_BYTES:
                events.append(ProtocolError("MESSAGE_TOO_LARGE", "JSON message exceeds size limit"))
                self.buffer.clear()
                self.discarding = True
            else:
                self.buffer.extend(part)
        return events

    def poll(self) -> list[dict | ProtocolError]:
        if self.server is None:
            return []
        if self.client is not None and self.read_eof:
            self._flush()
            if not self.outgoing:
                self._close_client()
            return []
        if self.client is None:
            try:
                self.client, _ = self.server.accept()
                self.client.setblocking(False)
            except BlockingIOError:
                return []
        events: list[dict | ProtocolError] = []
        try:
            # Avoid letting a continuously writing client monopolize a frame.
            for _ in range(16):
                chunk = self.client.recv(4096)
                if not chunk:
                    self.read_eof = True
                    break
                events.extend(self._feed(chunk))
                if len(chunk) < 4096:
                    break
        except BlockingIOError:
            pass
        except OSError:
            self._close_client()
        self._flush()
        return events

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
        self.outgoing.extend(json.dumps(payload, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8") + b"\n")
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

    def finish(self) -> None:
        """Best-effort flush before a requested shutdown, with bounded waiting."""
        if self.client is not None and self.outgoing:
            try:
                self.client.settimeout(0.25)
                self.client.sendall(self.outgoing)
                self.outgoing.clear()
            except OSError:
                pass

    def _close_client(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            finally:
                self.client = None
        self.buffer.clear()
        self.outgoing.clear()
        self.discarding = False
        self.read_eof = False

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
