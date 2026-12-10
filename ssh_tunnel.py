import json
import os
import select
import socket
import threading
import time
import paramiko
import webview

CONFIG_FILE = "ssh_config.json"
SOCKS_PORT = 1080

HTML_UI = """
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SSH Tunnel</title>
<style>
  :root {
    --md-primary: #2563eb;
    --md-primary-hover: #1d4ed8;
    --md-surface: #ffffff;
    --md-bg: #f1f5f9;
    --md-text: #0f172a;
    --md-text-muted: #64748b;
    --md-success: #10b981;
    --md-danger: #ef4444;
    --md-border: #cbd5e1;
  }

  * {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    user-select: none;
  }

  body {
    background: var(--md-bg);
    color: var(--md-text);
    height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }

  .card {
    background: var(--md-surface);
    width: 100%;
    height: 100%;
    padding: 28px 26px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    position: relative;
    overflow: hidden;
  }

  /* Header & Icon */
  .header {
    text-align: center;
    margin-bottom: 24px;
  }

  .shield-badge {
    width: 48px;
    height: 48px;
    background: #eff6ff;
    color: var(--md-primary);
    border-radius: 16px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 10px;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.12);
    transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
  }

  .shield-badge:hover {
    transform: scale(1.08) rotate(-4deg);
  }

  h2 {
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -0.3px;
  }

  .subtitle {
    font-size: 12px;
    color: var(--md-text-muted);
    margin-top: 2px;
  }

  /* Material Outlined Text Field */
  .md-field {
    position: relative;
    margin-bottom: 18px;
  }

  .md-field input {
    width: 100%;
    padding: 14px 14px;
    font-size: 14px;
    border: 1.5px solid var(--md-border);
    border-radius: 12px;
    outline: none;
    background: transparent;
    color: var(--md-text);
    transition: border-color 0.2s, box-shadow 0.2s;
  }

  .md-field input:focus {
    border-color: var(--md-primary);
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
  }

  .md-field label {
    position: absolute;
    left: 12px;
    top: 50%;
    transform: translateY(-50%);
    background: var(--md-surface);
    padding: 0 6px;
    color: var(--md-text-muted);
    font-size: 14px;
    pointer-events: none;
    transition: 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  }

  .md-field input:focus ~ label,
  .md-field input:not(:placeholder-shown) ~ label {
    top: 0;
    font-size: 11px;
    font-weight: 600;
    color: var(--md-primary);
  }

  /* Material Button with Ripple */
  .md-btn {
    position: relative;
    overflow: hidden;
    width: 100%;
    padding: 13px;
    border: none;
    border-radius: 12px;
    background: var(--md-primary);
    color: white;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.3);
    transition: background 0.2s, transform 0.15s, box-shadow 0.2s;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }

  .md-btn:hover {
    background: var(--md-primary-hover);
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.38);
  }

  .md-btn:active {
    transform: scale(0.98);
  }

  .md-btn:disabled {
    background: #94a3b8;
    box-shadow: none;
    cursor: not-allowed;
  }

  .md-btn.danger {
    background: #fee2e2;
    color: var(--md-danger);
    box-shadow: none;
  }

  .md-btn.danger:hover {
    background: #fecaca;
  }

  /* Ripple Effect */
  span.ripple {
    position: absolute;
    border-radius: 50%;
    transform: scale(0);
    animation: ripple-anim 0.6s linear;
    background-color: rgba(255, 255, 255, 0.45);
    pointer-events: none;
  }

  @keyframes ripple-anim {
    to {
      transform: scale(4);
      opacity: 0;
    }
  }

  /* Views Transition */
  .view {
    transition: opacity 0.35s ease, transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .view.hidden {
    opacity: 0;
    pointer-events: none;
    position: absolute;
    transform: translateY(16px) scale(0.97);
  }

  /* Connected State & Pulse Animation */
  .connected-view {
    text-align: center;
  }

  .pulse-wrapper {
    position: relative;
    width: 84px;
    height: 84px;
    margin: 0 auto 18px;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .pulse-ring {
    position: absolute;
    width: 100%;
    height: 100%;
    border-radius: 50%;
    background: rgba(16, 185, 129, 0.25);
    animation: pulse-wave 2s infinite cubic-bezier(0.24, 0, 0.38, 1);
  }

  .pulse-ring:nth-child(2) {
    animation-delay: 0.7s;
  }

  @keyframes pulse-wave {
    0% { transform: scale(0.75); opacity: 0.9; }
    100% { transform: scale(1.65); opacity: 0; }
  }

  .check-circle {
    position: relative;
    width: 68px;
    height: 68px;
    background: var(--md-success);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 20px rgba(16, 185, 129, 0.35);
    z-index: 2;
  }

  .checkmark-svg {
    width: 34px;
    height: 34px;
    stroke: white;
    stroke-width: 3.5;
    stroke-linecap: round;
    stroke-linejoin: round;
    fill: none;
  }

  .checkmark-path {
    stroke-dasharray: 48;
    stroke-dashoffset: 48;
  }

  .animate-check .checkmark-path {
    animation: draw-check 0.5s 0.15s cubic-bezier(0.65, 0, 0.45, 1) forwards;
  }

  @keyframes draw-check {
    to { stroke-dashoffset: 0; }
  }

  .status-title {
    font-size: 20px;
    font-weight: 700;
    color: var(--md-success);
    margin-bottom: 4px;
  }

  .pill-info {
    display: inline-block;
    background: #f1f5f9;
    padding: 6px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 600;
    color: var(--md-text-muted);
    margin-bottom: 24px;
  }

  /* Custom Material Modal Pop-up (Password & Alert) */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.45);
    backdrop-filter: blur(4px);
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.25s ease;
    z-index: 50;
    padding: 20px;
  }

  .modal-backdrop.active {
    opacity: 1;
    pointer-events: auto;
  }

  .modal-dialog {
    background: var(--md-surface);
    width: 100%;
    max-width: 290px;
    border-radius: 20px;
    padding: 22px;
    box-shadow: 0 20px 35px rgba(0, 0, 0, 0.2);
    transform: scale(0.88) translateY(10px);
    transition: transform 0.28s cubic-bezier(0.34, 1.56, 0.64, 1);
  }

  .modal-backdrop.active .modal-dialog {
    transform: scale(1) translateY(0);
  }

  .modal-title {
    font-size: 16px;
    font-weight: 700;
    margin-bottom: 6px;
  }

  .modal-desc {
    font-size: 12.5px;
    color: var(--md-text-muted);
    margin-bottom: 16px;
    line-height: 1.4;
  }

  .modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;
  }

  .btn-text {
    background: transparent;
    border: none;
    padding: 8px 14px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    color: var(--md-text-muted);
    cursor: pointer;
    transition: background 0.2s;
  }

  .btn-text:hover {
    background: #f1f5f9;
  }

  .btn-small {
    padding: 8px 16px;
    width: auto;
    font-size: 13px;
    border-radius: 10px;
  }

  /* Spinner Loader */
  .spinner {
    width: 16px;
    height: 16px;
    border: 2.5px solid rgba(255,255,255,0.35);
    border-top-color: white;
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  /* Snackbar Toast */
  .snackbar {
    position: fixed;
    bottom: 14px;
    left: 50%;
    transform: translateX(-50%) translateY(60px);
    background: #1e293b;
    color: white;
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 500;
    box-shadow: 0 8px 20px rgba(0,0,0,0.2);
    transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
    z-index: 100;
    white-space: nowrap;
    max-width: 90%;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .snackbar.show {
    transform: translateX(-50%) translateY(0);
  }
</style>
</head>
<body>

<div class="card">
  <!-- VIEW 1: INPUT FORM -->
  <div id="view-input" class="view">
    <div class="header">
      <div class="shield-badge">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
        </svg>
      </div>
      <h2>SSH SOCKS5 Tunnel</h2>
      <div class="subtitle">Port Lokal 127.0.0.1:1080</div>
    </div>

    <div class="md-field">
      <input type="text" id="username" placeholder=" " autocomplete="off" />
      <label for="username">Username</label>
    </div>

    <div class="md-field">
      <input type="text" id="host" placeholder=" " autocomplete="off" />
      <label for="host">Host / IP Server</label>
    </div>

    <button id="btn-connect" class="md-btn" onclick="openPasswordModal(event)">
      <span>Connect</span>
    </button>
  </div>

  <!-- VIEW 2: CONNECTED -->
  <div id="view-connected" class="view connected-view hidden">
    <div class="pulse-wrapper" id="pulse-box">
      <div class="pulse-ring"></div>
      <div class="pulse-ring"></div>
      <div class="check-circle">
        <svg class="checkmark-svg" viewBox="0 0 36 36">
          <path class="checkmark-path" d="M8 18.5 L15 25.5 L28 11.5" />
        </svg>
      </div>
    </div>

    <div class="status-title">Terkoneksi</div>
    <div class="pill-info" id="conn-detail">user@host • :1080</div>

    <button class="md-btn danger" onclick="disconnectSSH(event)">
      Putuskan Koneksi
    </button>
  </div>
</div>

<!-- MATERIAL POP-UP DIALOG PASSWORD -->
<div id="modal-password" class="modal-backdrop">
  <div class="modal-dialog">
    <div class="modal-title">Autentikasi SSH</div>
    <div class="modal-desc" id="modal-target">Masukkan password server</div>
    <div class="md-field" style="margin-bottom: 10px;">
      <input type="password" id="password-input" placeholder=" " onkeydown="if(event.key==='Enter') submitConnect()" />
      <label for="password-input">Password</label>
    </div>
    <div class="modal-actions">
      <button class="btn-text" onclick="closePasswordModal()">Batal</button>
      <button class="md-btn btn-small" onclick="submitConnect()">Masuk</button>
    </div>
  </div>
</div>

<!-- SNACKBAR NOTIFIKASI -->
<div id="snackbar" class="snackbar">Pesan notifikasi</div>

<script>
  // Efek Material Ripple saat tombol diklik
  document.querySelectorAll('.md-btn').forEach(btn => {
    btn.addEventListener('click', function(e) {
      const circle = document.createElement('span');
      const diameter = Math.max(this.clientWidth, this.clientHeight);
      const radius = diameter / 2;
      const rect = this.getBoundingClientRect();
      circle.style.width = circle.style.height = `${diameter}px`;
      circle.style.left = `${e.clientX - rect.left - radius}px`;
      circle.style.top = `${e.clientY - rect.top - radius}px`;
      circle.classList.add('ripple');
      const old = this.querySelector('.ripple');
      if (old) old.remove();
      this.appendChild(circle);
    });
  });

  // Muat config tersimpan saat halaman siap
  window.addEventListener('pywebviewready', async () => {
    const cfg = await pywebview.api.get_config();
    if (cfg.username) document.getElementById('username').value = cfg.username;
    if (cfg.host) document.getElementById('host').value = cfg.host;
  });

  function showToast(msg) {
    const sb = document.getElementById('snackbar');
    sb.textContent = msg;
    sb.classList.add('show');
    setTimeout(() => sb.classList.remove('show'), 3200);
  }

  function openPasswordModal() {
    const user = document.getElementById('username').value.trim();
    const host = document.getElementById('host').value.trim();
    if (!user || !host) {
      showToast("Username dan Host wajib diisi!");
      return;
    }
    document.getElementById('modal-target').textContent = `Password untuk ${user}@${host}`;
    const passInput = document.getElementById('password-input');
    passInput.value = "";
    document.getElementById('modal-password').classList.add('active');
    setTimeout(() => passInput.focus(), 150);
  }

  function closePasswordModal() {
    document.getElementById('modal-password').classList.remove('active');
  }

  async function submitConnect() {
    const user = document.getElementById('username').value.trim();
    const host = document.getElementById('host').value.trim();
    const pass = document.getElementById('password-input').value;

    closePasswordModal();
    setLoading(true);

    const res = await pywebview.api.connect_ssh(user, host, pass);
    setLoading(false);

    if (res.status === "ok") {
      switchToConnected(user, host);
    } else {
      showToast(res.message || "Gagal terhubung");
    }
  }

  function setLoading(isLoading) {
    const btn = document.getElementById('btn-connect');
    btn.disabled = isLoading;
    btn.innerHTML = isLoading
      ? `<div class="spinner"></div><span>Menghubungkan...</span>`
      : `<span>Connect</span>`;
  }

  function switchToConnected(user, host) {
    document.getElementById('conn-detail').textContent = `${user}@${host} • 127.0.0.1:1080`;
    document.getElementById('view-input').classList.add('hidden');
    document.getElementById('view-connected').classList.remove('hidden');

    const pulseBox = document.getElementById('pulse-box');
    pulseBox.classList.remove('animate-check');
    void pulseBox.offsetWidth; // trigger reflow
    pulseBox.classList.add('animate-check');
  }

  function switchToInput(reason) {
    document.getElementById('view-connected').classList.add('hidden');
    document.getElementById('view-input').classList.remove('hidden');
    setLoading(false);
    if (reason) showToast(reason);
  }

  async function disconnectSSH() {
    await pywebview.api.disconnect_ssh();
    switchToInput("Koneksi diputuskan");
  }

  // Dipanggil dari Python jika koneksi putus mendadak
  window.onUnexpectedDisconnect = function(reason) {
    switchToInput(reason);
  };
</script>
</body>
</html>
"""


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
        while self.running:
            if not self.transport.is_active():
                self.stop()
                self.on_disconnect("Koneksi ke server terputus!")
                break
            time.sleep(2)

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
        try:
            header = client_sock.recv(2)
            if not header or header[0] != 0x05:
                client_sock.close()
                return
            nmethods = header[1]
            client_sock.recv(nmethods)
            client_sock.sendall(b"\x05\x00")

            req = client_sock.recv(4)
            if not req or req[1] != 0x01:
                client_sock.close()
                return

            atyp = req[3]
            if atyp == 0x01:
                addr = socket.inet_ntoa(client_sock.recv(4))
            elif atyp == 0x03:
                domain_len = client_sock.recv(1)[0]
                addr = client_sock.recv(domain_len).decode("utf-8")
            elif atyp == 0x04:
                addr = socket.inet_ntop(socket.AF_INET6, client_sock.recv(16))
            else:
                client_sock.close()
                return

            port = int.from_bytes(client_sock.recv(2), "big")
            chan = self.transport.open_channel(
                "direct-tcpip", (addr, port), ("127.0.0.1", self.port)
            )
            if chan is None:
                client_sock.sendall(b"\x05\x05\x00\x01\x00\x00\x00\x00\x00\x00")
                client_sock.close()
                return

            client_sock.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")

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


