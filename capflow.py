#!/usr/bin/env python3
"""Full Proton captcha v1 API flow in one process (cookie-continuous).
Usage: capflow.py <hv_token> [outdir] [purpose]
Prints JSON summary incl. prefix, session token, finalize status/body.
"""
import sys, os, json, hashlib, time, re, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capsolve as C

def solve_pow(challenges, nzeros):
    g = (nzeros + 3) // 4
    lim = 1 << (4 * g - nzeros)
    out = []
    for e in challenges:
        a = 0
        while True:
            h = hashlib.sha256((str(a) + e).encode()).hexdigest()
            if int(h[:g], 16) < lim:
                out.append(a); break
            a += 1
    return out

def main():
    hv = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else "/tmp/r160/cap"
    purpose = sys.argv[3] if len(sys.argv) > 3 else "login"
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    # A. wrapper (sets cookies, carries prefix)
    st, body, hd = C.http_get(f"https://account-api.proton.me/core/v4/captcha?Token={hv}&ForceWebMessaging=1")
    html = body.decode(errors="replace")
    m = re.search(r"tokenCallback\(response\)\s*\{\s*return sendToken\('([^']*)'\s*\+\s*'([^']*)'\s*\+\s*response\)", html)
    prefix = (m.group(1) + m.group(2)) if m else None
    print("WRAPPER", st, "prefix", prefix, "len", len(prefix) if prefix else 0)
    # B. init
    r = C.api_init(hv, purpose)
    contest, sess, ch, nz = r["contestId"], r["token"], r["challenges"], r["nLeadingZerosRequired"]
    print("INIT contest", contest, "nch", len(ch), "zeros", nz)
    # C. assets + solve
    C.fetch_assets(sess, outdir)
    res = C.solve_images(os.path.join(outdir, "bg.jpg"), os.path.join(outdir, "puzzle.png"))
    ans = res["answer"]
    print("SOLVE ans", ans, "cands", [(c["hole"]["x0"], c["hole"]["y0"], round(c["score"], 1)) for c in res["cands"]])
    # D. pow
    pow1 = solve_pow(ch, nz)
    print("POW1 ok", len(pow1), "%.1fs" % (time.time() - t0))
    # E. validate
    payload = C.make_payload(ans)
    payload["answers"] = pow1
    st, body, hd = C.api_validate(sess, contest, payload, purpose)
    print("VALIDATE1", st, body[:120].replace("\n", " "))
    out = {"hv_token": hv, "purpose": purpose, "prefix": prefix, "contestId": contest, "session": sess,
           "answer": ans, "validate1": [st, body[:200]]}
    if st != 200:
        json.dump(out, open(os.path.join(outdir, "flow.json"), "w"), indent=1); print(json.dumps(out)); return
    # F. finalize 1
    fst, fbody, fhd = C.api_finalize(sess, contest, purpose)
    fb = fbody.decode(errors="replace")
    print("FINALIZE1", fst, fb[:200])
    out["finalize1"] = [fst, fb[:400]]
    if fst == 202:
        # G. secondary init
        q = urllib.parse.urlencode({"contestId": contest, "session": sess, "purpose": purpose})
        st2, b2, h2 = C.http_get(f"{C.BASE}/init?{q}")
        j2 = json.loads(b2)
        print("INIT2", st2, "type", j2.get("challengeType"), "tok_eq", j2.get("token") == sess, "nch", len(j2.get("challenges", [])), "zeros", j2.get("nLeadingZerosRequired"))
        out["init2"] = {"status": st2, "challengeType": j2.get("challengeType"), "nch": len(j2.get("challenges", [])), "zeros": j2.get("nLeadingZerosRequired"), "tok_eq": j2.get("token") == sess}
        ch2, nz2 = j2.get("challenges", []), j2.get("nLeadingZerosRequired", nz)
        pow2 = solve_pow(ch2, nz2)
        print("POW2 ok", len(pow2), "%.1fs" % (time.time() - t0))
        payload2 = C.make_payload(ans)
        payload2["answers"] = pow2
        payload2["powPhase"] = "secondary"
        st3, body3, hd3 = C.api_validate(sess, contest, payload2, purpose)
        print("VALIDATE2", st3, body3[:120].replace("\n", " "))
        out["validate2"] = [st3, body3[:200]]
        if st3 == 200:
            fst2, fbody2, fhd2 = C.api_finalize(sess, contest, purpose)
            fb2 = fbody2.decode(errors="replace")
            print("FINALIZE2", fst2, fb2[:300])
            out["finalize2"] = [fst2, fb2[:600]]
    json.dump(out, open(os.path.join(outdir, "flow.json"), "w"), indent=1)
    print("DONE %.1fs" % (time.time() - t0))

if __name__ == "__main__":
    main()
