#!/usr/bin/env python3
"""Proton captcha v1 API solver (2D puzzle). Pure stdlib + PIL.
Usage:
  capsolve.py init <hv_token> [purpose]         -> init contest, save /tmp/r160/cap/sess.json, fetch bg/puzzle
  capsolve.py analyze [dir]                     -> solve puzzle, print answer + offsets
  capsolve.py validate [dir] [--submit]         -> call /validate with computed answer, print result
  capsolve.py finalize [dir]                    -> call /finalize, print responseRaw
  capsolve.py solve <hv_token>                  -> init+analyze+validate+finalize (full)
"""
import sys, os, json, base64, zlib, urllib.request, urllib.parse, struct, time

BASE = "https://account-api.proton.me/captcha/v1/api"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

import http.cookiejar
_CJ = http.cookiejar.CookieJar()
_OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_CJ))

def http_get(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)

def api_init(hv_token, purpose="login", challenge_type="2D", lang="en"):
    q = {"purpose": purpose, "token": hv_token, "challengeType": challenge_type,
         "displayedLang": lang, "supportedLangs": lang + "-US", "parentURL": "https://account.proton.me/login"}
    st, body, _ = http_get(f"{BASE}/init?{urllib.parse.urlencode(q)}")
    d = json.loads(body)
    if d.get("status") != "initialized":
        raise RuntimeError(f"init failed {st}: {body[:300]}")
    return d

def fetch_assets(session_token, outdir):
    st1, bg, h1 = http_get(f"{BASE}/bg?token={session_token}")
    st2, pz, h2 = http_get(f"{BASE}/puzzle?token={session_token}")
    open(os.path.join(outdir, "bg.jpg"), "wb").write(bg)
    open(os.path.join(outdir, "puzzle.png"), "wb").write(pz)
    return st1, h1.get("Content-Type"), st2, h2.get("Content-Type")

def wy(e):
    if not e:
        return [0]
    t = e[0]; n = 1; r = [t]; out = []
    for s in e[1:]:
        if s == t:
            if len(r) > 1 or len(r) >= 32767:
                r.pop(); out.append(-len(r)); out.extend(r); r = []
            n += 1
        elif n > 1 or n >= 32767:
            out.append(n); out.append(t); n = 1; r = [s]
        else:
            r.append(s)
        t = s
    if len(r) > 1:
        out.append(-len(r)); out.extend(r)
    else:
        out.append(n); out.append(t)
    out.append(0)
    return out

def encode_clientdata(x, y, buttons, elapsed, rendered=(370, 400)):
    o = wy(x) + wy(y) + wy(buttons) + wy(elapsed) + wy([rendered[0], rendered[1]])
    raw = struct.pack("<%dh" % len(o), *o)
    h = bytearray(zlib.compress(raw))
    h[0] ^= 150; h[1] ^= 181
    return base64.b64encode(bytes(h)).decode()

