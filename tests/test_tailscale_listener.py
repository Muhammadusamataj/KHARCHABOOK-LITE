"""Disposable check for the opt-in Tailscale listener.

Binds a local loopback alias instead of a real tailnet address, then asserts the
existing Host gate accepts only that address. No user data is touched.
"""
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tailscale_phone.py'
PY = sys.executable


def _free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _get(port, host, path='/health'):
    c = http.client.HTTPConnection('127.0.0.2', port, timeout=5)
    try:
        c.request('GET', path, headers={'Host': host})
        r = c.getresponse()
        return r.status, r.read().decode('utf-8', 'replace')
    finally:
        c.close()


def test_tailscale_listener_uses_the_existing_host_gate():
    with tempfile.TemporaryDirectory(prefix='kb-tailscale-') as home:
        Path(home, 'settings.json').write_text(json.dumps({'lan': {'enabled': True}}), encoding='utf-8')
        port = _free_port()
        env = dict(os.environ, KHARCHABOOK_HOME=home)
        proc = subprocess.Popen(
            [PY, '-B', str(SCRIPT), '--ip', '127.0.0.2', '--port', str(port), '--allow-any'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
        )
        try:
            line = ''
            deadline = time.time() + 15
            while time.time() < deadline:
                line = proc.stdout.readline().strip()
                if line.startswith('TAILSCALE_BASE='):
                    break
                if proc.poll() is not None:
                    raise AssertionError('listener exited: ' + proc.stderr.read())
            assert line == f'TAILSCALE_BASE=http://127.0.0.2:{port}', line
            assert _get(port, f'127.0.0.2:{port}')[0] == 200
            assert _get(port, 'not-this-pc.example')[0] == 403
            sync_status, sync_body = _get(port, f'127.0.0.2:{port}', '/api/sync')
            assert sync_status in (400, 403, 404, 405), (sync_status, sync_body)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def test_pairing_code_carries_the_tailscale_address():
    with tempfile.TemporaryDirectory(prefix='kb-tailscale-pair-') as home:
        Path(home, 'settings.json').write_text(json.dumps({'lan': {'enabled': True}}), encoding='utf-8')
        port = _free_port()
        env = dict(os.environ, KHARCHABOOK_HOME=home)
        proc = subprocess.run(
            [PY, '-B', str(SCRIPT), '--ip', '127.0.0.2', '--port', str(port), '--allow-any', '--pair'],
            capture_output=True, text=True, env=env, timeout=20,
        )
        assert proc.returncode == 0, proc.stderr
        code = [line.split('=', 1)[1] for line in proc.stdout.splitlines() if line.startswith('PAIRING_CODE=')][0]
        parts = code.split('|')
        assert parts[0] == 'kbpair1'
        assert re.match(r'^\d+\.\d+\.\d+\.\d+:\d+$', parts[2]), parts[2]
        assert parts[5] == f'127.0.0.2:{port}'
        assert (Path(home) / 'tailscale-pair.svg').is_file(), proc.stdout


if __name__ == '__main__':
    test_tailscale_listener_uses_the_existing_host_gate()
    test_pairing_code_carries_the_tailscale_address()
    print('PASS tailscale listener host gate and pairing code')
