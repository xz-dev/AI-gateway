"""Isolated Pi subprocesses; only synthetic loopback requests, no transcript or raw CLI output."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time


root = Path('/var/tmp/probe')
root.mkdir()
requests = []
cut = False
stall = False


class Tap(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        assert self.path.startswith('/v1/models?client_version=')
        conn = HTTPConnection('127.0.0.1', 9080, timeout=10)
        try:
            headers = {k: self.headers[k] for k in ('Authorization', 'If-None-Match', 'Accept-Encoding') if k in self.headers}
            conn.request('GET', self.path, headers=headers)
            res = conn.getresponse()
            data = res.read()
            chunk = b'' if stall else data[:len(data)//2] if cut else data
            requests.append((res.status, 'If-None-Match' in headers, len(data), len(chunk)))
            if stall:
                # Wait for the client deadline without writing any response bytes.
                self.connection.settimeout(22)
                try:
                    self.connection.recv(1)
                except ConnectionResetError:
                    pass  # A deadline can close the socket with either FIN or RST.
                return
            self.send_response(res.status)
            for key in ('Content-Type', 'Content-Encoding', 'ETag', 'Cache-Control', 'Vary'):
                if key == 'ETag' and suppress_tag:
                    continue
                if res.getheader(key):
                    self.send_header(key, res.getheader(key))
            if res.status != 304:
                self.send_header('Content-Length', str(len(data)))
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(chunk)
        finally:
            conn.close()


def control(mode=None):
    conn = HTTPConnection('127.0.0.1', 8080, timeout=5)
    conn.request('POST' if mode else 'GET', '/' + (mode or 'counts'))
    res = conn.getresponse()
    assert res.status == 200
    data = res.read()
    conn.close()
    return None if mode else json.loads(data)


def instrument(peer):
    # Count actual compiler entries. The copy lives only in this container.
    directory = root / peer
    shutil.copytree('/' + peer + '/src', directory / 'src')
    (directory / 'node_modules').symlink_to('/' + peer + '/node_modules')
    shutil.copy('/' + peer + '/package.json', directory)
    source = Path('/' + peer + '/index.ts').read_text()
    marker = '  const compiled = (await compileCatalogInWorker(config, selection.kept, deps, signal'
    assert source.count(marker) == 1
    source = source.replace(marker, '  console.error("PROBE_COMPILE");\n' + marker)
    if peer == 'current':
        marker = '  return provider;'
        assert source.count(marker) == 1
        source = source.replace(marker, '''  process.on("exit", () => {
    const s = readCatalogStatus(provider);
    console.error("PROBE_STATUS", JSON.stringify([s.outcome, s.stage, s.headersMs, s.bodyMs, s.compileMs, s.totalMs]));
  });
''' + marker)
    entry = directory / 'index.ts'
    entry.write_text(source)
    return entry


def listing(peer, phase, home, entry=None):
    global cut, stall, suppress_tag
    suppress_tag = peer == 'no-tag'
    cut = phase == 'interrupted'
    stall = phase == 'stalled'
    requests.clear()
    env = dict(HOME=str(home), PI_CODING_AGENT_DIR=str(home), PATH=os.environ['PATH'], TMPDIR='/var/tmp',
               PI_SKIP_VERSION_CHECK='1', npm_config_offline='true', NO_PROXY='127.0.0.1',
               OPENAI_API_EXTENSION_BASE_URL='http://127.0.0.1:8079/v1', OPENAI_API_EXTENSION_API_KEY='fixture')
    if peer == 'unconditional':
        env['OPENAI_API_EXTENSION_UNCONDITIONAL_CATALOG_REFRESH'] = '1'
    args = ['pi', '--no-extensions']
    if entry:
        args += ['-e', str(entry)]
    args += ['--version'] if phase == 'startup' else ['--list-models']
    if phase.startswith('offline-'):
        args.append('--offline')
    elif phase not in ('startup', 'warm'):
        args.append('--refresh')
    before = control()
    start = time.monotonic()
    # Leave subsequent bytes on the pipe for communicate(), not in a buffered reader.
    proc = subprocess.Popen(args, cwd=home, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    first = []
    def read_first():
        first.append((proc.stdout.read(1), time.monotonic() - start))
    reader = threading.Thread(target=read_first)
    reader.start()
    reader.join(25)
    if reader.is_alive():
        proc.kill()
        reader.join()
        raise TimeoutError('external first-byte cutoff')
    try:
        out, err = proc.communicate(timeout=max(0.1, 25 - (time.monotonic() - start)))
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise TimeoutError('external total cutoff') from None
    total = time.monotonic() - start
    rows = re.findall(rb'^openai-api-extension\s+(\S+)', first[0][0] + out, re.M)
    compiles = err.count(b'PROBE_COMPILE')
    status = re.search(rb'PROBE_STATUS (\[.*?\])', err)
    metrics = json.loads(status[1]) if status else None
    after = control()
    delta = [after[k] - before[k] for k in ('checks', 'full', 'hits', 'bytes')]
    print(sys.argv[1], peer, phase, round(first[0][1]*1000) if first[0][0] else None, round(total*1000),
          proc.returncode, len(rows), requests, compiles, metrics, delta, flush=True)
    if phase.startswith('offline-'):
        assert proc.returncode == 0 and not requests and delta == [0, 0, 0, 0] and compiles == 0
        assert rows == ([b'codex/b'] if phase == 'offline-cut' else []), 'offline membership mismatch'
        return
    if entry and phase != 'startup' and peer != 'old':
        assert metrics, 'missing catalog status'
    if peer == 'none' or phase == 'startup':
        assert proc.returncode == 0 and not requests and not rows and compiles == 0
        return
    assert len(requests) == (phase != 'warm')
    if phase == 'revoked':
        assert requests[0][0] == 404 and proc.returncode != 0 and delta == [1, 0, 0, 0]
        if rows:
            assert peer == 'old', 'current client retained denied rows'
            print('BLOCKED: legacy client still displayed cached rows after denial', file=sys.stderr)
            sys.exit(2)
        return
    assert proc.returncode == int(cut or stall)
    if stall:
        assert metrics and metrics[:2] == ['cached', 'headers'] and 14900 <= metrics[-1] < 21000
    expected = [b'codex/b'] if phase in ('changed', 'interrupted', 'stalled') else [b'codex/a', b'codex/b']
    assert rows == expected, 'row identity or order diverged'
    hit = phase == 'unchanged' and peer == 'current'
    assert compiles == int(not hit and phase not in ('warm', 'interrupted', 'stalled'))
    if phase != 'warm':
        assert requests[0][0] == (304 if hit else 200)
        assert requests[0][1] == (peer == 'current' and phase != 'cold')
        assert delta[0] == 1
        if hit:
            assert requests[0][2] == 0
            assert delta[2] == int(sys.argv[1] == 'optimized')


tap = ThreadingHTTPServer(('127.0.0.1', 8079), Tap)
threading.Thread(target=tap.serve_forever, daemon=True).start()
current = instrument('current')
for peer in ('none', 'current', 'no-tag', 'unconditional', 'old'):
    home = root / ('home-' + peer)
    home.mkdir()
    (home / 'openai-api-extension.yaml').write_text('chain: ["@self"]\n')
    entry = None if peer == 'none' else current
    if peer == 'old':
        entry = instrument('old')
    for phase in ('startup', 'cold', 'warm', 'unchanged', 'changed', 'interrupted', 'offline-cut', 'stalled', 'revoked', 'offline-1', 'offline-2'):
        if phase.startswith('offline-') and peer != 'current':
            continue
        if phase == 'stalled' and (peer != 'current' or sys.argv[1] != 'optimized'):
            continue
        if peer == 'none' and phase not in ('startup', 'cold', 'warm'):
            continue
        control({'changed': 'narrow', 'revoked': 'revoked'}.get(phase, 'ordinary'))
        listing(peer, phase, home, entry)
