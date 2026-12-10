import json
import os
import select
import socket
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog
import paramiko

CONFIG_FILE = "ssh_config.json"
SOCKS_PORT = 1080


class ForwardServer:
    """Server SOCKS5 lokal yang meneruskan trafik ke tunnel SSH."""

    def __init__(self, port, transport, on_disconnect_callback):
        self.port = port
        self.transport = transport
        self.on_disconnect = on_disconnect_callback
        self.running = False
        self.server_socket = None

    def start(self):
        self.running = True
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(("127.0.0.1", self.port))
        self.server_socket.listen(100)
        self.server_socket.settimeout(1.0)

        threading.Thread(target=self._accept_loop, daemon=True).start()
        threading.Thread(target=self._monitor_connection, daemon=True).start()

    def _monitor_connection(self):
        """Memantau apakah koneksi SSH masih hidup."""
        while self.running:
            if not self.transport.is_active():
                self.stop()
                self.on_disconnect("Koneksi ke server terputus!")
                break
            threading.Event().wait(2)

    def _accept_loop(self):
        while self.running:
            try:
                client_sock, _ = self.server_socket.accept()
                threading.Thread(
                    target=self._handle_socks5, args=(client_sock,), daemon=True
                ).start()
            except socket.timeout:
                continue
            except Exception:
                break

    def _handle_socks5(self, client_sock):
        """Implementasi ringan protokol SOCKS5 (No Auth & CONNECT)."""
        try:
            # 1. Handshake metode autentikasi
            header = client_sock.recv(2)
            if not header or header[0] != 0x05:
                client_sock.close()
                return
            nmethods = header[1]
            client_sock.recv(nmethods)
            client_sock.sendall(b"\x05\x00")  # Tanpa autentikasi lokal

            # 2. Request tujuan
            req = client_sock.recv(4)
            if not req or req[1] != 0x01:  # Hanya dukung perintah CONNECT
                client_sock.close()
                return

            atyp = req[3]
            if atyp == 0x01:  # IPv4
                addr = socket.inet_ntoa(client_sock.recv(4))
            elif atyp == 0x03:  # Domain name
                domain_len = client_sock.recv(1)[0]
                addr = client_sock.recv(domain_len).decode("utf-8")
            elif atyp == 0x04:  # IPv6
                addr = socket.inet_ntop(socket.AF_INET6, client_sock.recv(16))
            else:
                client_sock.close()
                return

            port = int.from_bytes(client_sock.recv(2), "big")

            # 3. Buka channel direct-tcpip melalui SSH
            chan = self.transport.open_channel(
                "direct-tcpip", (addr, port), ("127.0.0.1", self.port)
            )
            if chan is None:
                client_sock.sendall(b"\x05\x05\x00\x01\x00\x00\x00\x00\x00\x00")
                client_sock.close()
                return

            # Balas sukses ke client SOCKS5
            client_sock.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")

            # 4. Teruskan data dua arah
            while self.running:
                r, _, _ = select.select([client_sock, chan], [], [], 1.0)
                if client_sock in r:
                    data = client_sock.recv(4096)
                    if not data:
                        break
                    chan.sendall(data)
                if chan in r:
                    data = chan.recv(4096)
                    if not data:
                        break
                    client_sock.sendall(data)
        except Exception:
            pass
        finally:
            try:
                client_sock.close()
            except Exception:
                pass

    def stop(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass


class SSHTunnelApp:

    def __init__(self, root):
        self.root = root
        self.root.title("SSH SOCKS5 Tunnel")
        self.root.geometry("320x230")
        self.root.resizable(False, False)

        self.ssh_client = None
        self.forward_server = None

        self.saved_user, self.saved_host = self.load_config()

        # Frame 1: Form Input
        self.frame_input = tk.Frame(root, padx=20, pady=20)
        self.build_input_ui()

        # Frame 2: Status Terkoneksi
        self.frame_connected = tk.Frame(root, padx=20, pady=20)
        self.build_connected_ui()

        self.show_input_view()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    data = json.load(f)
                    return data.get("username", ""), data.get("host", "")
            except Exception:
                pass
        return "", ""

    def save_config(self, username, host):
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump({"username": username, "host": host}, f)
        except Exception:
            pass

    def build_input_ui(self):
        tk.Label(
            self.frame_input, text="Username:", font=("Segoe UI", 10)
        ).pack(anchor="w")
        self.entry_user = tk.Entry(self.frame_input, font=("Segoe UI", 10))
        self.entry_user.pack(fill="x", pady=(2, 10))
        self.entry_user.insert(0, self.saved_user)

        tk.Label(
            self.frame_input, text="Host / IP Server:", font=("Segoe UI", 10)
        ).pack(anchor="w")
        self.entry_host = tk.Entry(self.frame_input, font=("Segoe UI", 10))
        self.entry_host.pack(fill="x", pady=(2, 15))
        self.entry_host.insert(0, self.saved_host)

        self.btn_connect = tk.Button(
            self.frame_input,
            text="Connect",
            font=("Segoe UI", 10, "bold"),
            bg="#0078D7",
            fg="white",
            relief="flat",
            pady=6,
            command=self.initiate_connection,
        )
        self.btn_connect.pack(fill="x")

    def build_connected_ui(self):
        # Ikon centang hijau besar
        tk.Label(
            self.frame_connected,
            text="✔",
            font=("Segoe UI", 48, "bold"),
            fg="#28a745",
        ).pack(pady=(5, 0))

        tk.Label(
            self.frame_connected,
            text="Terkoneksi",
            font=("Segoe UI", 14, "bold"),
            fg="#28a745",
        ).pack()

        self.lbl_info = tk.Label(
            self.frame_connected,
            text=f"SOCKS5 aktif di 127.0.0.1:{SOCKS_PORT}",
            font=("Segoe UI", 9),
            fg="#555555",
        )
        self.lbl_info.pack(pady=(2, 15))

        tk.Button(
            self.frame_connected,
            text="Putuskan Koneksi",
            font=("Segoe UI", 9, "bold"),
            bg="#dc3545",
            fg="white",
            relief="flat",
            pady=5,
            command=self.manual_disconnect,
        ).pack(fill="x")

    def show_input_view(self):
        self.frame_connected.pack_forget()
        self.btn_connect.config(state="normal", text="Connect")
        self.frame_input.pack(fill="both", expand=True)

    def show_connected_view(self, user, host):
        self.frame_input.pack_forget()
        self.lbl_info.config(
            text=f"{user}@{host} (127.0.0.1:{SOCKS_PORT})"
        )
        self.frame_connected.pack(fill="both", expand=True)

    def initiate_connection(self):
        user = self.entry_user.get().strip()
        host = self.entry_host.get().strip()

        if not user or not host:
            messagebox.showwarning(
                "Peringatan", "Username dan Host tidak boleh kosong!"
            )
            return

        # Simpan inputan agar diingat berikutnya
        self.save_config(user, host)

        # Pop-up input password
        password = simpledialog.askstring(
            "Autentikasi SSH",
            f"Masukkan password untuk {user}@{host}:",
            show="*",
            parent=self.root,
        )

        if password is None:  # User menekan Cancel
            return

        self.btn_connect.config(state="disabled", text="Menghubungkan...")
        threading.Thread(
            target=self._connect_worker,
            args=(user, host, password),
            daemon=True,
        ).start()

    def _connect_worker(self, user, host, password):
        try:
            # Mendukung format host:port jika port bukan 22
            if ":" in host:
                hostname, port_str = host.split(":", 1)
                port = int(port_str)
            else:
                hostname, port = host, 22

            client = paramiko.SSHClient()
            # Otomatis 'yes' saat pertama kali konek (AutoAddPolicy)
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(
                hostname=hostname,
                port=port,
                username=user,
                password=password,
                timeout=10,
            )

            transport = client.get_transport()
            transport.set_keepalive(15)  # Jaga koneksi agar tidak idle timeout

            self.ssh_client = client
            self.forward_server = ForwardServer(
                SOCKS_PORT, transport, self.on_unexpected_disconnect
            )
            self.forward_server.start()

            self.root.after(0, lambda: self.show_connected_view(user, host))

        except paramiko.AuthenticationException:
            self.root.after(
                0,
                lambda: [
                    messagebox.showerror("Gagal", "Password salah!"),
                    self.show_input_view(),
                ],
            )
        except Exception as e:
            self.root.after(
                0,
                lambda: [
                    messagebox.showerror(
                        "Error Koneksi", f"Gagal terhubung:\n{str(e)}"
                    ),
                    self.show_input_view(),
                ],
            )

    def on_unexpected_disconnect(self, reason):
        """Dipanggil otomatis jika koneksi terputus di tengah jalan."""
        self.cleanup_connection()
        self.root.after(
            0,
            lambda: [
                self.show_input_view(),
                messagebox.showwarning("Terputus", reason),
            ],
        )

    def manual_disconnect(self):
        self.cleanup_connection()
        self.show_input_view()

    def cleanup_connection(self):
        if self.forward_server:
            self.forward_server.stop()
            self.forward_server = None
        if self.ssh_client:
            try:
                self.ssh_client.close()
            except Exception:
                pass
            self.ssh_client = None


if __name__ == "__main__":
    root = tk.Tk()
    app = SSHTunnelApp(root)
    root.mainloop()