def solve_images(bg_path, pz_path):
    from PIL import Image
    bg = Image.open(bg_path).convert("RGB"); pz = Image.open(pz_path)
    W, H = bg.size; px = bg.load()
    PW, PH = pz.size; pp = pz.load(); ap = pz.getchannel("A").load()
    pm = [[ap[x, y] > 128 for x in range(PW)] for y in range(PH)]
    # piece opaque bbox
    pxs = [x for y in range(PH) for x in range(PW) if pm[y][x]]
    pys = [y for y in range(PH) for x in range(PW) if pm[y][x]]
    pbox = (min(pxs), min(pys), max(pxs), max(pys))
    # dark components
    def isdark(p):
        r, g, b = p; return max(r, g, b) < 110 and (max(r, g, b) - min(r, g, b)) < 30
    mask = [[isdark(px[x, y]) for x in range(W)] for y in range(H)]
    seen = [[False] * W for _ in range(H)]
    comps = []
    for y in range(H):
        for x in range(W):
            if mask[y][x] and not seen[y][x]:
                st = [(x, y)]; seen[y][x] = True; pts = []
                while st:
                    cx, cy = st.pop(); pts.append((cx, cy))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < W and 0 <= ny < H and mask[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True; st.append((nx, ny))
                if 40 <= len(pts) <= 6000:
                    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                    bw = max(xs) - min(xs) + 1; bh = max(ys) - min(ys) + 1
                    if 35 <= bw <= 70 and 35 <= bh <= 70 and len(pts) > 0.5 * bw * bh:
                        comps.append({"n": len(pts), "x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)})
    # border pixels of piece
    border = []
    for y in range(3, PH - 3):
        for x in range(3, PW - 3):
            if pm[y][x]:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if not pm[y + dy][x + dx]:
                        border.append((x, y, dx, dy)); break
    def score(box_x, box_y, depth=3, out=4):
        s = 0; n = 0
        for x, y, dx, dy in border:
            cx = x - depth * dx; cy = y - depth * dy
            if not (3 <= cx < PW - 3 and 3 <= cy < PH - 3): continue
            p = pp[cx, cy][:3]
            bx = box_x + x + out * dx; by = box_y + y + out * dy
            if 0 <= bx < W and 0 <= by < H:
                q = px[bx, by]
                s += sum(abs(p[i] - q[i]) for i in range(3)) / 3; n += 1
        return s / n if n else 999
    # piece opaque bbox starts at (pbox[0],pbox[1]); dark hole bbox + 2px outline should coincide with piece opaque bbox
    cands = []
    for c in comps:
        box_x = c["x0"] - 2 - pbox[0]
        box_y = c["y0"] - 2 - pbox[1]
        sc = score(box_x, box_y)
        # also refine +-2
        best = (sc, box_x, box_y)
        for ddy in range(-2, 3):
            for ddx in range(-2, 3):
                s2 = score(box_x + ddx, box_y + ddy)
                if s2 < best[0]: best = (s2, box_x + ddx, box_y + ddy)
        cands.append({"hole": c, "box": [box_x, box_y], "score": sc, "best": [best[0], best[1], best[2]]})
    cands.sort(key=lambda c: c["score"])
    best = cands[0]
    bx, by = best["box"]
    # JS client answer = sprite box top-left + (0.25, -0.5); submit rounded box
    return {"pbox": pbox, "piece_size": [PW, PH], "bg_size": [W, H], "cands": cands,
            "answer": [bx, by], "answer_js": [bx + 0.25, by - 0.5]}

def make_payload(ans, sx=120, sy=140, ex=None, ey=None, ms=900, n=24):
    if ex is None: ex = sx + 10; ey = sy + 10
    xs = [sx + round((ex - sx) * i / (n - 1)) for i in range(n)]
    ys = [sy + round((ey - sy) * i / (n - 1)) for i in range(n)]
    buttons = [1] * n
    elapsed = [round(ms * i / (n - 1)) for i in range(n)]
    cd = encode_clientdata(xs, ys, buttons, elapsed)
    return {"x": ans[0], "y": ans[1], "answers": [{"x": ans[0], "y": ans[1]}], "clientData": cd}

def api_validate(session_token, contest_id, payload, purpose="login"):
    q = urllib.parse.urlencode({"token": session_token, "contestId": contest_id, "purpose": purpose})
    req = urllib.request.Request(f"{BASE}/validate?{q}", headers={
        "User-Agent": UA, "pcaptcha": json.dumps(payload, separators=(",", ":")),
        "Content-Type": "application/json", "Origin": "https://account-api.proton.me"})
    try:
        with _OPENER.open(req, timeout=20) as r:
            return r.status, r.read().decode(errors="replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace"), dict(e.headers)

def api_finalize(session_token, contest_id, purpose="login"):
    q = urllib.parse.urlencode({"contestId": contest_id, "token": session_token, "purpose": purpose})
    return http_get(f"{BASE}/finalize?{q}", headers={"Origin": "https://account-api.proton.me"})

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    d = "/tmp/r160/cap"
    sj = os.path.join(d, "sess.json")
    if cmd == "init":
        hv = sys.argv[2]
        purpose = sys.argv[3] if len(sys.argv) > 3 else "login"
        r = api_init(hv, purpose)
        st = fetch_assets(r["token"], d)
        r2 = {"hv_token": hv, "purpose": purpose, "contestId": r["contestId"], "session": r["token"],
              "init": {k: (v if k != "challenges" else len(v)) for k, v in r.items() if k != "token"},
              "assets": st}
        json.dump(r2, open(sj, "w"))
        print(json.dumps(r2))
    elif cmd == "analyze":
        res = solve_images(os.path.join(d, "bg.jpg"), os.path.join(d, "puzzle.png"))
        json.dump(res, open(os.path.join(d, "solve.json"), "w"))
        print(json.dumps(res, indent=1))
    elif cmd == "validate":
        s = json.load(open(sj)); res = json.load(open(os.path.join(d, "solve.json")))
        ans = res["answer"]
        payload = make_payload(ans)
        st, body, hd = api_validate(s["session"], s["contestId"], payload, s["purpose"])
        print("STATUS", st)
        print("BODY", body[:800])
        out = {"status": st, "body": body, "answer": ans, "payload_meta": {k: payload[k] for k in ("x", "y", "answers")}}
        json.dump(out, open(os.path.join(d, "validate.json"), "w"))
    elif cmd == "finalize":
        s = json.load(open(sj))
        st, body, hd = api_finalize(s["session"], s["contestId"], s["purpose"])
        print("STATUS", st)
        print("BODY", body[:800])
        open(os.path.join(d, "finalize.txt"), "wb").write(body if isinstance(body, bytes) else body.encode())
        json.dump({"status": st, "body": body.decode(errors="replace") if isinstance(body, bytes) else body}, open(os.path.join(d, "finalize.json"), "w"))
    elif cmd == "solve":
        hv = sys.argv[2]
        purpose = sys.argv[3] if len(sys.argv) > 3 else "login"
        r = api_init(hv, purpose)
        fetch_assets(r["token"], d)
        res = solve_images(os.path.join(d, "bg.jpg"), os.path.join(d, "puzzle.png"))
        ans = res["answer"]
        payload = make_payload(ans)
        st, body, hd = api_validate(r["token"], r["contestId"], payload, purpose)
        print("VALIDATE", st, body[:500])
        out = {"hv_token": hv, "purpose": purpose, "contestId": r["contestId"], "session": r["token"],
               "answer": ans, "validate_status": st, "validate_body": body[:800]}
        if st == 200 and '"ok":true' in body.replace(" ", "").lower():
            fst, fbody, fhd = api_finalize(r["token"], r["contestId"], purpose)
            out["finalize_status"] = fst
            out["finalize_body"] = fbody.decode(errors="replace")[:800]
            print("FINALIZE", fst, out["finalize_body"][:500])
        json.dump(out, open(os.path.join(d, "solve_full.json"), "w"))
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
