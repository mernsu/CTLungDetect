import urllib.request, json, gzip, time

series_ids = [
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.272123398257168239653655006815',
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.100225287222365663678666836860',
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.229096941293122177107846044795',
]

print("=== Testing Flask Direct (port 5000) ===")
for sid in series_ids:
    short = sid[:50]
    try:
        r = urllib.request.urlopen(f'http://127.0.0.1:5000/get_series_preview/{sid}')
        raw = r.read()
        if raw[:2] == b'\x1f\x8b':
            raw = gzip.decompress(raw)
        d = json.loads(raw.decode())
        meta = d.get('metadata', {})
        shape = meta.get('shape', 'N/A')
        ns = d.get('lung_report', {}).get('nodule_status', '?')
        print(f'OK   {short}... shape={shape}, nodule_status={ns}')
    except urllib.error.HTTPError as e:
        body = e.read()
        if body[:2] == b'\x1f\x8b':
            body = gzip.decompress(body)
        print(f'HTTP{e.code} {short}... {body.decode()[:150]}')
    except Exception as ex:
        print(f'ERR  {short}... {ex}')

print("\n=== Testing Vite Proxy (port 5173) ===")
sid = series_ids[0]
try:
    r = urllib.request.urlopen(f'http://127.0.0.1:5173/get_series_preview/{sid}')
    raw = r.read()
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    d = json.loads(raw.decode())
    meta = d.get('metadata', {})
    shape = meta.get('shape', 'N/A')
    slices = meta.get('num_slices', '?')
    print(f'Vite Proxy OK: shape={shape}, slices={slices}')
except urllib.error.HTTPError as e:
    body = e.read()
    print(f'Vite Proxy HTTP{e.code}: {body.decode()[:300]}')
except Exception as ex:
    print(f'Vite Proxy ERROR: {ex}')