#!/usr/bin/env python3
# r137-watch v2: probe apretaste edge from GitHub Actions (Azure egress); write state/lc_status.json
# v2 changes: retry-once on fetch errors for home/bundle; mark transient errors (HOME_ST ERR / BUNDLE_ST ERR / mirror ERR)
# and suppress cascading bundle diffs when home fetch fails.
import http.client, json, time, re, hashlib, os, sys, urllib.request

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
HOST = 'apretaste.com'
MIRRORS = ['mamirriqui.online', 'mamirriqui.store', 'papirriqui.online', 'papirriqui.store']
OAST = 'dcr073ef5ot78h0u2jagzfin954y4o557.oast.pro'
STATE_DIR = 'state'
STATUS = os.path.join(STATE_DIR, 'lc_status.json')
HIST = os.path.join(STATE_DIR, 'lc_history.jsonl')
COMMIT_MSG = os.path.join(STATE_DIR, '_commit_msg.txt')

BASELINE = {
    'bundle_name': 'index.f4f4fa32.js',
    'bundle_etag': '6b3664b5-13d67c',
    'bundle_lm': 'Thu, 31 Dec 2026 14:20:37 GMT',
    'bundle_md5': '7fab20faf4659cd5bfcb65788c5604b7',
    'build_version': '3',
    'home_st': 200,
    'login_code_class': 'CFBLOCK',
    'login_code_st': 403,
    'pct2fmanage_st': 404,
    'manage_class': 'CFBLOCK',
}

def nowz():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

def norm_etag(v):
    if not v:
        return ''
    v = v.strip()
    if v.startswith('W/'):
        v = v[2:]
    return v.strip('"')

def req(host, method, path, body=None, headers=None, timeout=25):
    c = http.client.HTTPSConnection(host, timeout=timeout)
    h = {'User-Agent': UA, 'Accept': 'application/json, text/plain, */*' if 'api' in path else 'text/html,application/xhtml+xml,*/*;q=0.8',
         'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8', 'Origin': 'https://' + host, 'Referer': 'https://' + host + '/'}
    if body is not None:
        h['Content-Type'] = 'application/json'; h['Content-Length'] = str(len(body))
    if headers:
        h.update(headers)
    try:
        c.request(method, path, body=body, headers=h)
        r = c.getresponse(); data = r.read(); st = r.status
        hs = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        return {'st': st, 'len': len(data), 'hs': hs, 'full': data}
    except Exception as e:
        return {'st': 'ERR', 'len': 0, 'hs': {}, 'full': b'', 'err': repr(e)[:120]}

def req_retry(host, method, path, body=None, headers=None, tries=2, delay=2.0):
    r = req(host, method, path, body=body, headers=headers)
    n = 1
    while r['st'] == 'ERR' and n < tries:
        time.sleep(delay)
        r = req(host, method, path, body=body, headers=headers)
        n += 1
    r['tries'] = n
    return r

def klass(r):
    t = r.get('full', b'').decode('utf-8', 'replace')
    if 'Sorry, you have been blocked' in t:
        return 'CFBLOCK'
    if r.get('st') == 'ERR':
        return 'ERR'
    return 'APP'

def head_text(r, n=160):
    return r.get('full', b'')[:n].decode('utf-8', 'replace').replace('\n', ' ').strip()

