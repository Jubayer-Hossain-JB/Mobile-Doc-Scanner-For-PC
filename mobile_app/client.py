import socket
import time
import cv2
import numpy as np
import struct
import threading
from zeroconf import ServiceBrowser, Zeroconf
import flet as ft

class ServiceListener:
    def __init__(self, update_status_callback, found_server_callback):
        self.update_status_callback = update_status_callback
        self.found_server_callback = found_server_callback
        self.server_info = None

    def remove_service(self, zeroconf, type, name):
        status = f"Lost PC: {name}"
        self.update_status_callback(status)
        self.server_info = None

    def add_service(self, zeroconf, type, name):
        info = zeroconf.get_service_info(type, name)
        if info:
            self.server_info = info
            self.found_server_callback(info)

    def update_service(self, zeroconf, type, name):
        pass

class MobileScannerApp:
    def __init__(self):
        self.streaming = False
        self.server_info = None
        self.network_thread = None
        self.zeroconf = None
        self.browser = None

    def main(self, page: ft.Page):
        self.page = page
        self.page.title = "Flet Document Scanner"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER

        self.status_label = ft.Text("Searching for PC...", size=20)
        self.stream_button = ft.ElevatedButton(
            text="Start Streaming",
            on_click=self.toggle_streaming,
            disabled=True
        )

        self.page.add(
            ft.Column(
                [
                    ft.Icon(ft.icons.CAMERA_ALT, size=100, color=ft.colors.BLUE),
                    self.status_label,
                    self.stream_button,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

        self.start_zeroconf()
        self.page.on_close = self.cleanup

    def start_zeroconf(self):
        self.zeroconf = Zeroconf()
        self.listener = ServiceListener(self.update_status, self.found_server)
        self.browser = ServiceBrowser(
            self.zeroconf, "_documentscanner._tcp.local.", self.listener)

    def update_status(self, message):
        self.status_label.value = message
        self.page.update()

    def found_server(self, info):
        self.server_info = info
        host = socket.inet_ntoa(info.addresses[0])
        port = info.port
        self.status_label.value = f"Found PC at {host}:{port}"
        self.stream_button.disabled = False
        self.page.update()

    def toggle_streaming(self, e):
        if self.streaming:
            self.stop_streaming()
        else:
            if self.server_info:
                self.start_streaming()

    def start_streaming(self):
        self.streaming = True
        self.stream_button.text = "Stop Streaming"
        self.page.update()
        self.network_thread = threading.Thread(target=self.stream_video)
        self.network_thread.daemon = True
        self.network_thread.start()

    def stop_streaming(self):
        self.streaming = False
        self.stream_button.text = "Start Streaming"
        self.page.update()

    def stream_video(self):
        host = socket.inet_ntoa(self.server_info.addresses[0])
        port = self.server_info.port
        self.update_status(f"Connecting to {host}:{port}")

        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        try:
            client_socket.connect((host, port))
            self.update_status("Connected. Streaming...")

            while self.streaming:
                # For this PoC, we generate a blank frame as in the original Kivy app.
                width, height = 640, 480
                frame = np.zeros((height, width, 3), dtype=np.uint8)
                cv2.putText(frame, "Live from Flet App", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                cv2.putText(frame, timestamp, (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

                result, enc_frame = cv2.imencode(
                    '.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
                data = enc_frame.tobytes()

                message_size = struct.pack(">L", len(data))
                client_socket.sendall(message_size)
                client_socket.sendall(data)
                time.sleep(1/30)

        except Exception as e:
            self.update_status(f"Error: {e}")
        finally:
            client_socket.close()
            self.streaming = False
            self.update_status("Disconnected.")
            self.stream_button.text = "Start Streaming"
            self.page.update()

    def cleanup(self, e):
        if self.zeroconf:
            self.zeroconf.close()
        self.streaming = False

if __name__ == '__main__':
    app = MobileScannerApp()
    ft.app(target=app.main)
