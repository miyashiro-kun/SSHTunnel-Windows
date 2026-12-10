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

HTML_UI = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<title>SSH Tunnel</title>
<style>
  :root {
    --primary: #2563eb; --primary-h: #1d4ed8; --surface: #ffffff;
    --bg: #f1f5f9; --text: #0f172a; --muted: #64748b;
    --success: #10b981; --danger: #ef4444; --border: #cbd5e1;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', sans-serif; user-select: none; }
  body { background: var(--bg); color: var(--text); height: 100vh; display: flex; align-items: center; justify-content: center; overflow: hidden; }
  .card { background: var(--surface); width: 100%; height: 100%; padding: 28px 26px; display: flex; flex-direction: column; justify-content: center; position: relative; }
  .header { text-align: center; margin-bottom: 24px; }
  .badge { width: 48px; height: 48px; background: #eff6ff; color: var(--primary); border-radius: 16px; display: inline-flex; align-items: center; justify-content: center; margin-bottom: 10px; box-shadow: 0 4px 12px rgba(37,99,235,0.12); transition: transform 0.3s cubic-bezier(0.34,1.56,0.64,1); }
  .badge:hover { transform: scale(1.08) rotate(-4deg); }
  h2 { font-size: 19px; font-weight: 700; }
  .sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .field { position: relative; margin-bottom: 18px; }
  .field input { width: 100%; padding: 14px; font-size: 14px; border: 1.5px solid var(--border); border-radius: 12px; outline: none; background: transparent; color: var(--text); transition: 0.2s; }
  .field input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px rgba(37,99,235,0.15); }
  .field label { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); background: var(--surface); padding: 0 6px; color: var(--muted); font-size: 14px; pointer-events: none; transition: 0.2s; }
  .field input:focus ~ label, .field input:not(:placeholder-shown) ~ label { top: 0; font-size: 11px; font-weight: 600; color: var(--primary); }
  .btn { position: relative; overflow: hidden; width: 100%; padding: 13px; border: none; border-radius: 12px; background: var(--primary); color: #fff; font-size: 14px; font-weight: 600; cursor: pointer; box-shadow: 0 4px 14px rgba(37,99,235,0.3); transition: 0.2s; display: flex; align-items: center; justify-content: center; gap: 8px; }
  .btn:hover { background: var(--primary-h); }
  .btn:active { transform: scale(0.98); }
  .btn:disabled { background: #94a3b8; box-shadow: none; cursor: not-allowed; }
  .btn.danger { background: #fee2e2; color: var(--danger); box-shadow: none; }
  .btn.danger:hover { background: #fecaca; }
  span.ripple { position: absolute; border-radius: 50%; transform: scale(0); animation: ripple 0.6s linear; background: rgba(255,255,255,0.45); pointer-events: none; }
  @keyframes ripple { to { transform: scale(4); opacity: 0; } }
  .view { transition: opacity 0.35s ease, transform 0.35s cubic-bezier(0.22,1,0.36,1); }
  .view.hidden { opacity: 0; pointer-events: none; position: absolute; transform: translateY(16px) scale(0.97); }
  .conn-view { text-align: center; }
  .pulse-box { position: relative; width: 84px; height: 84px; margin: 0 auto 18px; display: flex; align-items: center; justify-content: center; }
  .ring { position: absolute; width: 100%; height: 100%; border-radius: 50%; background: rgba(16,185,129,0.25); animation: pulse 2s infinite; }
  .ring:nth-child(2) { animation-delay: 0.7s; }
  @keyframes pulse { 0% { transform: scale(0.75); opacity: 0.9; } 100% { transform: scale(1.65); opacity: 0; } }
  .check-circle { position: relative; width: 68px; height: 68px; background: var(--success); border-radius: 50%; display: flex; align-items: center; justify-content: center; box-shadow: 0 8px 20px rgba(16,185,129,0.35); z-index: 2; }
  .check-svg { width: 34px; height: 34px; stroke: #fff; stroke-width: 3.5; stroke-linecap: round; stroke-linejoin: round; fill: none; }
  .check-path { stroke-dasharray: 48; stroke-dashoffset: 48; }
  .animate-check .check-path { animation: draw 0.5s 0.15s forwards; }
  @keyframes draw { to { stroke-dashoffset: 0; } }
  .status-title { font-size: 20px; font-weight: 700; color: var(--success); margin-bottom: 4px; }
  .pill { display: inline-block; background: #f1f5f9; padding: 6px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 24px; }
  .backdrop { position: fixed; inset: 0; background: rgba(15,23,42,0.45); backdrop-filter: blur(4px); display: flex; align-items: center; justify-content: center; opacity: 0; pointer-events: none; transition: 0.25s; z-index: 50; padding: 20px; }
  .backdrop.active { opacity: 1; pointer-events: auto; }
  .dialog { background: var(--surface); width: 100%; max-width: 290px; border-radius: 20px; padding: 22px; box-shadow: 0 20px 35px rgba(0,0,0,0.2); transform: scale(0.88) translateY(10px); transition: 0.28s cubic-bezier(0.34,1.56,0.64,1); }
  .backdrop.active .dialog { transform: scale(1) translateY(0); }
  .m-title { font-size: 16px; font-weight: 700; margin-bottom: 6px; }
  .m-desc { font-size: 12.5px; color: var(--muted); margin-bottom: 16px; }
  .m-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; }
  .btn-text { background: transparent; border: none; padding: 8px 14px; border-radius: 10px; font-size: 13px; font-weight: 600; color: var(--muted); cursor: pointer; }
  .btn-text:hover { background: #f1f5f9; }
  .btn-sm { padding: 8px 16px; width: auto; font-size: 13px; border-radius: 10px; }
  .spinner { width: 16px; height: 16px; border: 2.5px solid rgba(255,255,255,0.35); border-top-color: #fff; border-radius: 50%; animation: spin 0.7s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .toast { position: fixed; bottom: 14px; left: 50%; transform: translateX(-50%) translateY(60px); background: #1e293b; color: #fff; padding: 10px 16px; border-radius: 10px; font-size: 12px; box-shadow: 0 8px 20px rgba(0,0,0,0.2); transition: 0.3s cubic-bezier(0.34,1.56,0.64,1); z-index: 100; max-width: 90%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .toast.show { transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>
<div class="card">
  <div id="v-in" class="view">
    <div class="header">
      <div class="badge"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg></div>
      <h2>SSH SOCKS5 Tunnel</h2>
      <div class="sub">Port Lokal 127.0.0.1:1080</div>
    </div>
    <div class="field"><input type="text" id="user" placeholder=" " autocomplete="off"><label>Username</label></div>
    <div class="field"><input type="text" id="host" placeholder=" " autocomplete="off"><label>Host / IP Server</label></div>
    <button id="btn-conn" class="btn" onclick="openModal()"><span>Connect</span></button>
  </div>
  <div id="v-ok" class="view conn-view hidden">
    <div class="pulse-box" id="p-box">
      <div class="ring"></div><div class="ring"></div>
      <div class="check-circle"><svg class="check-svg" viewBox="0 0 36 36"><path class="check-path" d="M8 18.5 L15 25.5 L28 11.5"/></svg></div>
    </div>
    <div class="status-title">Terkoneksi</div>
    <div class="pill" id="detail">user@host • :1080</div>
    <button class="btn danger" onclick="doDisconnect()">Putuskan Koneksi</button>
  </div>
</div>
<div id="modal" class="backdrop">
  <div class="dialog">
    <div class="m-title">Autentikasi SSH</div>
    <div class="m-desc" id="m-target">Masukkan password</div>
    <div class="field" style="margin-bottom:10px"><input type="password" id="pass" placeholder=" " onkeydown="if(event.key==='Enter')doConnect()"><label>Password</label></div>
    <div class="m-actions">
      <button class="btn-text" onclick="closeModal()">Batal</button>
      <button class="btn btn-sm" onclick="doConnect()">Masuk</button>
    </div>
  </div>
</div>
<div id="toast" class="toast"></div>
<script>
  document.querySelectorAll('.btn').forEach(b => b.addEventListener('click', e => {
    const c = document.createElement('span'), d = Math.max(b.clientWidth, b.clientHeight), r = b.getBoundingClientRect();
    c.style.width = c.style.height = d + 'px'; c.style.left = (e.clientX - r.left - d/2) + 'px'; c.style.top = (e.clientY - r.top - d/2) + 'px';
    c.className = 'ripple'; const o = b.querySelector('.ripple'); if (o) o.remove(); b.appendChild(c);
  }));
  window.addEventListener('pywebviewready', async () => {
    const c = await pywebview.api.get_config();
    if (c.username) document.getElementById('user').value = c.username;
    if (c.host) document.getElementById('host').value = c.host;
  });
  function toast(m) {
    const t = document.getElementById('toast'); t.textContent = m; t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 3200);
  }
  function openModal() {
    const u = document.getElementById('user').value.trim(), h = document.getElementById('host').value.trim();
    if (!u || !h) return toast("Username dan Host wajib diisi!");
    document.getElementById('m-target').textContent = `Password untuk ${u}@${h}`;
    const p = document.getElementById('pass'); p.value = "";
    document.getElementById('modal').classList.add('active');
    setTimeout(() => p.focus(), 150);
  }
  function closeModal() { document.getElementById('modal').classList.remove('active'); }
  function setLoad(l) {
    const b = document.getElementById('btn-conn'); b.disabled = l;
    b.innerHTML = l ? '<div class="spinner"></div><span>Menghubungkan...</span>' : '<span>Connect</span>';
  }
  function doConnect() {
    const u = document.getElementById('user').value.trim(), h = document.getElementById('host').value.trim(), p = document.getElementById('pass').value;
    closeModal(); setLoad(true);
    pywebview.api.start_connect_ssh(u, h, p);
  }
  window.onConnectResult = (res, u, h) => {
    setLoad(false);
    if (res.status === "ok") {
      document.getElementById('detail').textContent = `${u}@${h} • 127.0.0.1:1080`;
      document.getElementById('v-in').classList.add('hidden');
      document.getElementById('v-ok').classList.remove('hidden');
      const pb = document.getElementById('p-box'); pb.classList.remove('animate-check'); void pb.offsetWidth; pb.classList.add('animate-check');
    } else toast(res.message || "Gagal terhubung");
  };
  function toInput(r) {
    document.getElementById('v-ok').classList.add('hidden');
    document.getElementById('v-in').classList.remove('hidden');
    setLoad(false); if (r) toast(r);
  }
  function doDisconnect() { pywebview.api.disconnect_ssh(); toInput("Koneksi diputuskan"); }
  window.onUnexpectedDisconnect = r => toInput(r);
</script>
</body>
</html>"""


class ForwardServer:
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
                threading.Thread(target=self._handle_socks5, args=(client_sock,), daemon=True).start()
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
            client_sock.recv(header[1])
            client_sock.sendall(b"\x05\x00")
            req = client_sock.recv(4)
            if not req or req[1] != 0x01:
                client_sock.close()
                return
            atyp = req[3]
            if atyp == 0x01:
                addr = socket.inet_ntoa(client_sock.recv(4))
            elif atyp == 0x03:
                addr = client_sock.recv(client_sock.recv(1)[0]).decode("utf-8")
            elif atyp == 0x04:
                addr = socket.inet_ntop(socket.AF_INET6, client_sock.recv(16))
            else:
                client_sock.close()
                return
            port = int.from_bytes(client_sock.recv(2), "big")
            chan = self.transport.open_channel("direct-tcpip", (addr, port), ("127.0.0.1", self.port))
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

    def start_connect_ssh(self, user, host, password):
        threading.Thread(target=self._connect_worker, args=(user, host, password), daemon=True).start()
        return True

    def _connect_worker(self, user, host, password):
        self.save_config(user, host)
        self._cleanup()
        try:
            if ":" in host:
                hostname, port_str = host.split(":", 1)
                port = int(port_str)
            else:
                hostname, port = host, 22

            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(hostname=hostname, port=port, username=user, password=password, timeout=10)

            transport = client.get_transport()
            transport.set_keepalive(15)

            self.ssh_client = client
            self.forward_server = ForwardServer(SOCKS_PORT, transport, self._on_unexpected_disconnect)
            self.forward_server.start()
            res = {"status": "ok"}
        except paramiko.AuthenticationException:
            res = {"status": "error", "message": "Password salah!"}
        except Exception as e:
            res = {"status": "error", "message": f"Gagal: {str(e)}"}

        if self.window:
            self.window.evaluate_js(
                f"window.onConnectResult({json.dumps(res)}, {json.dumps(user)}, {json.dumps(host)})"
            )

    def disconnect_ssh(self):
        threading.Thread(target=self._cleanup, daemon=True).start()
        return True

    def _on_unexpected_disconnect(self, reason):
        self._cleanup()
        if self.window:
            self.window.evaluate_js(f"window.onUnexpectedDisconnect({json.dumps(reason)})")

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
    webview.start(gui="edgechromium")
