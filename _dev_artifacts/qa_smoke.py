import urllib.request, json, time
hdrs = {'Content-Type':'application/json'}
# Get fresh token
req = urllib.request.Request('http://127.0.0.1:8000/api/v1/auth/login', data=json.dumps({'username':'admin','password':'adminPass12'}).encode(), headers={'Content-Type':'application/json'}, method='POST')
tok = json.loads(urllib.request.urlopen(req).read().decode())['access_token']
hdrs['Authorization'] = 'Bearer ' + tok
# Now call /qa/ask three times in quick succession
for i, q in enumerate(['engineering zorkon flibbertigibbet', 'antidisestablishmentarianism pneumonoultramicroscopic', 'streaming RAG tools']):
    data = json.dumps({'question':q}).encode()
    r = urllib.request.Request('http://127.0.0.1:8000/api/v1/qa/ask', data=data, headers=hdrs, method='POST')
    try:
        resp = urllib.request.urlopen(r, timeout=10)
        b = json.loads(resp.read().decode())
        print('call', i+1, 'OK conf=', b['confidence'], 'src=', len(b['sources']))
    except urllib.error.HTTPError as e:
        print('call', i+1, 'HTTP', e.code, ':', e.read().decode()[:200])