class BackendAPI:

    def __init__(self):
        self.ssh_client = None
        self.forward_server = None
        self.window = None

    def get_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"username": "", "host": ""}

    def save_config(self, username, host):
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump({"username": username, "host": host}, f)
        except Exception:
            pass

    def connect_ssh(self, user, host, password):
        self.save_config(user, host)
        try:
            if ":" in host:
                hostname, port_str = host.split(":", 1)
                port = int(port_str)
            else:
                hostname, port = host, 22

            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(
                hostname=hostname,
                port=port,
                username=user,
                password=password,
                timeout=10,
            )

            transport = client.get_transport()
            transport.set_keepalive(15)

            self.ssh_client = client
            self.forward_server = ForwardServer(
                SOCKS_PORT, transport, self._on_unexpected_disconnect
            )
            self.forward_server.start()
            return {"status": "ok"}

        except paramiko.AuthenticationException:
            return {"status": "error", "message": "Password salah!"}
        except Exception as e:
            return {"status": "error", "message": f"Gagal: {str(e)}"}

    def disconnect_ssh(self):
        self._cleanup()
        return {"status": "disconnected"}

    def _on_unexpected_disconnect(self, reason):
        self._cleanup()
        if self.window:
            safe_reason = json.dumps(reason)
            self.window.evaluate_js(
                f"window.onUnexpectedDisconnect({safe_reason})"
            )

    def _cleanup(self):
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
    api = BackendAPI()
    window = webview.create_window(
        "SSH SOCKS5 Tunnel",
        html=HTML_UI,
        js_api=api,
        width=360,
        height=430,
        resizable=False,
    )
    api.window = window
    webview.start()
