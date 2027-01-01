"""Small D2 raw-byte fixtures. Python checks shape, not component acceptance."""
import argparse
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gen import MEDIA_T


def cases():
    pad = b'A' * MEDIA_T
    image = b'{"model":"test","input":[{"role":"user","content":[{"type":"input_image","image_url":"'
    end = b'"}]}]}'
    path = '/input/0/content/0/image_url'
    for delta in (-1, 0, 1):
        yield f'image-T{delta:+}', image + b'A' * (MEDIA_T + delta) + end, [path] if delta >= 0 else []

    escapes = br'\"\\\/\b\f\n\r\t\u0000\ud83d\ude80<>&' + '雪\u2028'.encode()
    yield 'escapes-unicode', image + pad + escapes + end, [path]
    yield 'chat', (b'{"model":"test","messages":[{"role":"user","content":['
                   b'{"type":"image_url","image_url":{"url":"' + pad + b'"}}]}]}'), [
                       '/messages/0/content/0/image_url/url']
    yield 'file', (b'{"type":"input_file","file_data":"' + pad + b'"}'), ['/file_data']
    yield 'data-url', b'{"extra":"data:image/png;base64,' + pad + b'"}', ['/extra']
    yield 'signature', (b'{"model":"test","messages":[{"role":"assistant","content":['
                        b'{"type":"thinking","thinking":"test","signature":"synthetic"}]},'
                        b'{"role":"user","content":[{"type":"image","source":{"type":"base64",'
                        b'"media_type":"image/png","data":"' + pad + b'"}}]}]}'), [
                            '/messages/1/content/0/source/data']
    yield 'affinity-numbers-duplicates', (
        br'{"prompt_cache_key":"synthetic","metadata":{"affinity":"a","affinity":"b"},'
        br'"n":18446744073709551617,"scale":1e3,"image_url":"' + pad + b'"}'), ['/image_url']
    yield 'inline', (b'{"text":"' + pad + b'","type":"function_call_output","output":"' + pad +
                     b'","url":"' + pad + b'","data":"' + pad + b'"}'), []
    yield 'deep', b'[' * 160 + b'{"image_url":"' + pad + b'"}' + b']' * 160, None
    for name, tail in [('escape', br'\q'), ('hex', br'\u12xz'), ('control', b'\x01'),
                       ('utf8', b'\xff'), ('high', br'\ud800'), ('low', br'\udc00')]:
        yield name, image + pad + tail + end, None
    yield 'truncated', image + pad + b'\\', None
    yield 'invalid-skeleton', image + pad + end[:-1] + b',}', None


def check(name, body, external):
    try:
        value = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        assert name in {'escape', 'hex', 'control', 'utf8', 'truncated', 'invalid-skeleton'}, name
        return
    assert external is not None or name in {'deep', 'high', 'low'}, name
    for path in external or []:
        item = value
        for part in path.split('/')[1:]:
            item = item[int(part)] if isinstance(item, list) else item[part]
        assert isinstance(item, str) and len(item.encode()) >= MEDIA_T, name
    if name.startswith('image-T'):
        size = len(value['input'][0]['content'][0]['image_url'])
        assert size == MEDIA_T + int(name[-2:]) and bool(external) == (size >= MEDIA_T), name
    if name == 'inline':
        assert all(len(value[key]) >= MEDIA_T for key in ('text', 'output', 'url', 'data'))
    if name == 'affinity-numbers-duplicates':
        assert body.count(b'"affinity"') == 2 and b'1e3' in body and value['n'] > 2**64


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit', action='store_true', help='write raw fixtures as JSON Lines')
    args = parser.parse_args()
    if not __debug__:
        parser.error('assertions must be enabled')
    seen = set()
    for name, body, external in cases():
        assert name not in seen, name
        seen.add(name)
        check(name, body, external)
        if args.emit:
            print(json.dumps({
                'name': name, 'external': external,
                'lane': 'rejection-parity' if external is None else 'differential',
                'body_b64': base64.b64encode(body).decode('ascii'),
            }))
    if not args.emit:
        print(f'{len(seen)} synthetic fixtures checked; no component replay')
