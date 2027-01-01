// R156: Hola residential P2P exit probe across non-CU countries -> CF trace + init + login_code
const { chromium } = require('/tmp/pw/node_modules/playwright-core');
const { execSync } = require('child_process');
const fs=require('fs');
const https=require('https');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const log=(...a)=>console.log('R156', ...a);
const sh=(cmd,to=30000)=>new Promise(resolve=>{ try{ const out=execSync(cmd,{timeout:to,maxBuffer:1024*1024}).toString(); resolve(out.trim()); }catch(e){ resolve('ERR '+(e.stdout?e.stdout.toString():'').trim()+String(e.message).slice(0,120)); } });
const UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36';
function post(url, body){
  return new Promise((resolve)=>{
    try{
      const u=new URL(url);
      const req=https.request({hostname:u.hostname, path:u.pathname+u.search, method:'POST', headers:{'User-Agent':UA,'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body||''),'Origin':'https://hola.org','Referer':'https://hola.org/'}, timeout:20000}, res=>{
        let d=''; res.on('data',c=>d+=c); res.on('end',()=>resolve({st:res.statusCode, body:d}));
      });
      req.on('timeout',()=>{ try{req.destroy();}catch(e){} resolve({st:'TIMEOUT', body:''}); });
      req.on('error',e=>resolve({st:'ERR', body:String(e)}));
      if(body) req.write(body); req.end();
    }catch(e){ resolve({st:'ERR', body:String(e)}); }
  });
}
(async()=>{
  const ext='/tmp/hola_ext';
  const prof='/tmp/hola_prof156';
  fs.mkdirSync(prof,{recursive:true});
  const ctx=await chromium.launchPersistentContext(prof, {
    executablePath:'/tmp/cft/chrome-linux64/chrome', headless:true,
    args:[`--disable-extensions-except=${ext}`,`--load-extension=${ext}`,'--no-sandbox']
  });
  const cap={uuid:null,key:null,bi_url:'',bi_resp:'',bi_body:'',z:null};
  ctx.on('request', req=>{ const u=req.url(); if(/client\.hola\.org/.test(u)){
    if(/background_init/.test(u)){ const m=u.match(/uuid=([0-9a-f]{32})/); if(m) cap.uuid=m[1]; cap.bi_url=u; cap.bi_body=req.postData()||''; }
    if(/zgettunnels/.test(u) && !cap.z){ cap.z={url:u, body:req.postData()||''}; }
  }});
  ctx.on('response', async res=>{ const u=res.url(); try{
    if(/background_init/.test(u)){ const t=await res.text(); cap.bi_resp=t.slice(0,300); try{ const j=JSON.parse(t); if(j.key) cap.key=String(j.key); }catch(e){} }
  }catch(e){} });
  let sw=ctx.serviceWorkers()[0];
  if(!sw){ const w=await ctx.newPage(); await w.goto('chrome-extension://hgjpapipdinojiecpiacaapacghglicf/js/popup.html',{timeout:20000}).catch(()=>{}); await sleep(3000); sw=ctx.serviceWorkers()[0] || await ctx.waitForEvent('serviceworker',{timeout:20000}).catch(()=>null); }
  if(!sw){ log('NO_SW'); await ctx.close(); process.exit(1); }
  await sleep(5000);
  const p1=await ctx.newPage();
  await p1.goto('http://ip-api.com/json/?fields=query',{timeout:20000}).catch(()=>{});
  await sleep(500);
  let tab1=null; try{ tab1=await sw.evaluate(()=>self.be_bg_main.tabs.get('active.id')); }catch(e){}
  let r1='nosw';
  try{ r1=await sw.evaluate(async (tabId)=>{ try{ const res=self.be_bg_main.be_vpn.unblock_action({url:'http://ip-api.com/', country:'us', tab_id:tabId, no_reload:true, skip_trial:true, src:'ui'}); return await Promise.race([Promise.resolve(res).then(()=> 'ok'), new Promise(r=>setTimeout(()=>r('timeout'),25000))]); }catch(e){ return 'err '+e; } }, tab1); }catch(e){ r1='evalerr '+e; }
  log('UNBLOCK', r1);
  for(let i=0;i<12 && !cap.z; i++) await sleep(1000);
  log('BI_URL', (cap.bi_url||'').slice(0,300), 'BI_BODY', (cap.bi_body||'').slice(0,400), 'BI_RESP', (cap.bi_resp||'').slice(0,200));
  log('ZFIRST', JSON.stringify(cap.z||null).slice(0,1200));
  const uuid=cap.uuid, key=cap.key;
  log('UUID', uuid||'', 'KEY', key||'');
  if(!uuid){ log('NO_UUID'); await ctx.close(); return; }
  let zq = cap.z? cap.z.url : 'https://client.hola.org/client_cgi/zgettunnels?country=us&limit=3&ext_ver=1.265.619&browser=chrome&product=cws&src_country=US&is_premium=0';
  let zb = cap.z && cap.z.body ? cap.z.body : `uuid=${uuid}&session_key=${key}&install_ts=${Date.now()}&install_ver=1.265.619`;
  log('TEMPLATE', zq.slice(0,220), 'BODY', zb.slice(0,300));
  const countries=(process.env.R156_COUNTRIES||'es,mx,co,ar,us,cl,pe').split(',');
  const seen={};
  for(const cc of countries){
    let url=zq.replace(/([?&]country=)[a-zA-Z_]+/, '$1'+cc).replace(/([?&]limit=)\d+/, '$1'+(process.env.R156_LIMIT||'3'));
    const r=await post(url, zb);
    let j={}; try{ j=JSON.parse(r.body); }catch(e){}
    const zt=(j.ztun&&(j.ztun[cc]||j.ztun[cc.toUpperCase()]||Object.values(j.ztun)[0]))||[];
    const ak=j.agent_key||'';
    log('ZGET', cc, 'ST', r.st, 'LEN', r.body.length, 'AK', ak, 'N', zt.length, 'TYPES', JSON.stringify(j.agent_types||{}), 'IPLIST', JSON.stringify(j.ip_list||{}), 'ZTUN', JSON.stringify(zt));
    if(!ak || !zt.length){ log('ZRAW', cc, r.body.slice(0,600)); await sleep(400); continue; }
    const list=zt.slice(0, parseInt(process.env.R156_PER||'3',10));
    for(const t of list){
      const hp=String(t).replace(/^HTTP\s+/,'');
      const px='http://'+hp;
      const user=`user-uuid-${uuid}-is_prem-0`;
      const auth=`--proxy-user '${user}:${ak}'`;
      const ipapi=await sh(`curl -s -m 15 -x ${px} ${auth} 'http://ip-api.com/json/?fields=query,country,countryCode,regionName,city,isp,org,as'`);
      const trace=await sh(`curl -s -m 15 -x ${px} ${auth} 'https://www.cloudflare.com/cdn-cgi/trace' | grep -E '^(ip|loc|colo)=' | tr '\\n' ' '`);
      const init=await sh(`curl -s -m 20 -x ${px} ${auth} -X POST 'https://apretaste.com/api/v1/init' -H 'Content-Type: application/json' -H 'User-Agent: ${UA}' -H 'Accept: application/json, text/plain, */*' -d '{}' -w '\\n__ST__%{http_code} %{size_download}'`);
      let sid=''; try{ sid=JSON.parse(init.split('\n')[0]).token||''; }catch(e){}
      log('EXIT', cc, hp, 'IPAPI', ipapi.replace(/\n/g,' ').slice(0,320));
      log('EXIT', cc, hp, 'TRACE', trace.slice(0,200), 'INIT', init.replace(/\n/g,' ').slice(0,260), 'SID', sid.slice(0,8));
      if(sid){
        const lc=await sh(`curl -s -m 20 -x ${px} ${auth} -X POST 'https://apretaste.com/api/v1/login_code' -H 'Content-Type: application/json' -H 'User-Agent: ${UA}' -H 'Accept: application/json, text/plain, */*' -H 'Accept-Language: es-ES,es;q=0.9' -H 'X-App-Token: ${sid}' -H 'Cookie: sid=${sid}' -H 'Origin: https://apretaste.com' -H 'Referer: https://apretaste.com/' -d '{"email":"willia.mbera.coz@googlemail.com","code":"00000"}' -w '\\n__ST__%{http_code} %{size_download}'`);
        log('LOGIN_CODE', cc, hp, lc.replace(/\n/g,' ').slice(0,700));
        seen[cc+':'+hp]=lc.replace(/\n/g,' ').slice(0,300);
      }
      await sleep(400);
    }
    await sleep(500);
  }
  log('DONE');
  await ctx.close().catch(()=>{});
})().catch(e=>{ console.log('R156 FATAL', String(e).slice(0,500)); process.exit(1); });
