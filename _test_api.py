import urllib.request, urllib.error, json

series_ids = [
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.272123398257168239653655006815',
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.100225287222365663678666836860',
    '1.3.6.1.4.1.14519.5.2.1.6279.6001.229096941293122177107846044795',
]

for sid in series_ids:
    try:
        r = urllib.request.urlopen(f'http://127.0.0.1:5000/get_series_preview/{sid}')
        d = json.loads(r.read().decode())
        print(f'OK: {sid[:60]}... shape={d.get("metadata",{}).get("shape","?")}')
    except urllib.error.HTTPError as e:
        print(f'FAIL {e.code}: {sid[:60]}... body={e.read().decode()[:300]}')
    except Exception as ex:
        print(f'ERROR: {sid[:60]}... {ex}')