import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verdict import check

RUNG = 'http-image-256m-plus-one'
CAP = 268435456
ERROR = {'code': 'request_too_large', 'limit_bytes': CAP, 'hop': 'keeper'}


def refusal(**changes):
    body = json.dumps({'error': {**ERROR, **changes}})
    return {'status': 413, 'payload_bytes': CAP + 1, 'body': body, 'body_len': len(body)}


def success(name, mem):
    protocol, shape, size = name.split('-')
    ws = protocol == 'ws'
    n = 1 << 30 if size == '1g' else int(size[:-1]) << 20
    if ws and name != 'ws-image-64m':
        n -= 33792
    gen = {'shape': shape, 'bytes': n}
    if shape in ('image', 'text'):
        gen.update(api='responses', ws=ws)
    equal = {'mock_saw': True, 'sha_equal': True, 'client_bytes': n}
    row = dict(rung=name, client_path='/v1/responses', mem=mem, ticket_released=True, residual_files={})
    if ws:
        timing = [{'turn': 1, 'frame': n}, {'turn': 2, 'frame': 32775}]
        expanded = dict(mock_saw=True, sha_equal=False, new_input_equal=True,
                        input=dict(client_items=2, mock_items=2, items_differ=0))
        row.update(gen_turn1=gen, result=dict(rc=0, completed_turns=2, timing=timing),
                   compare_turn1=equal, compare_turn2_prefix=expanded)
    else:
        row.update(gen=gen, result=dict(status=200, completed=True), compare=equal)
    return row


class OverCapTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, CAP_BYTES=str(CAP), NIGHTLY='0')
        env.start()
        self.addCleanup(env.stop)
        self.row = {'rung': RUNG, 'gen': {'shape': 'image', 'bytes': CAP + 1, 'ws': False, 'api': 'responses'},
                    'client_path': '/v1/responses', 'result': refusal(), 'mock': [],
                    'ticket_released': True, 'residual_files': {},
                    'mem': {'keeper': {'peak_rung': 10, 'events_delta': {'oom_kill': 0}}}}
        self.limits = {'keeper': 2 * CAP}

    def test_only_explicit_complete_keeper_refusal_passes(self):
        self.assertEqual(check(self.row, self.limits, {}), [])
        for change in ({'rung': 'http-image-256m', 'expect': '413 request_too_large'},
                       {'compare': {'mock_saw': True}}, {'gen': {**self.row['gen'], 'bytes': CAP}}, {'mock': [{'path': '/other'}]},
                       {'ticket_released': False}, {'residual_files': {'ledger': ['ticket']}},
                       {'mem': {'keeper': {'peak_rung': 2 * CAP}}},
                       {'mem': {'keeper': {'events_delta': {'oom_kill': 1}}}}):
            with self.subTest(change=change):
                self.assertTrue(check({**self.row, **change}, self.limits, {}))
        for key in ('gen', 'result', 'client_path', 'mock', 'ticket_released', 'residual_files', 'mem'):
            with self.subTest(missing=key):
                self.assertTrue(check({k: v for k, v in self.row.items() if k != key}, self.limits, {}))
        self.assertTrue(check(self.row, self.limits, {'keeper': 1}))
        for env in ({'CAP_BYTES': str(1 << 30)}, {'NIGHTLY': '1'}):
            with patch.dict(os.environ, env):
                self.assertTrue(check(self.row, self.limits, {}))

    def test_no_prefix_provider_wrong_size_or_success(self):
        for result in (refusal(code='provider_error'), refusal(hop='provider'), refusal(hop='bridge'),
                       refusal(limit_bytes=CAP + 1), refusal(limit_bytes=str(CAP)), refusal(limit_bytes=float(CAP)),
                       {**refusal(), 'status': 200, 'completed': True}, {**refusal(), 'payload_bytes': CAP},
                       {**refusal(), 'completed_turns': 2}, {**refusal(), 'body_len': 999}, {**refusal(), 'body': '[]', 'body_len': 2},
                       {**refusal(), 'body': '{', 'body_len': 1}, {'status': 413, 'body_head': refusal()['body']},
                       *({k: v for k, v in refusal().items() if k != key} for key in refusal())):
            with self.subTest(result=result):
                self.assertTrue(check({**self.row, 'result': result}, self.limits, {}))

    def test_verdict_requires_explicit_rung_and_ordinary_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'restarts.json').write_text('{"keeper": 0}')
            manifest = {'containers': {'keeper': {'memory.max': 2 * CAP}}}
            for asked, cap, expected in (([RUNG], CAP, 0), ([], CAP, 1), ([RUNG], 1 << 30, 1)):
                manifest['flags'] = {'CAP_BYTES': str(cap)}
                (run / 'manifest.json').write_text(json.dumps(manifest))
                (run / 'results.jsonl').write_text(json.dumps(self.row) + '\n')
                result = subprocess.run([sys.executable, Path(__file__).with_name('verdict.py'), run, *asked],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(json.loads((run / 'summary.json').read_text())['rungs'][0]['pass'], expected == 0)

    def test_lock_requires_all_success_rungs_even_with_a_green_diagnostic(self):
        ci = Path(__file__).resolve().parent
        ordinary = json.loads((ci / 'compatibility-lock.json').read_text())['source']['rungs']
        nightly = json.loads((ci / 'nightly-compatibility-lock.json').read_text())['source']['rungs']
        missing_ws = [name for name in ordinary if name != 'ws-image-256m']
        cases = [(False, [RUNG], False), (False, [RUNG, RUNG], False), (False, ordinary[:1], False),
                 (False, missing_ws + [RUNG], False), (False, missing_ws + [ordinary[0]], False),
                 (True, ordinary, False), (True, nightly[:-1], False),
                 (False, ordinary, True), (False, ordinary + [RUNG], True), (True, nightly, True)]
        for is_nightly, names, eligible in cases:
            with self.subTest(names=names, nightly=is_nightly), tempfile.TemporaryDirectory() as tmp:
                run = Path(tmp)
                flags = {'CAP_BYTES': str(1 << 30 if is_nightly else CAP), 'NIGHTLY': str(int(is_nightly))}
                components = 'keeper bridge sub2api aisix cpa'.split()
                if is_nightly:
                    components += ['firewall', 'apisix-models', 'squid']
                hops = components + ['pg', 'redis', 'mock']
                containers = {h: {'image': 'example/' + h, 'image_digest': 'sha256:' + 'a' * 64,
                                  'memory.max': str(2 * CAP)} for h in hops}
                mem = {h: {'peak_rung': 10, 'events_delta': {'oom_kill': 0}} for h in components}
                for h in ('keeper', 'aisix'):
                    mem[h].update(peak_rung=2 * CAP, stat_max={'keeper_criterion': 480 << 20})
                (run / 'manifest.json').write_text(json.dumps({'containers': containers, 'flags': flags}))
                (run / 'restarts.json').write_text(json.dumps(dict.fromkeys(hops, 0)))
                rows = [self.row if name == RUNG else success(name, mem) for name in names]
                (run / 'results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
                verdict = subprocess.run([sys.executable, ci / 'verdict.py', run, *names], env={**os.environ, **flags},
                                         capture_output=True, text=True)
                self.assertEqual(verdict.returncode, 0, verdict.stderr + verdict.stdout)
                out = run / 'candidate.json'
                if len(names) > 1:
                    out.write_text('previous')
                lock = subprocess.run([sys.executable, ci / 'lock_from_manifest.py', run, out],
                                      capture_output=True, text=True)
                self.assertEqual(lock.returncode, 0 if eligible else 1, lock.stderr)
                if not eligible:
                    if len(names) > 1:
                        self.assertEqual(out.read_text(), 'previous')
                    else:
                        self.assertFalse(out.exists())
                    continue
                self.assertEqual(json.loads(out.read_text())['source']['rungs'], names)
                self.assertEqual(json.loads(out.read_text())['peaks_bytes'], {h: v['peak_rung'] for h, v in mem.items()})
                if RUNG in names:
                    continue

                def refuse(file, text):
                    path = run / file
                    original = path.read_text()
                    path.write_text(text)
                    out.write_text('previous')
                    stale = subprocess.run(lock.args, capture_output=True, text=True)
                    self.assertEqual(stale.returncode, 1, stale.stderr)
                    self.assertEqual(out.read_text(), 'previous')
                    path.write_text(original)

                http = rows[names.index('http-image-1g' if is_nightly else 'http-image-256m')]
                ws = rows[names.index('ws-image-1g' if is_nightly else 'ws-image-64m')]
                n = http['gen']['bytes']
                old_prefix = {k: v for k, v in ws['compare_turn2_prefix'].items() if k != 'new_input_equal'}
                for row, change in [(http, {'gen': None}), (http, {'gen': {**http['gen'], 'bytes': n - 1}}),
                                    (http, {'gen': {**http['gen'], 'bytes': float(n)}}),
                                    (http, {'compare': {**http['compare'], 'client_bytes': n - 1}}),
                                    (ws, {'compare_turn2_prefix': old_prefix}),
                                    (ws, {'compare_turn2_prefix': {**ws['compare_turn2_prefix'], 'sha_equal': True}}),
                                    (ws, {'gen_turn1': {**ws['gen_turn1'], 'ws': False}}),
                                    (ws, {'result': {**ws['result'], 'timing': ws['result']['timing'][1:]}})]:
                    with self.subTest(rung=row['rung'], change=change):
                        bad = {**row, **change}
                        self.assertTrue(check(bad, {}, {}))
                        refuse('results.jsonl', ''.join(json.dumps(bad if r is row else r) + '\n' for r in rows))

                partial = {h: mem[h] for h in components[:-1]}
                if is_nightly:
                    changed = [{**rows[0], 'mem': partial}, *rows[1:]]
                    refuse('results.jsonl', ''.join(json.dumps(r) + '\n' for r in changed))
                    refuse('restarts.json', json.dumps({h: 0 for h in hops if h != 'firewall'}))
                    continue
                for count in (None, False, -1, 1, 0.0):
                    with self.subTest(restart=count):
                        refuse('restarts.json', json.dumps({**dict.fromkeys(hops, 0), 'mock': count}))
                refuse('restarts.json', json.dumps(dict.fromkeys(hops[:-1], 0)))
                for limit in (None, 0, -1, True, 'max'):
                    with self.subTest(limit=limit):
                        invalid = {**containers, 'bridge': {**containers['bridge'], 'memory.max': limit}}
                        refuse('manifest.json', json.dumps({'containers': invalid, 'flags': flags}))
                # A prior pass must not certify replacement results with the same names.
                bad_rows = [{'result': None}, {'result': {'status': 500, 'completed': True}}, {'result': ws['result']}]
                bad_rows += [{'ticket_released': 1}, {'residual_files': []}, {'mem': {}}, {'mem': partial}]
                for field in ('mem', 'ticket_released', 'residual_files'):
                    missing = {k: v for k, v in rows[0].items() if k != field}
                    refuse('results.jsonl', ''.join(json.dumps(r) + '\n' for r in [missing, *rows[1:]]))
                    bad_rows.append({field: None})
                for sample in ({'peak_rung': None}, {'peak_rung': -1}, {'peak_rung': False}, {'peak_rung': '10'},
                               {'events_delta': {}}, {'events_delta': {'oom_kill': False}}, {'events_delta': {'oom_kill': 1}},
                               {'stat_max': {'keeper_criterion': -1}}, {'stat_max': {'keeper_criterion': False}},
                               {'stat_max': {'keeper_criterion': (480 << 20) + 1}}):
                    bad_rows.append({'mem': {**mem, 'keeper': {**mem['keeper'], **sample}}})
                for bad in bad_rows:
                    with self.subTest(stale_result=bad):
                        changed = [{**rows[0], **bad}, *rows[1:]]
                        refuse('results.jsonl', ''.join(json.dumps(r) + '\n' for r in changed))

    def test_chunked_payload_count_and_read_completeness(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RUN=tmp, BODIES=tmp, ENTRY_URL='http://127.0.0.1:18085'), \
                patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]), *sys.path]):
            import rungs
            with patch.object(rungs, 'body') as generate, patch.dict(os.environ, NIGHTLY='1'):
                with self.assertRaises(ValueError):
                    rungs.RUNGS[RUNG]()
                generate.assert_not_called()
            path = Path(tmp) / 'tiny'
            path.write_bytes(b'abc')
            with patch.object(rungs, 'body', return_value=(path, self.row['gen'])) as generate:
                with self.assertRaisesRegex(ValueError, 'corpus size'):
                    rungs.RUNGS[RUNG]()
                generate.assert_called_once_with('image', CAP + 1)
            with patch.object(rungs, 'body', return_value=(path, self.row['gen'])), \
                    patch.object(rungs.os.path, 'getsize', return_value=CAP + 1), \
                    patch.object(rungs, 'measured', return_value={'mock': []}) as measured, \
                    patch.object(rungs.os, 'listdir', side_effect=[[], [], [], ['1.body']]):
                row, = rungs.RUNGS[RUNG]()
                self.assertEqual(row['gen'], self.row['gen'])
                self.assertEqual(measured.call_args.kwargs['n_bytes'], CAP + 1)
                with self.assertRaisesRegex(ValueError, 'reached mock'):
                    rungs.RUNGS[RUNG]()
            with patch.object(rungs.hlib, 'sh', return_value=subprocess.CompletedProcess([], 1, stdout='')):
                self.assertIsNone(rungs.hlib.residual_files())
                with self.assertRaises(subprocess.CalledProcessError):
                    rungs.hlib.residual_files(strict=True)
            data = refusal()['body'].encode()
            response = b'HTTP/1.1 413 Too Large\r\nContent-Length: %d\r\n\r\n' % len(data) + data
            with patch('socket.create_connection') as connect:
                sock = connect.return_value
                sock.makefile.return_value = io.BytesIO(response)
                sock.sendall.side_effect = [None, None, BrokenPipeError()]
                result = rungs.post_over_cap(path)
                self.assertEqual(result['payload_bytes'], 3)
                self.assertEqual(result['body'], data.decode())
                headers, chunk, end = [c.args[0] for c in sock.sendall.call_args_list]
                self.assertIn(b'Transfer-Encoding: chunked', headers)
                self.assertNotIn(b'Content-Length', headers)
                self.assertEqual((chunk, end), (b'3\r\nabc\r\n', b'0\r\n\r\n'))
                sock.sendall.side_effect = [None, BrokenPipeError()]
                with self.assertRaises(BrokenPipeError):
                    rungs.post_over_cap(path)
                sock.sendall.side_effect = None
                sock.makefile.return_value = io.BytesIO(response[:-1])
                with self.assertRaises(ValueError):
                    rungs.post_over_cap(path)
                chunked = (b'HTTP/1.1 413 Too Large\r\nTransfer-Encoding: chunked\r\n\r\n%x\r\n' % len(data)
                           + data + b'\r\n0\r\n')
                for trailers in (b'', b'X-Check: ok\r\n'):
                    with self.subTest(trailers=trailers):
                        sock.makefile.return_value = io.BytesIO(chunked + trailers + b'\r\n')
                        self.assertEqual(rungs.post_over_cap(path)['body'], data.decode())
                        sock.makefile.return_value = io.BytesIO(chunked + trailers)
                        with self.assertRaises(ValueError):
                            rungs.post_over_cap(path)
