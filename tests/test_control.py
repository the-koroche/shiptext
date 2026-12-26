import json
import socket
import tempfile
import time
import unittest
from pathlib import Path

from shiptext.control import ControlServer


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
                        server.poll()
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


if __name__ == "__main__":
    unittest.main()
