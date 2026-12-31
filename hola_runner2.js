const { chromium } = require('/tmp/pw/node_modules/playwright-core');
const fs=require('fs');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const log=(...a)=>console.log('R142', ...a);
(async()=>{
  const ext='/tmp/hola_ext';
  const prof='/tmp/hola_prof2';
  fs.mkdirSync(prof,{recursive:true});
  const ctx=await chromium.launchPersistentContext(prof, {
    executablePath:'/tmp/cft/chrome-linux64/chrome', headless:true,
    args:[`--disable-extensions-except=${ext}`,`--load-extension=${ext}`,'--no-sandbox']
  });
  ctx.on('request', req=>{ const u=req.url(); if(/client\.hola\.org|client\.c6gj|client\.zspeed/.test(u)) log('HREQ', req.method(), u.slice(0,300)); });
  ctx.on('response', async res=>{ const u=res.url(); if(/client\.hola\.org|client\.c6gj|client\.zspeed/.test(u)){ let b=''; try{ b=(await res.text()).slice(0,500); }catch(e){ b='(nobody)'; } log('HRES', res.status(), u.slice(0,200), 'BODY', b.replace(/\s+/g,' ').slice(0,400)); } });
  let sw=ctx.serviceWorkers()[0];
  if(!sw){ const w=await ctx.newPage(); await w.goto('chrome-extension://hgjpapipdinojiecpiacaapacghglicf/js/popup.html',{timeout:20000}).catch(()=>{}); await sleep(3000); sw=ctx.serviceWorkers()[0] || await ctx.waitForEvent('serviceworker',{timeout:20000}).catch(()=>null); }
  if(!sw){ log('NO_SW'); await ctx.close(); process.exit(1); }
  log('SW', sw.url());
  await sleep(5000);
  await sw.evaluate(async()=>{
    const d=await new Promise(res=>chrome.storage.local.get('bext_config_last',x=>res(x)));
    let c=d.bext_config_last; if(!c) return;
    let o=(typeof c==='string')?JSON.parse(c):c; let ch=false;
    const walk=(o)=>{ if(!o||typeof o!=='object')return; for(const k of Object.keys(o)){ if(k==='exclude_countries'&&Array.isArray(o[k])){ const n=o[k].filter(x=>String(x).toLowerCase()!=='cu'); if(n.length!==o[k].length){o[k]=n;ch=true;} } else walk(o[k]); } };
    walk(o); if(ch) await new Promise(res=>chrome.storage.local.set({bext_config_last:o},()=>res(1)));
  });
  // ---- ip-api unblock cu
  const p1=await ctx.newPage();
  await p1.goto('http://ip-api.com/json/?fields=query,country,countryCode,city,isp',{timeout:20000}).catch(e=>log('nav1',e.message.slice(0,40)));
  await sleep(800);
  log('BEFORE_IP', await p1.evaluate(()=>document.body.innerText.match(/"query":\s*"[^"]*"[^}]*/)?.[0]||'').catch(()=>''));
  const tab1=await sw.evaluate(()=>self.be_bg_main.tabs.get('active.id'));
  const r1=await sw.evaluate(async (tabId)=>{
    const b=self.be_bg_main; const out={tabId};
    try{
      const res=b.be_vpn.unblock_action({url:'http://ip-api.com/', country:'cu', tab_id:tabId, no_reload:true, skip_trial:true, src:'ui'});
      out.awaited=await Promise.race([Promise.resolve(res).then(()=> 'ok'), new Promise(r=>setTimeout(()=>r('timeout'),25000))]);
    }catch(e){ out.err=String(e); }
    await new Promise(r=>setTimeout(r,6000));
    try{ out.events = b.be_vpn.events_to_str().slice(-3000); }catch(e){ out.events=String(e); }
    try{ out.ruleattr = JSON.stringify(b.be_rule.attributes).slice(0,800); }catch(e){}
    try{ const p=await new Promise(res=>chrome.proxy.settings.get({},d=>res(d))); const d=p.value.pacScript.data; out.pac_len=d.length; const i=d.indexOf('ip-api'); out.pac_ipapi = i>=0? d.slice(Math.max(0,i-200), i+400):'notfound'; }catch(e){ out.pacerr=String(e); }
    return out;
  }, tab1);
  log('UNBLOCK1', JSON.stringify(r1).slice(0,4000));
  await sleep(2000);
  await p1.reload({timeout:20000}).catch(e=>log('rel1',e.message.slice(0,40)));
  await sleep(2500);
  log('AFTER_IP', await p1.evaluate(()=>{ const m=document.body.innerText.match(/\{[\s\S]*?"query":[\s\S]*?\}/); return m? m[0].replace(/\s+/g,' ').slice(0,400): 'nojson'; }).catch(()=>'fail'));

  // ---- apretaste unblock cu
  const p2=await ctx.newPage();
  await p2.goto('https://apretaste.com/',{timeout:30000,waitUntil:'commit'}).catch(e=>log('nav2',e.message.slice(0,40)));
  await sleep(1500);
  const tab2=await sw.evaluate(()=>self.be_bg_main.tabs.get('active.id'));
  const r2=await sw.evaluate(async (tabId)=>{
    const b=self.be_bg_main; const out={tabId};
    try{
      const res=b.be_vpn.unblock_action({url:'https://apretaste.com/', country:'cu', tab_id:tabId, no_reload:true, skip_trial:true, src:'ui'});
      out.awaited=await Promise.race([Promise.resolve(res).then(()=> 'ok'), new Promise(r=>setTimeout(()=>r('timeout'),25000))]);
    }catch(e){ out.err=String(e); }
    await new Promise(r=>setTimeout(r,6000));
    try{ out.events = b.be_vpn.events_to_str().slice(-2500); }catch(e){}
    try{ const p=await new Promise(res=>chrome.proxy.settings.get({},d=>res(d))); const d=p.value.pacScript.data; const i=d.indexOf('apretaste'); out.pac_ap = i>=0? d.slice(Math.max(0,i-200), i+400):'notfound'; }catch(e){}
    return out;
  }, tab2);
  log('UNBLOCK2', JSON.stringify(r2).slice(0,3500));
  await sleep(2500);
  await p2.reload({timeout:30000,waitUntil:'commit'}).catch(e=>log('rel2',e.message.slice(0,40)));
  await sleep(3000);
  log('P2_TITLE', await p2.evaluate(()=>document.title+' | '+document.body.innerText.length).catch(()=>'fail'));
  const res=await p2.evaluate(async()=>{
    const out={};
    const r1=await fetch('/api/v1/init',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const t1=await r1.text(); out.init={status:r1.status,len:t1.length,body:t1.slice(0,120)};
    let sid=''; try{sid=JSON.parse(t1).token||'';}catch(e){}
    if(sid){
      const r2=await fetch('/api/v1/login_code',{method:'POST',headers:{'Content-Type':'application/json','X-App-Token':sid,'Cookie':'sid='+sid},body:JSON.stringify({email:'r142probe@example.com',code:'11111'})});
      const t2=await r2.text(); out.login_code={status:r2.status,len:t2.length,title:(t2.match(/<title>([^<]*)</)||[])[1]||'',body:t2.slice(0,300)};
      const r3=await fetch('/api/v1/profile_private',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
      out.profile_private={status:r3.status,len:(await r3.text()).length};
    }
    return out;
  }).catch(e=>({evalerr:String(e)}));
  log('RESULT', JSON.stringify(res));
  await ctx.close().catch(()=>{});
})();
