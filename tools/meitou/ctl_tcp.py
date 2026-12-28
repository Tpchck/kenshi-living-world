"""Tiny TCP loopback client for Meitou v0.51+ --control-port.

Usage (CLI, used by run.sh):
  python -I -X utf8 tools/meitou/ctl_tcp.py <port> <timeout_s> <command...>
"""
from __future__ import annotations

import json
import re
import socket
import sys
import time
from pathlib import Path


def find_meitou_exe(root: Path | None = None) -> Path:
    """Resolve MeitouClient.exe from KMM_Meitou.csproj pin, falling back to latest state/meitou_bin/v*."""
    base = root if root is not None else Path(__file__).resolve().parents[2]
    csproj_path = base / "meitou" / "KMM_Meitou" / "KMM_Meitou.csproj"
    if csproj_path.exists():
        text = csproj_path.read_text(encoding="utf-8")
        m = re.search(r"meitou_bin[\\/]+(v[\d.]+)[\\/]+", text)
        if m:
            ver = m.group(1)
            vdir = base / "state" / "meitou_bin" / ver
            if vdir.is_dir():
                for cand in sorted(vdir.glob("Meitou-*-win-x64/MeitouClient.exe")):
                    return cand
    bin_root = base / "state" / "meitou_bin"
    if bin_root.is_dir():
        cands = sorted(bin_root.glob("v*/Meitou-*-win-x64/MeitouClient.exe"))
        if cands:
            return cands[-1]
    raise FileNotFoundError(f"MeitouClient.exe not found under {bin_root}")


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TcpCtlClient:
    def __init__(self, port: int, host: str = "127.0.0.1"):
        self.host = host
        self.port = port
        self.seq = time.time_ns()
        self._sock: socket.socket | None = None
        self._buf = b""
        self.ever_connected = False
        self.disconnected = False

    def _connect(self, deadline: float) -> bool:
        if self._sock is not None:
            return True
        if self.disconnected:
            return False
        while time.time() < deadline:
            try:
                s = socket.create_connection((self.host, self.port), timeout=1.0)
                s.settimeout(0.25)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self._sock = s
                self.ever_connected = True
                return True
            except OSError:
                if self.ever_connected:
                    self.disconnected = True
                    return False
                time.sleep(0.1)
        return False

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
            self._buf = b""

    def send_raw(self, cmd: str, wait: float = 45.0) -> str | None:
        self.seq += 1
        cid = str(self.seq)
        deadline = time.time() + wait
        if not self._connect(deadline):
            return None
        assert self._sock is not None
        payload = f"{cid} {cmd}\n".encode("utf-8")
        try:
            self._sock.sendall(payload)
        except OSError:
            self.close()
            self.disconnected = True
            return None
        key = f'{{"id":{cid},'.encode("utf-8")
        key_str = f'{{"id":"{cid}",'.encode("utf-8")
        while time.time() < deadline:
            try:
                chunk = self._sock.recv(65536)
                if not chunk:
                    self.close()
                    self.disconnected = True
                    return None
                self._buf += chunk
            except socket.timeout:
                pass
            except OSError:
                self.close()
                self.disconnected = True
                return None
            while b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                if line.startswith(key) or line.startswith(key_str):
                    return line.decode("utf-8", errors="replace").strip()
        return None

    def send(self, cmd: str, wait: float = 45.0, show: bool = False):
        line = self.send_raw(cmd, wait=wait)
        if not line:
            print(f"> {cmd} | timeout {wait}s", flush=True)
            return None
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            print(f"> {cmd} | bad json: {line[:180]}", flush=True)
            return None
        if show or not r.get("ok"):
            print(f"> {cmd} | {line[:240]}", flush=True)
        return r.get("data") if r.get("ok") else None


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("usage: ctl_tcp.py <port> <timeout_s> <command...>", file=sys.stderr)
        return 2
    port = int(argv[0])
    timeout = float(argv[1])
    cmd = " ".join(argv[2:])
    c = TcpCtlClient(port)
    try:
        line = c.send_raw(cmd, wait=timeout)
    finally:
        c.close()
    if line is None:
        return 2
    print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
