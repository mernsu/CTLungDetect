import urllib.request, json, gzip, time

sid = '1.3.6.1.4.1.14519.5.2.1.6279.6001.272123398257168239653655006815'
print(f'Starting mesh generation for: {sid[:60]}...')
t0 = time.time()
try:
    r = urllib.request.urlopen(f'http://127.0.0.1:5000/get_volume_mesh/{sid}')
    raw = r.read()
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    d = json.loads(raw.decode())
    elapsed = time.time() - t0
    if d.get('success'):
        stats = d.get('stats', {})
        vc = stats.get('vc', '?')
        fc = stats.get('fc', '?')
        nc = stats.get('nc', '?')
        df = stats.get('df', '?')
        print(f'OK ({elapsed:.1f}s): verts={vc}, faces={fc}, nodules={nc}, factor={df}')
        print(f'nodule_markers count: {len(d.get("nm", []))}')
        print(f'nodule_surfaces count: {len(d.get("ns", []))}')
    else:
        print(f'FAIL: {d.get("error", "unknown")}')
except urllib.error.HTTPError as e:
    body = e.read().decode()[:800]
    print(f'HTTP {e.code}: {body}')
except Exception as ex:
    print(f'ERROR: {ex}')