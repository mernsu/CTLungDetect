import urllib.request, json, gzip, numpy as np
sid = '1.3.6.1.4.1.14519.5.2.1.6279.6001.272123398257168239653655006815'
r = urllib.request.urlopen(f'http://127.0.0.1:5000/get_volume_mesh/{sid}')
raw = r.read()
if raw[:2] == b'\x1f\x8b': raw = gzip.decompress(raw)
d = json.loads(raw.decode())
verts = np.array(d['v']).reshape(-1, 3)
print(f'Vertex count: {len(verts)}')
print(f'X range: [{verts[:, 0].min():.1f}, {verts[:, 0].max():.1f}]')
print(f'Y range: [{verts[:, 1].min():.1f}, {verts[:, 1].max():.1f}]')
print(f'Z range: [{verts[:, 2].min():.1f}, {verts[:, 2].max():.1f}]')
print()
markers = d.get('nm', [])
for m in markers:
    print(f'Nodule num={m["num"]}: pos=({m["pos"][0]:.1f}, {m["pos"][1]:.1f}, {m["pos"][2]:.1f})')