#!/usr/bin/env python3
"""Run from GH runner: probe candidate CU proxies (HTTP forward proxy / SOCKS5).
Reads files of masscan -oL lines; prints JSON lines for responsive proxies."""
import re,socket,json,sys,time,concurrent.futures

UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
API='http://ip-api.com/json/?fields=query,country,countryCode,city,isp'
def http_abs(ip,port,timeout=5.0):
    try:
        s=socket.create_connection((ip,port),timeout=timeout); s.settimeout(timeout)
        req=(f"GET {API} HTTP/1.1\r\nHost: ip-api.com\r\nUser-Agent: {UA}\r\nAccept: */*\r\nProxy-Connection: close\r\nConnection: close\r\n\r\n").encode()
        s.sendall(req); d=b''
        while len(d)<4096:
            b=s.recv(4096)
            if not b: break
            d+=b
        s.close()
        t=d.decode('latin1','replace')
        if '"countryCode"' in t:
            st=t.split('\r\n',1)[0]
            j=json.loads(t[t.find('{'):t.rfind('}')+1])
            return {'kind':'http','status':st,'geo':j}
        return None
    except Exception as e:
        return None
def socks5_abs(ip,port,timeout=5.0):
    try:
        s=socket.create_connection((ip,port),timeout=timeout); s.settimeout(timeout)
        s.sendall(b'\x05\x01\x00'); r=s.recv(2)
        if r!=b'\x05\x00': s.close(); return None
        host='ip-api.com'; hp=80
        s.sendall(b'\x05\x01\x00\x03'+bytes([len(host)])+host.encode()+hp.to_bytes(2,'big'))
        r=s.recv(10)
        if len(r)<2 or r[1]!=0: s.close(); return None
        req=(f"GET /json/?fields=query,country,countryCode,city,isp HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {UA}\r\nConnection: close\r\n\r\n").encode()
        s.sendall(req); d=b''
        while len(d)<4096:
            b=s.recv(4096)
            if not b: break
            d+=b
        s.close()
        t=d.decode('latin1','replace')
        if '"countryCode"' in t:
            j=json.loads(t[t.find('{'):t.rfind('}')+1])
            return {'kind':'socks5','geo':j}
        return None
    except Exception:
        return None
def one(ip,port):
    r=http_abs(ip,port)
    if r: return {'ip':ip,'port':port,**r}
    r=socks5_abs(ip,port)
    if r: return {'ip':ip,'port':port,**r}
    return {'ip':ip,'port':port,'kind':'none'}
if __name__=='__main__':
    files=sys.argv[1:]
    targets=[]
    for fn in files:
        for l in open(fn,errors='ignore'):
            m=re.search(r'open tcp (\d+) (\S+)',l)
            if m: targets.append((m.group(2),int(m.group(1))))
    targets=sorted(set(targets))
    print('TARGETS',len(targets),flush=True)
    res=[]
    t0=time.time()
    with concurrent.futures.ThreadPoolExecutor(32) as ex:
        for r in ex.map(lambda x: one(*x), targets):
            res.append(r)
    for r in res:
        if r['kind']!='none':
            g=r.get('geo',{})
            print('PROXYHIT',r['kind'],r['ip'],r['port'],g.get('countryCode'),g.get('city'),g.get('isp'),'exit=',g.get('query'),flush=True)
    print('DONE',len(res),'in',round(time.time()-t0,1),'s',flush=True)
