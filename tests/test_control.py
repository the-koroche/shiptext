import json
import socket
import tempfile
import time
import unittest
from pathlib import Path

from shiptext.control import ControlServer, MAX_MESSAGE_BYTES, ProtocolError


class ControlServerTests(unittest.TestCase):
    def exchange(self, client, server, payload):
        client.sendall(payload)
        for _ in range(100):
            requests = server.poll()
            if requests:
                return requests
            time.sleep(0.002)
        self.fail("server did not receive request")

    def test_reads_json_lines_and_multiple_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "control.sock")
            with ControlServer(path) as server:
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    client.connect(path)
                    requests = self.exchange(client, server, b'{"command":"status","request_id":"a"}\n{"command":"pause"}\n')
                    self.assertEqual(requests, [{"command": "status", "request_id": "a"}, {"command": "pause"}])
                finally:
                    client.close()

    def test_fragmented_json_message(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "control.sock")
            with ControlServer(path) as server:
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    client.connect(path)
                    client.sendall(b'{"command":')
                    server.poll()
                    client.sendall(b'"resume"}\n')
                    self.assertEqual(self.exchange(client, server, b""), [{"command": "resume"}])
                finally:
                    client.close()

    def test_invalid_json_gets_error_response(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "control.sock")
            with ControlServer(path) as server:
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    client.connect(path)
                    client.sendall(b'{bad}\n')
                    for _ in range(100):
                        for event in server.poll():
                            self.assertIsInstance(event, ProtocolError)
                            server.send_error(None, event.code, event.message)
                        client.settimeout(0.01)
                        try:
                            response = client.recv(4096)
                            if response:
                                break
                        except socket.timeout:
                            pass
                    payload = json.loads(response.splitlines()[0])
                    self.assertEqual(payload["status"], "error")
                    self.assertEqual(payload["error"]["code"], "INVALID_JSON")
                finally:
                    client.close()

    def test_socket_is_removed_on_close(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "control.sock")
            with ControlServer(path):
                self.assertTrue(Path(path).exists())
            self.assertFalse(Path(path).exists())


class ProtocolParserTests(unittest.TestCase):
    def test_fragmentation_order_and_recovery(self):
        server = ControlServer()
        self.assertEqual(server._feed(b'{"command":'), [])
        events = server._feed(b'"status"}\n{bad}\n{"command":"pause"}\r\n')
        self.assertEqual(events[0], {"command": "status"})
        self.assertEqual(events[1].code, "INVALID_JSON")
        self.assertEqual(events[2], {"command": "pause"})

    def test_oversized_line_discards_remaining_bytes_until_newline(self):
        server = ControlServer()
        self.assertEqual(server._feed(b" " * MAX_MESSAGE_BYTES), [])
        events = server._feed(b' {"command":"stop"}')
        self.assertEqual([event.code for event in events], ["MESSAGE_TOO_LARGE"])
        self.assertEqual(server._feed(b'{"command":"stop"}\n{"command":"status"}\n'),
                         [{"command": "status"}])

    def test_exact_limit_is_accepted(self):
        server = ControlServer()
        payload = b'{"command":"status"}'
        self.assertEqual(server._feed(payload + b" " * (MAX_MESSAGE_BYTES - len(payload)) + b"\n"),
                         [{"command": "status"}])

    def test_invalid_json_numbers_and_utf8(self):
        server = ControlServer()
        for line in (b'{"v":NaN}', b'{"v":1e999}', b'{"v":"\xff"}',
                     b'[]'):
            with self.subTest(line=line[:40]):
                self.assertEqual(server._feed(line + b"\n")[0].code, "INVALID_JSON")
        self.assertEqual(server._feed(b'{"command":"help"}\n'), [{"command": "help"}])

    def test_json_decoder_recursion_error_is_reported(self):
        from unittest.mock import patch
        server = ControlServer()
        with patch("shiptext.control.json.loads", side_effect=RecursionError):
            self.assertEqual(server._feed(b'{"v":[]}\n')[0].code, "INVALID_JSON")
        self.assertEqual(server._feed(b'{"command":"help"}\n'), [{"command": "help"}])

    def test_half_closed_client_keeps_responses(self):
        from unittest.mock import Mock
        server = ControlServer()
        server.server = Mock()
        server.client = Mock()
        server.client.recv.return_value = b'{"command":"status"}\n'
        wire = bytearray()
        def send(data):
            wire.extend(data)
            return len(data)
        server.client.send.side_effect = send
        self.assertEqual(server.poll(), [{"command": "status"}])
        server.client.recv.return_value = b""
        self.assertEqual(server.poll(), [])
        server.send_response(1, "ok", {"value": "·"})
        self.assertEqual(server.outgoing, b"")
        self.assertEqual(json.loads(wire), {"request_id": 1, "status": "ok", "data": {"value": "·"}})
        self.assertEqual(server.poll(), [])
        self.assertIsNone(server.client)


if __name__ == "__main__":
    unittest.main()
