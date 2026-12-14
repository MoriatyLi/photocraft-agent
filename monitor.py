"""Optional read-only PhotoCraft monitor. No desktop capture, editor RPC or remote binding.

Editor opt-in: PHOTOCRAFT_MONITOR=1; additionally PHOTOCRAFT_MONITOR_IMAGES=1
for downscaled engine renders. Launch separately: python monitor.py SESSION_DIR
[--images] [--port 0]. Set a temporary passphrase at the prompt, then enter it
on the loopback page. Only use the editor's own private session directory.
"""
import argparse
import base64
import ctypes
import getpass
import io
import json
import os
import secrets
import stat
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_FILE = "monitor.snapshot"
_MAX = 6 << 20
_KINDS = {"Pixel", "Smart Object", "Group", "Adjustment", "Text", "Shape", "Fill"}


def _storage(data, *, decrypt=False):
    if os.name != "nt":
        return data  # owner-only files checked at open on POSIX
    from ctypes import wintypes as wt

    class Blob(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("data", ctypes.c_void_p)]

    buf = ctypes.create_string_buffer(data)
    src, dest = Blob(len(data), ctypes.addressof(buf)), Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    free = ctypes.WinDLL("kernel32", use_last_error=True).LocalFree
    free.argtypes, free.restype = [ctypes.c_void_p], ctypes.c_void_p
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    operation.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(Blob)]
    operation.restype = wt.BOOL
    # CRYPTPROTECT_UI_FORBIDDEN; never use CRYPTPROTECT_LOCAL_MACHINE.
    if not operation(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dest)):
        raise OSError("Current account cannot access this snapshot")
    try:
        return ctypes.string_at(dest.data, dest.size)
    finally:
        free(dest.data)


def _directory(root):
    root = Path(root).absolute()
    if not root.is_dir() or root.resolve(strict=True) != root:
        raise ValueError("Expected an unlinked session directory")
    if os.name != "nt" and (root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o022):
        raise ValueError("Session directory must belong to this user and deny others write access")
    return root


def _number(n):
    return n if type(n) is int and 0 <= n < 2**63 else None


def _box(value):
    if isinstance(value, list) and len(value) == 4 and all(_number(n) is not None for n in value):
        return value


def _summary(info):
    layers = []
    for row in info["layers"][:128]:
        kind = row.get("kind")
        layers.append({"id": _number(row.get("id")), "kind": kind if kind in _KINDS else "Layer",
                       "mask": row.get("hasMask") is True, "vector": row.get("hasVectorMask") is True,
                       "filters": len(row.get("smartFilters") or [])})
    return {"revision": _number(info["revision"]), "width": _number(info["width"]),
            "height": _number(info["height"]), "layer": _number(info.get("layer")),
            "layers": layers, "layer_count": len(info["layers"]),
            "selection": _box(info.get("selectionBounds")), "changed": _box(info.get("changed_xywh")),
            "warnings": len(info.get("warnings") or []), "observed_at": time.time()}


def _preview(image):
    # Auxiliary visualization only; never persist source metadata or pass pixels back to the engine.
    tile = image.copy()
    tile.thumbnail((640, 640))
    tile.info.clear()
    out = io.BytesIO()
    tile.save(out, format="PNG")
    return base64.b64encode(out.getvalue()).decode("ascii")


def publish(root, info, current=None, previous=None):
    """Best-effort local publication; returns False if disabled or unavailable."""
    if os.environ.get("PHOTOCRAFT_MONITOR") != "1":
        return False
    temp = None
    try:
        root = _directory(root)
        data = _summary(info)
        if os.environ.get("PHOTOCRAFT_MONITOR_IMAGES") == "1":
            for name, frame in (("before", previous), ("after", current)):
                if frame is not None:
                    data[name] = _preview(frame)
        raw = _storage(json.dumps(data, allow_nan=False).encode())
        if len(raw) > _MAX:
            return False
        with tempfile.NamedTemporaryFile(mode="wb", dir=root, delete=False) as f:
            temp = Path(f.name)
            f.write(raw)
        os.replace(temp, root / _FILE)
        return True
    except Exception:
        return False  # Observer faults must never break a successful engine observation.
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def _load(root, images):
    path = _directory(root) / _FILE
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError("No regular snapshot")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > _MAX:
            raise ValueError("Invalid snapshot")
        if os.name != "nt" and (st.st_uid != os.getuid() or st.st_mode & 0o077):
            raise ValueError("Private snapshot required")
        raw = f.read(_MAX + 1)
    if len(raw) > _MAX:
        raise ValueError("Oversized snapshot")
    data = json.loads(_storage(raw, decrypt=True))
    if not images:
        data.pop("before", None)
        data.pop("after", None)
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode()


_PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PhotoCraft · 只读监看</title>
<style nonce="NONCE">
:root{color-scheme:dark;background:#111416;color:#e8ecea;font:16px/1.6 system-ui,sans-serif}
body{margin:4vh auto;padding:0 5vw;max-width:1120px}h1{font-size:1.5rem;margin:.4em 0}
b,small{color:#a3d6c2}small{letter-spacing:.1em}p{color:#aebdc0}figure{margin:0}
#pair{display:grid;gap:1em;grid-template-columns:repeat(auto-fit,minmax(min(295px,100%),1fr))}
img{width:100%;max-height:60vh;object-fit:contain;background:#090a0a}
ul{padding-left:1em}input,button{padding:.65em;border-radius:.5em;border:1px solid #56656a}
button{background:#a3d6c2;color:#10281d}figcaption{padding:.4em 0}#state{font-variant-numeric:tabular-nums}
</style>
<small>PHOTOCRAFT &nbsp; / &nbsp; LOCAL OBSERVER</small><h1>编辑监看 · 只读</h1>
<form id="auth" autocomplete="off"><label>临时口令 <input id="key" type="password" required autocomplete="off"></label>
<button>连接</button></form><p id="state">仅显示最后一次成功观察。关闭页面不会停止编辑。</p>
<section id="panel" hidden><b id="rev"></b><p id="stats"></p><div id="pair"></div>
<h2>图层</h2><ul id="layers"></ul></section>
<script nonce="NONCE">
const $=id=>document.getElementById(id), auth=$('auth'), panel=$('panel'); let secret='',last=0;
function render(s){
 $('state').textContent='最后成功观察 · '+new Date(s.observed_at*1000).toLocaleTimeString()+
 ' · '+Math.max(0,Math.floor(Date.now()/1000-s.observed_at))+' 秒前';
 if(last===s.observed_at)return;
 last=s.observed_at;
 $('rev').textContent='Revision '+s.revision+'    ·    '+s.width+' × '+s.height+'    ·    提醒 '+s.warnings;
 $('stats').textContent='变化范围（预览 xywh） '+(s.changed||'—')+'    ·    选区（原图 xywh） '+(s.selection||'—');
 $('pair').replaceChildren();
 for(const [key,caption] of [['before','上次观察'],['after','本次观察']]){
   if(!s[key])continue;
   const fig=document.createElement('figure'),img=document.createElement('img'),cap=document.createElement('figcaption');
   img.src='data:image/png;base64,'+s[key];img.alt=cap.textContent=caption;fig.append(img,cap);$('pair').append(fig)
 }
 if(!s.after)$('pair').textContent='仅元数据 · 画面回传未启用';
 $('layers').replaceChildren();
 for(const l of s.layers){
   const item=document.createElement('li');
   item.textContent=(l.id===s.layer?'● ':'')+'#'+l.id+' '+l.kind+(l.mask?' · 蒙版':'')+(l.vector?' · 矢量蒙版':'')+(l.filters?' · 智能滤镜 '+l.filters:'');
   $('layers').append(item)
 }
 if(s.layer_count>s.layers.length)$('layers').append('仅列出前 '+s.layers.length+' 个顶层项目');
}
async function poll(){
 try{
  const r=await fetch('/snapshot',{headers:{Authorization:'Bearer '+secret},cache:'no-store',redirect:'error'});
  if(r.status===403){secret='';auth.hidden=false;$('state').textContent='口令无效';panel.hidden=true;return}
  if(!r.ok)throw Error();
  const s=await r.json();render(s);panel.hidden=false;auth.hidden=true
 }catch{panel.hidden=true;$('state').textContent='暂未收到有效观察，正在重试…'}
 if(secret)setTimeout(poll,1500)
}
auth.onsubmit=e=>{e.preventDefault();if(auth.hidden)return;secret=btoa(String.fromCharCode(...new TextEncoder().encode($('key').value)));$('key').value='';auth.hidden=true;poll()};
</script></html>"""


def viewer(root, passphrase, *, images=False, port=0):
    root = _directory(root)
    if not 12 <= len(passphrase) <= 128:
        raise ValueError("Use a temporary passphrase of 12–128 characters")
    authorization = b"Bearer " + base64.b64encode(passphrase.encode())

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # No request, header or URL logs.

        def _send(self, status, data=b"", mime="text/plain", nonce=None):
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            csp = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            if nonce:
                csp += f"; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; img-src data:"
            self.send_header("Content-Security-Policy", csp)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            host = f"127.0.0.1:{self.server.server_port}"
            if (self.headers.get_all("Host") != [host] or
                    self.headers.get("Origin", "http://" + host) != "http://" + host):
                return self._send(403)
            if self.path == "/":
                nonce = secrets.token_urlsafe(16)
                return self._send(200, _PAGE.replace("NONCE", nonce).encode(), "text/html", nonce)
            if self.path != "/snapshot":
                return self._send(404)
            token = self.headers.get("Authorization", "").encode("latin1")
            if not secrets.compare_digest(token, authorization):
                return self._send(403)
            try:
                data = _load(root, images)
            except (ValueError, OSError, AttributeError, TypeError, RecursionError):
                return self._send(503)
            self._send(200, data, "application/json")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local read-only PhotoCraft observation monitor")
    parser.add_argument("session", type=Path)
    parser.add_argument("--images", action="store_true", help="Show explicitly opted-in previews")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.error("Run interactively; do not pipe a password.")
    with viewer(args.session, getpass.getpass("Temporary monitor passphrase (12-128 chars): "),
                images=args.images, port=args.port) as server:
        print(f"PhotoCraft read-only: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
