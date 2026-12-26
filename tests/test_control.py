import socket
import tempfile
import time
import unittest
from pathlib import Path

from shiptext.control import ControlServer


class ControlServerTests(unittest.TestCase):
    def test_accepts_newline_terminated_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "control.sock")
            with ControlServer(path) as server:
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    client.connect(path)
                    client.sendall(b"status\\npause\\n")
                    received = []
                    for _ in range(20):
                        received.extend(server.poll())
                        if len(received) == 2:
                            break
                        time.sleep(0.005)
                    self.assertEqual(received, ["status", "pause"])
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
