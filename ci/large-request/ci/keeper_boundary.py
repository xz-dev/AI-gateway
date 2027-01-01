"""Guest for keeper_bridge.py --boundary. Only the generated input array is compared, not envelope order."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = '127.0.0.1'
CAP = 256 << 20
GATE = 64 << 20
PATH = '/v1/responses'
AUTH = 'Bearer synthetic'


class Origin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        assert self.path.startswith('/v1/sub2api/billing')
        self.server.checks += 1
        self.send_response(200 if self.headers.get('Authorization') == AUTH else 401)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{}')

    def do_POST(self):
        self.server.calls += 1
        assert self.path == PATH
        assert 'X-Responses-Retention' not in self.headers and 'X-Responses-Operation' not in self.headers
        n = int(self.headers['Content-Length'])
        assert 0 < n <= CAP
        size = self.server.size
        assert ('X-AI-Gateway-Capacity-Ticket' in self.headers) == (size >= GATE)
        # gen.py writes input last. Keeper can reorder envelope fields. Compare the complete array in chunks.
        key = b'"input":'
        with Path('request').open('rb') as reference:
            offset = reference.read(16384).index(key) + len(key)
            reference.seek(offset)
            left = size - offset - 1
            chunk = self.rfile.read(16384)
            remaining = n - len(chunk)
            assert b'"ai_gateway_capacity_ticket"' not in chunk
            chunk = chunk[chunk.index(key) + len(key):]
            while True:
                take = min(left, len(chunk))
                assert chunk[:take] == reference.read(take)
                left -= take
                if not remaining:
                    assert b'"ai_gateway_capacity_ticket"' not in chunk[take:]
                    break
                chunk = self.rfile.read(min(1 << 20, remaining))
                assert chunk
                remaining -= len(chunk)
            assert left == 0 and reference.read() == b'}'
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for i, status in enumerate(('in_progress', 'completed')):
            event = {'type': 'response.created' if not i else 'response.completed', 'sequence_number': i,
                     'response': {'id': f'resp_{self.server.calls:03}', 'status': status, 'output': []}}
            self.wfile.write(f'data: {json.dumps(event)}\n\n'.encode())


def check_headers(origin, size, expected):
    with closing(HTTPConnection(HOST, 8085, timeout=5)) as conn:
        headers = {'Content-Type': 'application/json', 'Content-Length': str(size), 'Expect': '100-continue'}
        if expected == 413:
            headers['Authorization'] = AUTH
        conn.request('POST', PATH, headers=headers)
        response = conn.getresponse()
        err = json.loads(response.read(8192))['error']
        assert not origin.calls and response.status == expected and err['hop'] == 'keeper'
        if expected == 413:
            assert err['code'] == 'request_too_large' and err['limit_bytes'] == CAP
        print('headers only', size, response.status, err['code'], flush=True)


def create(size, ws, retained=False):
    args = [sys.executable, '-B', '/gen.py', 'image', str(size), 'request']
    meta = json.loads(subprocess.check_output(args + (['--ws'] if ws else []), timeout=40))
    assert meta['bytes'] == size and meta['inline_bytes'] <= 4 << 20
    if ws:
        env = {'WS_KEY': 'synthetic'}
        if retained:
            # Keep the client frame size unchanged. Do not replace the ordinary exact-cap control.
            with Path('request').open('r+b') as f:
                head = f.read(256)
                assert b'"store":false' in head
                f.seek(0)
                f.write(head.replace(b'"store":false', b'"store":true ', 1))
            env['WS_RETENTION'] = 'v1'
        result = subprocess.run(['/wsclient', f'ws://{HOST}:8085{PATH}', 'request'], env=env,
                                capture_output=True, text=True, timeout=60, check=False)
        rows = result.stdout.splitlines()
        assert 'BARE' not in result.stdout and (not retained or 'retention=v1' in rows)
        assert [json.loads(row[7:])['frame'] for row in rows if row.startswith('timing=')] == [size]
        terminal, = [json.loads(row.split(' terminal=', 1)[1]) for row in result.stdout.splitlines() if ' terminal=' in row]
        if result.returncode == 0 and terminal['type'] == 'response.completed':
            if retained:
                assert terminal['response']['id'].startswith('resp_ck_') and terminal['sequence_number'] == 1
            return 200, {}
        assert result.returncode == 1 and terminal['type'] == 'error'
        return terminal['status'], terminal['error']
    with closing(HTTPConnection(HOST, 8085, timeout=55)) as conn, Path('request').open('rb') as data:
        headers = {'Content-Type': 'application/json', 'Authorization': AUTH}
        if size <= CAP:
            headers['Content-Length'] = str(size)
        # The over-cap control must cross the body reader, not just the header check.
        conn.request('POST', PATH, data, headers, encode_chunked=size > CAP)
        response = conn.getresponse()
        body = response.read(8192)
        if response.status == 200:
            assert b'response.completed' in body
            return 200, {}
        return response.status, json.loads(body)['error']


def main():
    if not __debug__ or Path.cwd() != Path('/inputs') or [name for _, name in socket.if_nameindex()] != ['lo']:
        sys.exit('requires isolated keeper_bridge.py guest')
    origin = ThreadingHTTPServer((HOST, 18080), Origin)
    origin.calls = origin.checks = 0
    threading.Thread(target=origin.serve_forever, daemon=True).start()
    for port in (8086, 8085):
        for _ in range(80):
            try:
                with closing(HTTPConnection(HOST, port, timeout=2)) as conn:
                    conn.request('GET', '/healthz')
                    if conn.getresponse().status == 200:
                        break
            except OSError:
                pass
            time.sleep(0.05)
        else:
            raise RuntimeError(f'not ready: {port}')
    check_headers(origin, CAP + 1, 413)
    check_headers(origin, CAP, 401)
    failed = []
    cases = [(GATE - 1, False), (GATE, True), (245000000, False), (245000000, True),
             (CAP, False), (CAP - 33792, True), (CAP, True), (CAP + 1, True), (CAP + 1, False)]
    for size, ws in cases:
        before, billing = origin.calls, origin.checks
        origin.size = size
        status, err = create(size, ws)
        Path('request').unlink()
        calls, checks = origin.calls - before, origin.checks - billing
        transport = 'WS' if ws else 'HTTP'
        print(transport, size, status, err.get('code'), err.get('hop'), err.get('limit_bytes'),
              'calls', calls, 'billing', checks, flush=True)
        if size > CAP:
            assert status == 413 and not calls and err['code'] == 'request_too_large'
            assert err['hop'] == 'keeper' and err['limit_bytes'] == CAP
        elif status != 200 or calls != 1 or checks != int(size >= GATE):
            failed.append((transport, size))
    if os.getenv('RETAINED') == '1':
        before, billing = origin.calls, origin.checks
        origin.size = CAP
        status, err = create(CAP, True, retained=True)
        Path('request').unlink()
        print('retained WS', CAP, status, err.get('code'), 'calls', origin.calls - before,
              'billing', origin.checks - billing, flush=True)
        assert status == 200 and origin.calls == before + 1 and origin.checks == billing + 1
    assert not failed, failed


if __name__ == '__main__':
    main()