def main():
    os.makedirs(STATE_DIR, exist_ok=True)
    ts = nowz()
    try:
        prev = json.load(open(STATUS))
    except Exception:
        prev = {}

    out = {'ts': ts, 'wf_run': os.environ.get('GITHUB_RUN_ID', ''), 'script': 'r137_watch_v2', 'baseline': BASELINE}
    reasons = []  # list of (text, transient)

    # 1. home (retry once on fetch error)
    r = req_retry(HOST, 'GET', '/')
    txt = r['full'].decode('utf-8', 'replace')
    m = re.findall(r'index\.[0-9a-fA-F]+\.[a-z0-9]+', txt) + re.findall(r'assets/[A-Za-z0-9_.\-]+\.js', txt)
    bname = ''
    for cand in m:
        if cand.startswith('assets/index.') and cand.endswith('.js'):
            bname = cand.split('/')[-1]; break
    out['home'] = {'st': r['st'], 'len': r['len'], 'bundle_re': bname, 'tries': r.get('tries', 1),
                   'err': r.get('err', ''),
                   'etag': norm_etag(r['hs'].get('etag', '')), 'lm': r['hs'].get('last-modified', ''),
                   'bv': r['hs'].get('x-build-version', '')}
    home_failed = (r['st'] == 'ERR') or (r['st'] != 200 and not bname)
    if home_failed:
        reasons.append(('HOME_ST %s' % r['st'], True))
    elif r['st'] != BASELINE['home_st']:
        reasons.append(('HOME_ST %s' % r['st'], False))
    time.sleep(0.6)

    # 2. bundle
    b = {'name': bname, 'path': '/assets/' + bname if bname else '', 'st': None}
    bundle_err = False
    if bname:
        rb = req_retry(HOST, 'GET', '/assets/' + bname)
        b.update({'st': rb['st'], 'len': rb['len'], 'etag': norm_etag(rb['hs'].get('etag', '')),
                  'lm': rb['hs'].get('last-modified', ''), 'md5': hashlib.md5(rb['full']).hexdigest() if rb['st'] == 200 else '',
                  'tries': rb.get('tries', 1), 'err': rb.get('err', '')})
        bundle_err = (rb['st'] == 'ERR')
        time.sleep(0.6)
    out['bundle'] = b

    # 3. init
    ri = req_retry(HOST, 'POST', '/api/v1/init', body=b'{}')
    sid = ''
    try:
        sid = json.loads(ri['full']).get('token', '')
    except Exception:
        pass
    out['init'] = {'st': ri['st'], 'len': ri['len'], 'bv': ri['hs'].get('x-build-version', ''), 'sid_len': len(sid),
                   'tries': ri.get('tries', 1)}
    SH = {'Cookie': 'sid=' + sid, 'X-App-Token': sid} if sid else {}
    time.sleep(0.6)

    # 4. login_code (neutral JSON, single attempt)
    lc = json.dumps({'email': 'lucia.martinez1987@gmail.com', 'code': '11111'}).encode()
    rl = req_retry(HOST, 'POST', '/api/v1/login_code', body=lc, headers=SH)
    out['login_code'] = {'st': rl['st'], 'len': rl['len'], 'class': klass(rl), 'cf_ray': rl['hs'].get('cf-ray', ''),
                         'tries': rl.get('tries', 1), 'body': head_text(rl)}
    time.sleep(0.6)

    # 5. %2fmanage/unpaid
    rp = req_retry(HOST, 'GET', '/%2fmanage/unpaid')
    out['pct2fmanage'] = {'st': rp['st'], 'len': rp['len'], 'class': klass(rp), 'tries': rp.get('tries', 1), 'body': head_text(rp, 80)}
    time.sleep(0.6)

    # 6. /manage/
    rm = req_retry(HOST, 'GET', '/manage/')
    out['manage'] = {'st': rm['st'], 'len': rm['len'], 'class': klass(rm), 'tries': rm.get('tries', 1)}
    time.sleep(0.6)

    # 7. mirrors init x4
    mir = {}
    for h in MIRRORS:
        rx = req_retry(h, 'POST', '/api/v1/init', body=b'{}')
        mir[h] = {'st': rx['st'], 'len': rx['len'], 'bv': rx['hs'].get('x-build-version', ''), 'tries': rx.get('tries', 1)}
        time.sleep(0.5)
    out['mirrors'] = mir

    # diffs vs baseline (home/bundle comparisons only when fetched OK)
    if not home_failed:
        if out['home']['st'] != BASELINE['home_st']:
            reasons.append(('HOME_ST %s' % out['home']['st'], False))
        if bname != BASELINE['bundle_name']:
            reasons.append(('BUNDLE_NAME %s->%s' % (BASELINE['bundle_name'], bname or 'NONE'), not bool(bname)))
        if bundle_err:
            reasons.append(('BUNDLE_ST ERR', True))
        elif b.get('st') is not None:
            if b['st'] != 200:
                reasons.append(('BUNDLE_ST %s' % b['st'], False))
            if b.get('etag', '') != BASELINE['bundle_etag']:
                reasons.append(('BUNDLE_ETAG %s->%s' % (BASELINE['bundle_etag'], b.get('etag', '')), False))
            if b.get('lm', '') != BASELINE['bundle_lm']:
                reasons.append(('BUNDLE_LM %s->%s' % (BASELINE['bundle_lm'], b.get('lm', '')), False))
            if b.get('md5', '') != BASELINE['bundle_md5']:
                reasons.append(('BUNDLE_MD5 %s->%s' % (BASELINE['bundle_md5'], b.get('md5', '')), False))
    if out['login_code']['class'] != BASELINE['login_code_class']:
        reasons.append(('LOGIN_CODE_APP st=%s class=%s' % (out['login_code']['st'], out['login_code']['class']), False))
    if out['init']['st'] != 200 or out['init']['bv'] != BASELINE['build_version']:
        reasons.append(('BUILD_VERSION %s->%s init_st=%s' % (BASELINE['build_version'], out['init']['bv'], out['init']['st']),
                        out['init']['st'] == 'ERR'))
    if out['manage']['class'] != BASELINE['manage_class']:
        reasons.append(('MANAGE_CLASS %s->%s st=%s' % (BASELINE['manage_class'], out['manage']['class'], out['manage']['st']), False))
    if out['pct2fmanage']['st'] != BASELINE['pct2fmanage_st']:
        reasons.append(('PCT2FMANAGE_ST %s->%s' % (BASELINE['pct2fmanage_st'], out['pct2fmanage']['st']), out['pct2fmanage']['st'] == 'ERR'))
    for h, v in mir.items():
        if v['st'] != 200 or v['bv'] != BASELINE['build_version']:
            reasons.append(('MIRROR %s st=%s bv=%s' % (h, v['st'], v['bv']), v['st'] == 'ERR'))

    rtexts = [x[0] for x in reasons]
    hit = bool(rtexts)
    transient = hit and all(x[1] for x in reasons)
    sig = '|'.join(sorted(rtexts))[:200]
    out['diffs'] = rtexts
    out['hit'] = hit
    out['transient'] = transient
    out['reasons'] = rtexts
    out['hit_sig'] = sig

    # OAST ping once per new hit signature
    if hit and prev.get('hit_sig') != sig:
        try:
            u = 'http://%s/r137-hit-%s?ts=%d' % (OAST, re.sub(r'[^A-Za-z0-9_.-]+', '_', sig)[:60], int(time.time()))
            urllib.request.urlopen(u, timeout=15).read()
            out['oast_pinged'] = u
        except Exception as e:
            out['oast_pinged'] = 'ERR ' + repr(e)[:80]

    with open(STATUS, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    hrec = {'ts': ts, 'bundle': bname, 'etag': b.get('etag', ''), 'md5': b.get('md5', '')[:8], 'bv': out['init']['bv'],
            'home': out['home']['st'], 'lc': [out['login_code']['st'], out['login_code']['class']],
            'pct2f': out['pct2fmanage']['st'], 'manage': [out['manage']['st'], out['manage']['class']],
            'mir': [v['st'] for v in mir.values()], 'hit': hit, 'transient': transient, 'diffs': rtexts}
    lines = []
    try:
        lines = open(HIST).read().splitlines()
    except Exception:
        pass
    lines.append(json.dumps(hrec, ensure_ascii=False))
    lines = lines[-600:]
    with open(HIST, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    msg = ('HIT r137-watch: ' + sig) if hit else ('chore: r137-watch %s ok bundle=%s bv=%s lc=%s/%s' % (ts, bname, out['init']['bv'], out['login_code']['st'], out['login_code']['class']))
    with open(COMMIT_MSG, 'w') as f:
        f.write(msg.replace('\n', ' ')[:240])
    print(json.dumps({'ts': ts, 'hit': hit, 'transient': transient, 'reasons': rtexts, 'bundle': bname, 'bv': out['init']['bv'],
                      'login_code': out['login_code']['st'], 'login_code_class': out['login_code']['class'],
                      'home': out['home']['st'], 'pct2fmanage': out['pct2fmanage']['st'], 'manage': out['manage']['st']}, ensure_ascii=False))

if __name__ == '__main__':
    main()
