import unittest
import socket
import struct
import threading
import time
import numpy as np
import cv2
from unittest.mock import MagicMock
from mobile_app.client import MobileScannerApp

class MockServer:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(('127.0.0.1', 0))
        self.port = self.sock.getsockname()[1]
        self.sock.listen(1)
        self.received_frames = []
        self.running = True

    def run(self):
        self.sock.settimeout(2.0)
        try:
            conn, addr = self.sock.accept()
            with conn:
                while self.running:
                    try:
                        raw_msgsize = conn.recv(4)
                        if not raw_msgsize: break
                        msgsize = struct.unpack(">L", raw_msgsize)[0]
                        data = b''
                        while len(data) < msgsize:
                            packet = conn.recv(min(msgsize - len(data), 4096))
                            if not packet: break
                            data += packet
                        self.received_frames.append(data)
                        if len(self.received_frames) >= 2:
                            break
                    except socket.timeout:
                        continue
        except socket.timeout:
            pass
        finally:
            self.sock.close()

    def stop(self):
        self.running = False

class TestMobileLogic(unittest.TestCase):
    def test_streaming_logic(self):
        # 1. Start a mock server
        server = MockServer()
        server_thread = threading.Thread(target=server.run)
        server_thread.start()

        # 2. Setup the app with mock info
        app = MobileScannerApp()
        app.page = MagicMock()
        app.status_label = MagicMock()
        app.stream_button = MagicMock()

        mock_info = MagicMock()
        mock_info.addresses = [socket.inet_aton('127.0.0.1')]
        mock_info.port = server.port
        app.server_info = mock_info
        app.streaming = True

        # 3. Run stream_video in a short-lived way
        # We need to stop it after a few frames
        def stop_soon():
            time.sleep(0.5)
            app.streaming = False

        stopper_thread = threading.Thread(target=stop_soon)
        stopper_thread.start()

        # This will run until app.streaming is False or error
        app.stream_video()

        server_thread.join(timeout=5)
        stopper_thread.join(timeout=5)

        # 4. Verify frames were received
        self.assertGreater(len(server.received_frames), 0, "Should have received at least one frame")

        # Verify first frame can be decoded
        frame_data = server.received_frames[0]
        nparr = np.frombuffer(frame_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        self.assertIsNotNone(img, "Received data should be a valid image")
        self.assertEqual(img.shape, (480, 640, 3), "Image shape should be 640x480")

if __name__ == '__main__':
    unittest.main()
