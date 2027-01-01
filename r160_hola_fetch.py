#!/usr/bin/env python3
# Fetch Hola tunnels from GH runner egress and print as R160HOLA lines.
import json, time, uuid, urllib.request, urllib.error
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
u=str(uuid.uuid4()); ts=int(time.time()*1000)
def post_json(url, body):
    h={'User-Agent':UA,'Accept':'application/json','Content-Type':'application/json','Origin':'https://hola.org','Referer':'https://hola.org/'}
    rq=urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method='POST')
    with urllib.request.urlopen(rq, timeout=25) as r: return r.status, r.read().decode()
st,b=post_json(f'https://client.hola.org/client_cgi/background_init?ext_ver=1.265.619&install_ts={ts}&browser=chrome&product=cws&uuid={u}', {'login':1,'ver':'1.266.105'})
j=json.loads(b); key=j.get('key'); print('R160HOLA INIT', st, bool(key), flush=True)
countries=['us','de','gb','nl','fr','ca','jp','es','mx','ro','pl','ch','se','it','br','ar','at','be','dk','no','fi','ie','pt','cz','hu','in','sg','au','kr','il','za','tr','gr']
for cc in countries:
    try:
        st,b=post_json(f'https://client.hola.org/client_cgi/zgettunnels?country={cc}&limit=5&ext_ver=1.265.619&browser=chrome&product=cws&src_country=US&is_premium=0', {'uuid':u,'session_key':key,'install_ts':ts,'install_ver':'1.265.619','ping_id':'p'+u[:8]})
        j=json.loads(b)
        if j.get('blocked'):
            print('R160HOLA BLOCK', cc, j.get('blocked'), flush=True); continue
        zt=j.get('ztun',{}).get(cc,[]) or []
        ips=j.get('ip_list',{})
        rec={'cc':cc,'uuid':u,'key':key,'ak':j.get('agent_key'),'ztun':zt,'ips':ips}
        print('R160HOLA '+json.dumps(rec), flush=True)
    except Exception as e:
        print('R160HOLA ERR', cc, str(e)[:100], flush=True)
    time.sleep(0.3)
print('R160HOLA DONE', flush=True)
