"""Loopback-only guest for keeper_bridge.py --corpus. No external inference."""
import json
import socket
import subprocess
import threading
import time
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from contract.corpus import cases, check

HOST = '127.0.0.1'
RESPONSES = '/v1/responses'
PASSTHROUGH = {'chat': '/v1/chat/completions', 'signature': '/v1/messages'}
PARSER_ONLY = {'file', 'data-url', 'affinity-numbers-duplicates', 'inline', 'deep'}
INVALID_JSON = {'escape', 'hex', 'control', 'truncated', 'invalid-skeleton'}


class Origin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.calls += 1
        self.connection.settimeout(4)
        assert self.path == self.server.path
        assert self.headers.get('Authorization') == 'Bearer synthetic'
        assert 'X-AI-Gateway-Capacity-Ticket' not in self.headers
        expected = self.server.expected
        if self.headers.get('Transfer-Encoding') == 'chunked':
            assert 'Content-Length' not in self.headers
            data = bytearray()
            while size := int(self.rfile.readline(64), 16):
                assert 0 < size <= len(expected) - len(data)
                data.extend(self.rfile.read(size))
                assert self.rfile.read(2) == b'\r\n'
            assert self.rfile.readline(64) == b'\r\n'
        else:
            assert int(self.headers['Content-Length']) == len(expected)
            data = self.rfile.read(len(expected))
        assert data == expected, 'origin request changed'
        result = {'id': f'resp_{self.server.calls:03}', 'status': 'completed', 'output': []}
        self.send_response(200)
        if self.server.ws:
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            for i, kind in enumerate(('response.created', 'response.completed')):
                event = {'type': kind, 'sequence_number': i, 'response': result if i else {**result, 'status': 'in_progress'}}
                self.wfile.write(f'data: {json.dumps(event)}\n\n'.encode())
        else:
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())


def send_http(path, raw):
    with closing(HTTPConnection(HOST, 8085, timeout=5)) as conn:
        conn.request('POST', path, raw, {'Content-Type': 'application/json', 'Authorization': 'Bearer synthetic'})
        res = conn.getresponse()
        result = json.loads(res.read(4096))
        if res.status == 200:
            assert result['status'] == 'completed'
        else:
            assert result['error']['type'] == 'invalid_request_error'
        return res.status


def send_ws(name, raw):
    # wsclient adds only the response.create member. Do not round-trip JSON.
    frame = Path('request')
    frame.write_bytes(raw)
    try:
        r = subprocess.run(['/wsclient', f'ws://{HOST}:8085{RESPONSES}', str(frame)], env={'WS_KEY': 'synthetic'},
                           capture_output=True, text=True, timeout=9, check=False)
    finally:
        frame.unlink()
    rows = r.stdout.splitlines()
    assert [json.loads(row[7:])['frame'] for row in rows if row.startswith('timing=')] == [len(raw) + len(b'"type":"response.create",')]
    events = [json.loads(row.split(' terminal=', 1)[1]) for row in rows if ' terminal=' in row]
    if name == 'utf8':
        assert r.returncode == 1 and not events and 'BARE close code=1007 ' in r.stdout
        return 1007
    assert 'BARE' not in r.stdout
    event, = events
    if r.returncode == 0:
        assert event['type'] == 'response.completed'
        return 200
    assert r.returncode == 1 and event['type'] == 'error' and event['error']['type'] == 'invalid_request_error'
    if name in {'truncated', 'invalid-skeleton'}:
        assert event['error']['code'] == 'client_frame_unparseable'
    return event['status']


def main():
    if not __debug__ or Path.cwd() != Path('/inputs') or [name for _, name in socket.if_nameindex()] != ['lo']:
        raise SystemExit('requires isolated keeper_bridge.py guest')
    with ThreadingHTTPServer((HOST, 18080), Origin) as origin:
        origin.calls = 0
        threading.Thread(target=origin.serve_forever, daemon=True).start()
        for port in (8086, 8085):
            for _ in range(60):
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
        count = 0
        for name, raw, external in cases():
            check(name, raw, external)
            if name in PARSER_ONLY:
                continue
            origin.path = PASSTHROUGH.get(name, RESPONSES)
            for ws in ([False, True] if origin.path == RESPONSES else [False]):
                origin.ws = ws
                origin.expected = raw[:-1] + b',"stream":true}' if ws else raw
                before = origin.calls
                status = send_ws(name, raw) if ws else send_http(origin.path, raw)
                # Go json.Valid accepts raw invalid UTF-8 in strings; WS text framing does not.
                expected = 400 if name in INVALID_JSON else 200
                if ws and name == 'utf8':
                    expected = 1007
                assert (status, origin.calls - before) == (expected, int(expected == 200)), (name, ws, status)
                count += 1
                print(name, 'WS' if ws else 'HTTP', status, 'origin calls', origin.calls - before, flush=True)
        origin.shutdown()
        assert (count, origin.calls) == (26, 15)


if __name__ == '__main__':
    main()
