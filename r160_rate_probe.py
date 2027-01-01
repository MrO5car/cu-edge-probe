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
try:
    with urllib.request.urlopen("https://www.cloudflare.com/cdn-cgi/trace", timeout=15) as r:
        tr=r.read().decode(); print("R160P TRACE", [l for l in tr.splitlines() if l.startswith(('ip=','loc='))], flush=True)
except Exception as e: print("R160P TRACEERR", e)
rq=urllib.request.Request("https://account.proton.me/api/auth/v4/sessions",data=b"{}",headers=dict(H,**{"x-pm-uid":"","x-enforce-unauthsession":"1"}),method="POST")
try:
    with urllib.request.urlopen(rq,timeout=20) as r: j=json.loads(r.read()); uid,tok=j["UID"],j["AccessToken"]
except Exception as e: print("R160P SESSERR", e); uid=tok=None
if tok:
    t0=time.time(); codes=[]
    for i in range(12):
        st,b=post("https://account.proton.me/api/auth/v4/info",{"Username":f"zzq_ghp_{t0:.0f}_{i}@proton.me","Intent":"Auto"},{"Authorization":"Bearer "+tok,"x-pm-uid":uid})
        codes.append((round(time.time()-t0,1), st))
    print("R160P BURST", json.dumps(codes), flush=True)
    time.sleep(15)
    t0=time.time(); codes=[]
    for i in range(6):
        st,b=post("https://account.proton.me/api/auth/v4/info",{"Username":f"zzq_ghq_{t0:.0f}_{i}@proton.me","Intent":"Auto"},{"Authorization":"Bearer "+tok,"x-pm-uid":uid})
        codes.append((round(time.time()-t0,1), st))
        time.sleep(2)
    print("R160P SPACED2", json.dumps(codes), flush=True)
print("R160P DONE", flush=True)
