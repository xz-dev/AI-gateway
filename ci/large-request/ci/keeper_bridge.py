"""Replay a two-turn WS expansion at both bridge limits with the locked Keeper and bridge.
Usage: python3 ci/large-request/ci/keeper_bridge.py PYTHON_IMAGE WSCLIENT [STATIC_KEEPER [STATIC_BRIDGE]] [--boundary | --corpus] [--retained]
Run from the gateway root with rootless Podman, a local Python image and a static wsclient.
Substitute executables without changing the image lock or resource limits.
--retained enables the opt-in controls in addition to the ordinary replay.
--corpus runs only the small HTTP and WS contract fixtures, without retention.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MIB = 1 << 20
HOST = '127.0.0.1'


def replay(limit):
    # Only loopback exists in this namespace. Never record bodies or headers.
    assert [name for _, name in socket.if_nameindex()] == ['lo']
    seen = []
    posts = 0
    expected_items = None
    output = {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'ok'}]}

    class Origin(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            nonlocal posts
            posts += 1
            assert self.path == '/v1/responses'
            assert 'X-Responses-Operation' not in self.headers and 'X-Responses-Retention' not in self.headers
            if self.headers.get('Transfer-Encoding') == 'chunked':
                # Candidate Keeper streams HTTP uploads. The locked image sets Content-Length.
                raw = bytearray()
                while size := int(self.rfile.readline(64), 16):
                    assert 0 < size < 20 * MIB - len(raw)
                    raw.extend(self.rfile.read(size))
                    crlf = self.rfile.read(2)
                    assert crlf == b'\r\n'
                n = len(raw)
            else:
                n = int(self.headers['Content-Length'])
                assert 0 < n < 20 * MIB
                raw = self.rfile.read(n)
            body = json.loads(raw)
            expected = [first] if not seen else [first, output, second]
            if expected_items is not None:
                expected = expected_items
            assert 'ai_gateway_capacity_ticket' not in body
            assert 'previous_response_id' not in body and body['input'] == expected
            assert body['stream'] and body['model'] == 'fixture'
            seen.append(n)
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            for i, status in enumerate(('in_progress', 'completed')):
                event = {'type': 'response.created' if not i else 'response.completed', 'sequence_number': i,
                         'response': {'id': f'resp_{len(seen):03}', 'status': status, 'output': [output] if i else []}}
                self.wfile.write(f'data: {json.dumps(event)}\n\n'.encode())

    def frame(name, size, parent=False, store=False):
        item = {'role': 'user', 'content': [{'type': 'input_text', 'text': ''}]}
        body = {'type': 'response.create', 'model': 'fixture', 'stream': True, 'store': store, 'input': [item]}
        if parent:
            body['previous_response_id'] = '{{PREV}}'
        item['content'][0]['text'] = name * (size - len(json.dumps(body)))
        Path(name).write_text(json.dumps(body))
        return item

    first, second = frame('a', 16350000), frame('b', 1550000, True)
    origin = ThreadingHTTPServer((HOST, 18080), Origin)
    threading.Thread(target=origin.serve_forever, daemon=True).start()
    for port in (8086, 8085):
        for _ in range(60):
            conn = HTTPConnection(HOST, port, timeout=1)
            try:
                conn.request('GET', '/healthz')
                if conn.getresponse().status == 200:
                    break
            except OSError:
                time.sleep(0.05)
            finally:
                conn.close()
        else:
            raise RuntimeError(f'not ready: {port}')
    result = subprocess.run(['/wsclient', f'ws://{HOST}:8085/v1/responses', 'a', 'b'],
                            env={'WS_KEY': 'synthetic'}, capture_output=True, text=True, timeout=35, check=False)
    report = result.stdout
    frames = [json.loads(row[7:])['frame'] for row in report.splitlines() if row.startswith('timing=')]
    # wsclient prints up to 300 bytes. Require complete terminal JSON, never infer fields from a prefix.
    events = [json.loads(row.split(' terminal=', 1)[1]) for row in report.splitlines() if ' terminal=' in row]
    kinds = [event['type'] for event in events]
    print(json.dumps({'limit': limit, 'frames': frames, 'origin_bytes': seen, 'terminal': kinds,
                      'bare': 'BARE' in report, 'rc': result.returncode}), flush=True)
    assert 'BARE' not in report and frames == [16350000, 1550000]
    if limit == 16 * MIB:
        assert result.returncode == 1 and len(seen) == 1 and kinds == ['response.completed', 'error']
        assert events[1]['status'] == 413
        err = events[1]['error']
        assert err['code'] == 'request_too_large' and err['hop'] == 'responses-ws-sse-bridge'
        assert err['limit_bytes'] == limit
        assert posts == 1
        if os.getenv('RETAINED') == '1':
            # A v1 socket reserves one create. Repeat beyond the two-operation owner limit.
            frame('c', 17900000, store=True)
            for _ in range(3):
                offered = subprocess.run(['/wsclient', f'ws://{HOST}:8085/v1/responses', 'c'],
                                         env={'WS_KEY': 'synthetic', 'WS_RETENTION': 'v1'},
                                         capture_output=True, text=True, timeout=35, check=False)
                rows = offered.stdout.splitlines()
                assert offered.returncode == 1 and 'retention=v1' in rows and 'BARE' not in offered.stdout
                refusal, = [json.loads(row.split(' terminal=', 1)[1]) for row in rows if ' terminal=' in row]
                assert refusal['type'] == 'error' and refusal['status'] == 413 and refusal['sequence_number'] == 0
                assert refusal['error']['code'] == 'request_too_large' and refusal['error']['hop'] == err['hop']
                assert refusal['error']['limit_bytes'] == limit and posts == 1
            print('retained WS 17900000: 3 negotiated bridge refusals, 0 additional origin calls', flush=True)
        return
    assert result.returncode == 0 and kinds == ['response.completed'] * 2
    assert len(seen) == 2 and 17899000 < seen[1] < 17901000

    # Keep the byte budget small to isolate a count-based refusal.
    for count in (8191, 8192, 8193):
        expected_items = [{'role': 'user', 'content': str(i)} for i in range(count)]
        payload = json.dumps({'model': 'fixture', 'stream': True, 'store': False, 'input': expected_items}).ljust(310000)
        before = len(seen)
        with closing(HTTPConnection(HOST, 8085, timeout=10)) as conn:
            conn.request('POST', '/v1/responses', payload, {'Content-Type': 'application/json', 'Authorization': 'Bearer synthetic'})
            response = conn.getresponse()
            data = response.read()
        completed = b'response.completed' in data
        error = json.loads(data).get('error', {}) if response.status != 200 else {}
        print(json.dumps({'items': count, 'bytes': len(payload), 'status': response.status, 'code': error.get('code'),
                          'completed': completed, 'origin_calls': len(seen) - before}), flush=True)
        if response.status != 200:
            assert error.get('param') == 'input' and error.get('message') == 'input must be a string or an array of items', 'unexpected refusal'
        assert response.status == 200 and completed and len(seen) == before + 1, 'many-item capacity gate failed'


def run(image, client, candidate=None, bridge=None, *, boundary=False, retained=False, corpus=False):
    budget = 275 if boundary else 150
    images = json.loads(Path('ci/large-request/ci/compatibility-lock.json').read_text())['images']
    rootless = subprocess.check_output(['podman', 'info', '--format', '{{.Host.Security.Rootless}}'], text=True)
    if not os.getuid() or rootless.strip() != 'true':
        sys.exit('requires rootless Podman')
    with tempfile.TemporaryDirectory(dir='/var/tmp', prefix='capacity-replay-') as d:
        work = Path(d)
        fs = subprocess.check_output(['findmnt', '-n', '-o', 'FSTYPE', '--target', d], text=True).strip()
        if not fs or fs in ('tmpfs', 'ramfs'):
            sys.exit('requires disk-backed /var/tmp')
        (work / 'inputs').mkdir(mode=0o700)
        dirs = [work / name for name in ('ledger', 'store', 'spool')]
        for path in dirs:
            path.mkdir(mode=0o700)
        dirs[0].chmod(0o750)
        live = []

        def start(img, memory, *args, command=()):
            network = f'container:{live[0]}' if live else 'none'
            cid = subprocess.check_output(['podman', 'run', '-d', '--pull=never', '--network', network,
                f'--timeout={budget}', '--http-proxy=false', '--log-driver=none', '--read-only', '--cap-drop=all',
                '--cpus=0.5', f'--memory={memory}m', f'--memory-swap={memory}m', *args, img, *command],
                text=True, timeout=20).strip()
            live.append(cid)

        ok = True
        try:
            subprocess.run(['podman', 'unshare', 'chown', '65534:65534', *dirs], check=True)
            fixture = Path(__file__).resolve()
            mounts = []
            if boundary or corpus:
                fixture = fixture.with_name('keeper_corpus.py' if corpus else 'keeper_boundary.py')
                mounts = ['-v', f'{fixture.parent.parent}/gen.py:/gen.py:ro']
                if corpus:
                    mounts += ['-v', f'{fixture.parent.parent}/contract/corpus.py:/contract/corpus.py:ro']
            start(image, 1280 if boundary else 384, *mounts, '-v', f'{fixture}:/fixture.py:ro',
                  '-v', f'{client}:/wsclient:ro', '-v', f'{work}/inputs:/inputs', '-w', '/inputs',
                  command=['sleep', str(budget - 5)])
            def replacement(binary):
                return ['-v', f'{binary}:/candidate:ro', '--entrypoint=/candidate'] if binary else []

            retention = ['-e', 'FOREGROUND_RETENTION=true'] if retained else []
            limits = (256 * MIB,) if boundary or corpus else (16 * MIB, 256 * MIB)
            for limit in limits:
                start(images['bridge'], 256, *replacement(bridge), '-v', f'{work}/spool:/spool', '-v', f'{work}/ledger:/ledger:ro',
                      '-e', 'CAPACITY_LEDGER_DIR=/ledger', '-e', 'SPOOL_DIR=/spool', '-e', 'GOMEMLIMIT=192MiB',
                      '-e', f'MAX_MESSAGE_BYTES={limit}', '-e', f'MAX_BODY_BYTES={limit}',
                      '-e', f'UPSTREAM_URL=http://{HOST}:18080', '-e', f'LISTEN_ADDR={HOST}:8086')
                start(images['keeper'], 384, *replacement(candidate), *retention, '-v', f'{work}/store:/store', '-v', f'{work}/ledger:/ledger',
                      '-e', 'CAPACITY_LEDGER_DIR=/ledger', '-e', 'STORE_DIR=/store', '-e', 'GOMEMLIMIT=256MiB',
                      '-e', f'MAX_REQUEST_BYTES={256 * MIB}', '-e', f'STORE_PIN_MAX_BYTES={256 * MIB}',
                      '-e', f'UPSTREAM_URL=http://{HOST}:8086', '-e', f'LISTEN_ADDR={HOST}:8085')
                outcome = subprocess.run(['podman', 'exec', '-e', f'RETAINED={int(retained)}', live[0],
                                          'python', '-B', '/fixture.py', str(limit)],
                                         timeout=240 if boundary else 65, check=False)
                ok &= outcome.returncode == 0
                for _ in range(30):
                    if not subprocess.check_output(['podman', 'unshare', 'find', dirs[0], '-name', '*.ticket', '-print', '-quit']):
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError('capacity ticket not released')
                subprocess.run(['podman', 'rm', '-ft', '2', *reversed(live[1:])], check=True, stdout=subprocess.DEVNULL)
                del live[1:]
        finally:
            for cid in reversed(live):
                subprocess.run(['podman', 'rm', '-ft', '2', cid], check=True, stdout=subprocess.DEVNULL)
            subprocess.run(['podman', 'unshare', 'rm', '-rf', *dirs], check=True)
        if not ok:
            sys.exit('Keeper/bridge capacity check failed')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('run with assertions enabled')
    if __file__ == '/fixture.py' and Path.cwd() == Path('/inputs') and len(sys.argv) == 2:
        replay(int(sys.argv[1]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('image')
        parser.add_argument('client', type=Path)
        parser.add_argument('keeper', type=Path, nargs='?')
        parser.add_argument('bridge', type=Path, nargs='?')
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--boundary', action='store_true')
        mode.add_argument('--corpus', action='store_true')
        parser.add_argument('--retained', action='store_true')
        args = parser.parse_args()
        if args.corpus and args.retained:
            parser.error('--corpus uses ordinary requests only')
        paths = [p.resolve(strict=True) if p else None for p in (args.client, args.keeper, args.bridge)]
        run(args.image, *paths, boundary=args.boundary, retained=args.retained, corpus=args.corpus)
