#!/usr/bin/env python3
"""Optional Tailscale listener for KharchaBook Lite phone sync.

Put this file next to app.py in the Windows source and run it with the same
Python that normally runs KharchaBook. It opens a second HTTP listener bound
ONLY to this computer's Tailscale address and reuses app.Handler. The sealed
sync protocol, pairing, permissions, vouchers, receipts and audit rules are
unchanged. Phone Access must already be enabled in Settings.

This is opt-in: without this script nothing is exposed outside the local Wi-Fi.
No data is rewritten and no settings file is modified by this script.
"""
import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# Tailscale's CGNAT range is 100.64.0.0/10 (100.64.0.0 - 100.127.255.255).
TAILNET = re.compile(r'^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}$')


def tailscale_ip():
    """Read the PC's tailnet IPv4 from Tailscale, or from KHARCHABOOK_TAILSCALE_IP."""
    manual = os.environ.get('KHARCHABOOK_TAILSCALE_IP', '').strip()
    if manual:
        return manual
    exe = shutil.which('tailscale')
    if not exe:
        candidate = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Tailscale' / 'tailscale.exe'
        exe = str(candidate) if candidate.is_file() else None
    if not exe:
        return None
    try:
        out = subprocess.run([exe, 'ip', '-4'], capture_output=True, text=True, timeout=5)
        for line in out.stdout.splitlines():
            value = line.strip()
            if TAILNET.match(value):
                return value
    except Exception:
        pass
    return None


def main():
    ap = argparse.ArgumentParser(description='KharchaBook Lite Tailscale phone-sync listener')
    ap.add_argument('--ip', help="Tailscale IPv4 (default: tailscale ip -4)")
    ap.add_argument('--port', type=int, help='Port (default: the app phone-access port)')
    ap.add_argument('--allow-any', action='store_true', help='Local tests only: bind a non-tailnet address')
    ap.add_argument('--pair', action='store_true', help='Print a one-time QR/code that also carries this Tailscale address')
    args = ap.parse_args()

    ip = (args.ip or tailscale_ip() or '').strip()
    if not ip:
        print('No Tailscale address found. Install Tailscale or set KHARCHABOOK_TAILSCALE_IP.', file=sys.stderr)
        return 2
    if not args.allow_any and not TAILNET.match(ip):
        print('Refusing to bind a non-Tailscale address. Use --allow-any only in local tests.', file=sys.stderr)
        return 2

    import app
    app.setup()
    if not (app.load_settings().get('lan') or {}).get('enabled'):
        print('Phone Access is turned off. Enable it in Settings > Phone Access first.', file=sys.stderr)
        return 3
    port = args.port or app.MAIN['port']
    if args.pair:
        offer = app.SYNC.pair_start()
        name = re.sub(r'[^\w .-]', '', socket.gethostname())[:40]
        lan = app.local_ip() or ip
        lan_address = f'{lan}:{port}'
        tail_address = f'{ip}:{port}'
        # One scan carries both addresses: p[2] is the local Wi-Fi address,
        # p[5] the Tailscale address. The phone tries whichever is reachable.
        code = '|'.join(['kbpair1', offer['server_id'], lan_address, offer['key'], name, tail_address])
        try:
            import segno
            qr = Path(app.ROOT) / 'tailscale-pair.svg'
            segno.make(code, error='m').save(qr, scale=4, border=2)
            print(f'PAIRING_QR={qr}', flush=True)
        except Exception:
            pass
        print(f'PAIRING_CODE={code}', flush=True)
        print('Scan the QR in Settings > Computer on the phone (or use PIN). It remembers this Tailscale address; after that sync is automatic anywhere.', flush=True)
        return 0
    srv = app.ThreadingHTTPServer((ip, port), app.Handler)
    srv.remote = True
    srv.lan_ip = ip
    srv.daemon_threads = True
    print(f'TAILSCALE_BASE=http://{ip}:{port}', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
