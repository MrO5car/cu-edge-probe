const { chromium } = require('/tmp/pw/node_modules/playwright-core');
const { execSync } = require('child_process');
const fs=require('fs');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const log=(...a)=>console.log('R142', ...a);
const sh=(cmd)=>new Promise(resolve=>{ try{ const out=execSync(cmd,{timeout:60000,maxBuffer:1024*1024}).toString(); resolve(out); }catch(e){ resolve('ERR '+(e.stdout?e.stdout.toString():'')+String(e.message).slice(0,100)); } });
(async()=>{
  const ext='/tmp/hola_ext';
  const prof='/tmp/hola_prof3';
  fs.mkdirSync(prof,{recursive:true});
  const ctx=await chromium.launchPersistentContext(prof, {
    executablePath:'/tmp/cft/chrome-linux64/chrome', headless:true,
    args:[`--disable-extensions-except=${ext}`,`--load-extension=${ext}`,'--no-sandbox']
  });
  const cap={};
  ctx.on('request', req=>{ const u=req.url(); if(/background_init/.test(u)){ const m=u.match(/uuid=([0-9a-f]+)/); if(m) cap.uuid=m[1]; if(req.postData()) cap.bi_post=req.postData().slice(0,300); } });
  ctx.on('response', async res=>{ const u=res.url(); try{ if(/client\.hola\.org.*(zgettunnels|background_init)/.test(u)){ cap[u.includes('zgettunnels')?'zget_'+u.includes('country=cu'):'bi']= await res.text(); } }catch(e){} });
  let sw=ctx.serviceWorkers()[0];
  if(!sw){ const w=await ctx.newPage(); await w.goto('chrome-extension://hgjpapipdinojiecpiacaapacghglicf/js/popup.html',{timeout:20000}).catch(()=>{}); await sleep(3000); sw=ctx.serviceWorkers()[0] || await ctx.waitForEvent('serviceworker',{timeout:20000}).catch(()=>null); }
  if(!sw){ log('NO_SW'); await ctx.close(); process.exit(1); }
  await sleep(6000);
  await sw.evaluate(async()=>{
    const d=await new Promise(res=>chrome.storage.local.get('bext_config_last',x=>res(x)));
    let c=d.bext_config_last; if(!c) return;
    let o=(typeof c==='string')?JSON.parse(c):c; let ch=false;
    const walk=(o)=>{ if(!o||typeof o!=='object')return; for(const k of Object.keys(o)){ if(k==='exclude_countries'&&Array.isArray(o[k])){ const n=o[k].filter(x=>String(x).toLowerCase()!=='cu'); if(n.length!==o[k].length){o[k]=n;ch=true;} } else walk(o[k]); } };
    walk(o); if(ch) await new Promise(res=>chrome.storage.local.set({bext_config_last:o},()=>res(1)));
  });
  // trigger cu unblock on ip-api.com to get zgettunnels
  const p1=await ctx.newPage();
  await p1.goto('http://ip-api.com/json/?fields=query,country,countryCode',{timeout:20000}).catch(()=>{});
  await sleep(500);
  const tab1=await sw.evaluate(()=>self.be_bg_main.tabs.get('active.id'));
  const r1=await sw.evaluate(async (tabId)=>{
    const b=self.be_bg_main;
    try{ const res=b.be_vpn.unblock_action({url:'http://ip-api.com/', country:'cu', tab_id:tabId, no_reload:true, skip_trial:true, src:'ui'});
      return await Promise.race([Promise.resolve(res).then(()=> 'ok'), new Promise(r=>setTimeout(()=>r('timeout'),25000))]); }catch(e){ return 'err '+e; }
  }, tab1);
  log('UNBLOCK1', r1);
  for(let i=0;i<10 && !cap['zget_true']; i++) await sleep(1000);
  log('BI', cap.bi||'', 'BI_POST', cap.bi_post||'');
  log('ZGET_RAW', (cap['zget_true']||'').slice(0,1500));
  let ak='',ztuns=[];
  try{ const z=JSON.parse(cap['zget_true']||'{}'); ak=z.agent_key||''; ztuns=(z.ztun&&z.ztun.cu)||[]; log('ZKEYS', Object.keys(z).join(',')); }catch(e){ log('zparse err', String(e)); }
  log('AGENT_KEY', ak, 'UUID', cap.uuid||'', 'ZTUNS', JSON.stringify(ztuns));
  if(!ak || !ztuns.length){ await ctx.close(); return; }
  const USER=`user-uuid-${cap.uuid}-is_prem-0`;
  const UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36';
  for(const t of ztuns){
    const hp=t.replace(/^HTTP\s+/,''); const px='http://'+hp;
    log('==== AGENT', hp);
    log('IPAPI', (await sh(`curl -s -m 25 -x ${px} --proxy-user '${USER}:${ak}' 'http://ip-api.com/json/?fields=query,country,countryCode,city,isp,org'`)).slice(0,300));
    log('CF_TRACE', (await sh(`curl -s -m 25 -x ${px} --proxy-user '${USER}:${ak}' 'https://www.cloudflare.com/cdn-cgi/trace' | grep -E '^(ip|loc|colo)=' | tr '\\n' ' '`)).slice(0,200));
    log('AP_TRACE', (await sh(`curl -s -m 25 -x ${px} --proxy-user '${USER}:${ak}' 'https://apretaste.com/cdn-cgi/trace' | grep -E '^(ip|loc|colo|warp)=' | tr '\\n' ' '`)).slice(0,200));
    const init=await sh(`curl -s -m 25 -x ${px} --proxy-user '${USER}:${ak}' -X POST 'https://apretaste.com/api/v1/init' -H 'Content-Type: application/json' -H 'User-Agent: ${UA}' -d '{}' -w '\\n__ST__%{http_code} %{size_download}'`);
    log('INIT', init.replace(/\n/g,' ').slice(0,300));
    let sid=''; try{ sid=JSON.parse(init.split('\n')[0]).token||''; }catch(e){}
    if(sid){
      const lc=await sh(`curl -s -m 25 -x ${px} --proxy-user '${USER}:${ak}' -X POST 'https://apretaste.com/api/v1/login_code' -H 'Content-Type: application/json' -H 'User-Agent: ${UA}' -H 'X-App-Token: ${sid}' -H 'Cookie: sid=${sid}' -H 'Origin: https://apretaste.com' -H 'Referer: https://apretaste.com/' -d '{"email":"r142probe@example.com","code":"11111"}' -w '\\n__ST__%{http_code} %{size_download}'`);
      log('LOGIN_CODE', lc.replace(/\n/g,' ').slice(0,500));
    }
  }
  await ctx.close().catch(()=>{});
})();
