#!/usr/bin/env python3
import json, time, urllib.request, urllib.error
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
H={"x-pm-appversion":"web-account@5.10.0","accept":"application/vnd.protonmail.v1+json","content-type":"application/json","x-pm-locale":"en_US","user-agent":UA,"origin":"https://account.proton.me","referer":"https://account.proton.me/login"}
def post(url, body, hdr):
    rq=urllib.request.Request(url,data=json.dumps(body).encode(),headers=dict(H,**hdr),method="POST")
    try:
        with urllib.request.urlopen(rq,timeout=20) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except Exception as e: return 0, str(e)
rq=urllib.request.Request("https://account.proton.me/api/auth/v4/sessions",data=b"{}",headers=dict(H,**{"x-pm-uid":"","x-enforce-unauthsession":"1"}),method="POST")
with urllib.request.urlopen(rq,timeout=20) as r: j=json.loads(r.read()); uid,tok=j["UID"],j["AccessToken"]
t0=time.time(); first429=None; n200=0; seq=[]
for i in range(80):
    st,b=post("https://account.proton.me/api/auth/v4/info",{"Username":f"zzq_gq_{t0:.0f}_{i}@proton.me","Intent":"Auto"},{"Authorization":"Bearer "+tok,"x-pm-uid":uid})
    seq.append(st)
    if st==200: n200+=1
    if st==429 and first429 is None: first429=(i, round(time.time()-t0,1))
print("R160Q total", len(seq), "n200", n200, "first429", first429, "elapsed", round(time.time()-t0,1), flush=True)
print("R160Q seq", ''.join('.' if s==200 else ('X' if s==429 else str(s)[0]) for s in seq), flush=True)
print("R160Q DONE", flush=True)
