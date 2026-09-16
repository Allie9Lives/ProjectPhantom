// ==UserScript==
// @name         ProjectPhantom · Transfer Explorer
// @namespace    ProjectPhantom
// @version      1.0.7
// @description  Search schools and browse course equivalencies in a clean interface.
// @match        https://widgets.collegetransfer.net/EquivWidget*
// @match        https://www.ut.edu/admissions/transfer-admissions/transfer-credits-to-ut*
// @match        https://ut.edu/admissions/transfer-admissions/transfer-credits-to-ut*
// @grant        GM_xmlhttpRequest
// @connect      courseatlasservices.azurewebsites.net
// @connect      www.google.com
// @connect      t0.gstatic.com
// @connect      t1.gstatic.com
// @connect      t2.gstatic.com
// @connect      t3.gstatic.com
// @run-at       document-idle
// ==/UserScript==

(() => {
  'use strict';
  // The embedded widget cannot resize its cross-origin parent. Run this small
  // sizing helper on the UTampa page, and the normal explorer inside the frame.
  if (typeof location !== 'undefined' && /^(www\.)?ut\.edu$/.test(location.hostname)) {
    const enhanced=new WeakSet();
    const style=document.createElement('style');
    style.textContent=`.phantom-frame-tools{display:flex;justify-content:flex-end;align-items:center;gap:14px;margin:0 0 10px;font:14px/1.5 system-ui,sans-serif}.phantom-frame-tools button,.phantom-frame-tools a{padding:9px 14px;border:1px solid #b52335;border-radius:8px;background:#fff;color:#9c2030;text-decoration:none;cursor:pointer}.phantom-frame-container:fullscreen{display:flex!important;flex-direction:column!important;width:100vw!important;height:100vh!important;padding:12px!important;box-sizing:border-box;background:#f5f6f8;overflow:hidden}.phantom-frame-container:fullscreen iframe{flex:1!important;min-height:0!important;height:0!important;width:100%!important}.phantom-frame-container:fullscreen .phantom-frame-tools{flex:none}`;
    document.documentElement.append(style);
    function enlargeFrames(){
      for(const frame of document.querySelectorAll('iframe[src]')){
        let url;try{url=new URL(frame.src,location.href);}catch{continue;}
        if(url.origin!=='https://widgets.collegetransfer.net'||!url.pathname.startsWith('/EquivWidget')||enhanced.has(frame))continue;
        enhanced.add(frame);
        // Keep the existing iframe in place to preserve its loaded state.
        frame.style.setProperty('width','100%','important');
        frame.style.setProperty('max-width','none','important');
        frame.style.setProperty('height','85vh','important');
        frame.style.setProperty('min-height','820px','important');
        frame.style.setProperty('display','block','important');
        frame.style.setProperty('border','1px solid #e0e5e9');
        frame.style.setProperty('border-radius','12px');
        const container=frame.parentElement;
        container.classList.add('phantom-frame-container');
        const toolbar=document.createElement('div');toolbar.className='phantom-frame-tools';
        const expand=document.createElement('button');expand.type='button';expand.textContent='Expand view';
        const separate=document.createElement('a');separate.textContent='Open in a new tab';separate.href=url.href;separate.target='_blank';separate.rel='noopener noreferrer';
        expand.onclick=async()=>{
          try{if(document.fullscreenElement===container)await document.exitFullscreen();else await container.requestFullscreen();}
          catch{expand.textContent='Use “Open in a new tab”';}
        };
        document.addEventListener('fullscreenchange',()=>{expand.textContent=document.fullscreenElement===container?'Exit expanded view':'Expand view';});
        if(typeof container.requestFullscreen!=='function')expand.hidden=true;
        toolbar.append(expand,separate);container.insertBefore(toolbar,frame);
      }
    }
    enlargeFrames();
    new MutationObserver(enlargeFrames).observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});
    return;
  }
  if (document.getElementById('phantom-transfer')) return;
  const BASE = 'https://courseatlasservices.azurewebsites.net/odata/v2/';
  const KEYS = {schools:'aaa46c88-b7d4-4eb0-b2bf-e62783d5759b',courses:'754dc412-ca84-492f-b597-9e64da4ffcf7'};
  const expand = 'Equivalency,Equivalency/SourceCourses,Equivalency/TargetCourses,Equivalency/SourceCourses/UnfilteredCourse,Equivalency/TargetCourses/UnfilteredCourse';
  const select = 'Equivalency/EquivalencyId,Equivalency/SourceCourses/*,Equivalency/TargetCourses/*,Equivalency/SourceCourses/UnfilteredCourse/StartDate,Equivalency/SourceCourses/UnfilteredCourse/EndDate,Equivalency/TargetCourses/UnfilteredCourse/StartDate,Equivalency/TargetCourses/UnfilteredCourse/EndDate';
  let schools=[], records=[], filtered=[], selected=null, generation=0, page=0;
  const pending=new Set();
  const host=document.createElement('div'); host.id='phantom-transfer';
  host.style.cssText='position:fixed;inset:0;z-index:2147483647;background:#f5f6f8';
  const root=host.attachShadow({mode:'open'});
  root.innerHTML=`<style>
  :host{color:#192a38;font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color-scheme:light}*{box-sizing:border-box}button,input,select{font:inherit}button{cursor:pointer}button:disabled{opacity:.45;cursor:default}button,input,select{border:1px solid #cdd6df;border-radius:9px;padding:10px 13px;background:white;color:#192a38}button:hover:enabled{background:#fff0f0}input:focus,button:focus-visible,select:focus{outline:3px solid #e9a2a8;outline-offset:2px}button.primary{background:#b52335;color:white;border-color:#b52335}header{background:var(--destination-color,#b52335);color:white;padding:24px 32px;display:flex;align-items:center;justify-content:space-between;gap:20px}header p{color:#fff;margin:3px 0}h1{font-size:25px;letter-spacing:-.6px;margin:0}h2{font-size:20px;margin:0 0 5px}.brand{color:#fff;font-size:11px;font-weight:700;letter-spacing:2px;margin-bottom:5px}.scroll{height:100%;overflow:auto;background:#f5f6f8}main{max-width:1440px;margin:auto;padding:25px 32px}.destination{display:flex;align-items:center;gap:15px;margin-bottom:23px}.destination strong{display:block}.destination-badge{display:flex;align-items:center;gap:12px;color:var(--school-color,#b52335)}.destination-badge .muted{color:inherit}.destination-icon{display:grid;place-items:center;width:48px;height:48px;flex:none;border:1px solid currentColor;border-radius:12px;background:white}.destination-icon svg{width:29px;height:29px}.destination-icon img{width:32px;height:32px;object-fit:contain}.route-heading{flex:1;min-width:0}.route-heading h2{margin:0;overflow-wrap:anywhere}.school-identity{display:flex;flex-direction:column;gap:5px;min-width:0}.school-identity strong{display:block;overflow-wrap:anywhere}.route-label{display:block;font-size:11px;font-weight:600;letter-spacing:.6px;line-height:1.4}.route-arrow{width:48px;text-align:center;color:#71828d;font-size:24px;line-height:1;margin:10px 0}.route-heading #subtitle{margin-top:18px}.route-toolbar{align-items:flex-start}.route-toolbar .route-heading{flex-basis:280px}.detail-destination{margin-top:0}.debug-footer{border-top:1px solid #dce1e5;margin-top:24px;padding-top:16px}.debug-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:14px}.debug-footer summary{width:fit-content;padding:8px 0}.debug-footer label{font-size:13px;color:#657784}.sort-control{margin-top:14px}.sort-control select{width:100%}.muted{color:#657784;font-size:13px}details{margin-left:auto}summary{cursor:pointer;font-size:13px}.layout{display:grid;grid-template-columns:310px minmax(0,1fr);gap:24px}.panel{background:white;border:1px solid #e0e5e9;border-radius:14px;padding:21px;box-shadow:0 3px 10px #18334204}label{display:block;font-size:12px;font-weight:650;margin-bottom:6px}form{display:flex;gap:8px}form input{min-width:0;width:100%}.school-list{max-height:550px;overflow:auto;margin-top:14px}.school{display:block;width:100%;text-align:left;margin:0 0 8px;padding:13px;border-color:#e0e5e9}.school strong,.school span{display:block}.school[aria-pressed=true]{border-color:#b52335;background:#fff1f2}.school strong{font-size:14px}.school .school-heading{display:flex;align-items:center;justify-content:space-between;gap:12px}.school-heading strong{min-width:0}.school .signal{display:inline-flex;align-items:flex-end;gap:3px;flex:0 0 auto;height:24px}.signal i{display:block;width:6px;border-radius:2px;background:#dce1e5}.signal i:nth-child(1){height:8px}.signal i:nth-child(2){height:16px}.signal i:nth-child(3){height:24px}.signal.low{--signal:#c5323f}.signal.medium{--signal:#bd8b12}.signal.high{--signal:#218052}.signal i.filled{background:var(--signal)}.filter-help{font-size:12px;color:#657784;margin:6px 0 0}.check input{accent-color:#b52335}.filters{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:20px 0 14px}.filters input{width:100%}.toolbar,.pagination{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;table-layout:fixed}th{font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#657784;background:#f7f9fa;padding:12px}td{vertical-align:top;padding:17px 12px;border-bottom:1px solid #e5e9ed}th.arrow,td.arrow{width:38px;color:#b52335;text-align:center;padding-left:0;padding-right:0}.course+.course{border-top:1px dashed #d6dfe4;margin-top:12px;padding-top:12px}.code{font-weight:750;font-size:15px}.title{font-size:13px;margin:3px 0}.meta{font-size:11px;color:#657784}.badge{font-size:10px;border-radius:4px;padding:2px 5px;background:#fce8eb;color:#9c2030}.empty{padding:70px 20px;text-align:center;color:#657784}.empty strong{font-size:19px;display:block;color:#354d5b;margin-bottom:8px}.pagination{margin-top:18px;font-size:13px}.status{padding:12px 0;min-height:45px;font-size:13px;color:#526978}.status.error{color:#9e362c}.note{font-size:11px;color:#71828d;margin-top:18px}.settings{width:320px;max-width:100%;margin-top:14px;background:white;padding:18px;border:1px solid #d0dae1;border-radius:10px;box-shadow:0 12px 35px #371b2322}.settings input{width:100%;margin-bottom:10px}.check{display:flex;gap:8px;align-items:center}.check input{width:auto}#cancel{padding:5px 10px;font-size:12px} [hidden]{display:none!important}@media(max-width:850px){header{padding:18px}main{padding:18px}.layout{grid-template-columns:1fr}.school-list{max-height:220px}.filters{grid-template-columns:1fr}.destination{align-items:flex-start}h1{font-size:21px}header p{font-size:12px}details{margin-left:0}.settings{right:18px}.panel{padding:16px}}
  </style><div class="scroll"><header><div><div class="brand">PROJECTPHANTOM</div><h1>Transfer Explorer</h1><p>Build: alpha 0.7</p></div></header><main>
  <div class="destination"><div id="destination-badge" class="destination-badge"><span id="destination-icon" class="destination-icon" aria-hidden="true"></span><div><span class="muted">TRANSFERRING TO</span><strong id="destination">University of Tampa</strong></div></div></div>
  <div class="layout"><aside class="panel"><h2>Find your school</h2><p class="muted">Search the institution you’re transferring from.</p><label for="school-query">School name</label><form id="search-form"><input id="school-query" placeholder="e.g. Florida" autocomplete="off"><button class="primary" type="submit">Search</button></form><div class="sort-control"><label for="school-sort">Sort schools</label><select id="school-sort"><option value="support" selected>Highest supported</option><option value="alphabetical">Alphabetical</option></select></div><div id="school-status" class="status" role="status" aria-live="polite">Loading schools…</div><div id="schools" class="school-list" tabindex="0" aria-label="Schools"></div><button id="more-schools" hidden>Load more schools</button><p class="muted">Equivalencies: red 0–49 · yellow 50–199 · green 200+. Counts do not guarantee transfer approval.</p></aside>
  <section class="panel"><div class="toolbar route-toolbar"><div class="route-heading"><div id="source-badge" class="destination-badge"><span id="source-icon" class="destination-icon" aria-hidden="true" hidden></span><div class="school-identity"><span id="source-label" class="route-label" hidden>TRANSFERRING FROM</span><h2 id="heading">Course equivalents</h2></div></div><div id="route-arrow" class="route-arrow" aria-hidden="true" hidden>↓</div><div id="detail-destination-badge" class="destination-badge detail-destination" hidden><span id="detail-destination-icon" class="destination-icon" aria-hidden="true"></span><div class="school-identity"><span class="route-label">TRANSFERRING TO</span><strong id="detail-destination-name">University of Tampa</strong></div></div><div id="subtitle" class="muted">Choose a school to explore its transfer mappings.</div></div><button id="export" disabled>Export CSV</button></div>
  <div class="filters"><div><label for="source-filter">Your course</label><input id="source-filter" placeholder="Code or title, e.g. ACG 2021" disabled></div><div><label for="target-filter">Equivalent course</label><input id="target-filter" placeholder="Code or title, e.g. ACC 202" disabled></div></div>
  <div class="toolbar"><label class="check"><input id="hide-ended" type="checkbox" checked disabled aria-describedby="date-help">Hide courses with expired dates</label><button id="cancel" hidden>Cancel loading</button></div><p id="date-help" class="filter-help">Hides matches if either course has an end date before today. Courses without an end date stay visible.</p><div id="result-status" class="status" role="status" aria-live="polite"></div>
  <div id="empty" class="empty"><strong>See where your credits could take you</strong>Start by finding your school on the left.</div><div id="table" class="table-wrap" hidden><table><thead><tr><th>Your course</th><th class="arrow" aria-label="maps to">→</th><th>Equivalent course</th></tr></thead><tbody id="rows"></tbody></table></div><div id="pagination" class="pagination" hidden><button id="previous">← Previous</button><span id="page-label"></span><button id="next">Next →</button></div><p class="note">Data from CollegeTransfer.Net. Course dates are shown as supplied; missing dates do not confirm current eligibility. Final credit decisions belong to the receiving institution.</p></section></div><footer class="debug-footer"><details id="debug-mode"><summary>Debug mode</summary><div class="debug-actions"><button id="change-destination" aria-expanded="false" aria-controls="destination-settings">Change destination</button><button id="close">Original widget</button></div><div id="destination-settings" class="settings" hidden><label for="target">Receiving institution ID</label><input id="target" type="number" min="1" value="1006"><button id="apply">Apply destination</button><p class="muted">UTampa is 1006. Other destinations require their institution ID.</p></div></details></footer></main></div>`;
  document.documentElement.append(host);
  const $=id=>root.getElementById(id);
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  // Fixed count bands stay consistent across searches and pages.
  function signalLevel(value) {
    if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value)) || Number(value)<0)
      return {bars:0,level:'unknown',label:'Equivalency count unavailable'};
    const count=Number(value), bars=count<50?1:count<200?2:3;
    const level=['unknown','low','medium','high'][bars];
    return {bars,level,label:`${count} active equivalencies; ${level} count. Red: 0–49; yellow: 50–199; green: 200+. Counts are not transfer guarantees.`};
  }
  function signal(value) {
    const rating=signalLevel(value);
    return `<span class="signal ${rating.level}" role="img" aria-label="${esc(rating.label)}" title="${esc(rating.label)}">${[1,2,3].map(n=>`<i aria-hidden="true" class="${n<=rating.bars?'filled':''}"></i>`).join('')}</span>`;
  }
  const code=c=>[c.Prefix,c.Number,c.Suffix].filter(Boolean).join(' ');
  const text=cs=>cs.map(c=>`${code(c)} ${c.Title||''}`).join(' ').toLowerCase();
  const date=v=>{if(!v)return null; const m=String(v).match(/^\/Date\((-?\d+)/);const d=new Date(m?Number(m[1]):v);return Number.isNaN(d.getTime())?null:d;};
  const dateLabel=v=>date(v)?.toISOString().slice(0,10)||'';
  function status(id,message,error=false){$(id).textContent=message;$(id).classList.toggle('error',error);}
  function cancel(){generation++;for(const p of [...pending])p();pending.clear();$('cancel').hidden=true;return generation;}
  function request(url,token){return new Promise((resolve,reject)=>{
    let handle; const abort=()=>{handle?.abort();pending.delete(abort);reject(new Error('Cancelled'));};pending.add(abort);
    const finish=(fn,value)=>{pending.delete(abort);fn(value);};
    try {handle=GM_xmlhttpRequest({method:'GET',url,timeout:45000,anonymous:true,
      onload:r=>{if(token!==generation)return finish(reject,new Error('Cancelled'));if(r.status<200||r.status>=300)return finish(reject,new Error(`Data service returned HTTP ${r.status}. Please try again.`));
        try{let raw=r.responseText.trim();const m=raw.match(/^[\w$.]+\s*\(([\s\S]*)\)\s*;?$/);const data=JSON.parse(m?m[1]:raw);const body=data.d||data;const rows=Array.isArray(body)?body:(body.value||body.results);if(!Array.isArray(rows))throw new Error();finish(resolve,{rows,next:body['odata.nextLink']||body['@odata.nextLink']||body.__next});}catch{finish(reject,new Error('The data service returned an unreadable response.'));}},
      onerror:()=>finish(reject,new Error('Could not connect. Check your connection and Tampermonkey’s site access.')),
      ontimeout:()=>finish(reject,new Error('The data service timed out. Please try again.'))});}catch{finish(reject,new Error('Enable this script in Tampermonkey, then reload the widget.'));}
  });}
  async function all(endpoint,params,key,token,progress){let offset=0,next=null;const result=[],seen=new Set();
    for(let n=0;n<1000;n++){if(token!==generation)throw new Error('Cancelled');const url=next||BASE+endpoint+'?'+new URLSearchParams({'$format':'json',apikey:key,...params,'$top':'100','$skip':String(offset)});
      const data=await request(url,token);if(!data.rows.length){if(data.next)throw new Error('Unexpected empty page. Please retry.');return result;}
      const fingerprint=JSON.stringify(data.rows);if(seen.has(fingerprint))throw new Error('The service repeated a page. Please retry.');seen.add(fingerprint);result.push(...data.rows);offset+=data.rows.length;progress(offset);
      next=data.next?new URL(data.next,url).href:null;if(next&&new URL(next).origin!==new URL(BASE).origin)throw new Error('Unexpected continuation address from the service.');
    }throw new Error('Too many results. Narrow your search.');
  }
  const target=()=>receiver;
  function resetResults(){resetSourceBrand();$('source-label').hidden=true;$('route-arrow').hidden=true;$('detail-destination-badge').hidden=true;records=[];filtered=[];selected=null;page=0;for(const id of ['source-filter','target-filter']){$(id).value='';$(id).disabled=true;}$('hide-ended').disabled=true;$('heading').textContent='Course equivalents';$('subtitle').textContent='Choose a school to explore its transfer mappings.';render();}
  function course(c){const dates=c.UnfilteredCourse||{};const start=dateLabel(dates.StartDate),end=dateLabel(dates.EndDate);return `<div class="course"><div class="code">${esc(code(c)||'Unspecified course')}</div><div class="title">${esc(c.Title||'Title not supplied')}</div><div class="meta">${c.Credits!=null?esc(c.Credits)+' credits · ':''}${c.MinimumGrade?'Minimum grade '+esc(c.MinimumGrade)+' · ':''}${start||end?esc([start?'From '+start:'',end?'Until '+end:''].filter(Boolean).join(' · ')):'Dates not supplied'}</div>${c.WildcardDescription||c.WildcardRule?'<div class="meta">Rule: '+esc(c.WildcardDescription||c.WildcardRule)+'</div>':''}</div>`;}
  function render(){const a=$('source-filter').value.toLowerCase().trim(),b=$('target-filter').value.toLowerCase().trim();const today=new Date();today.setHours(0,0,0,0);
    filtered=records.filter(e=>text(e.SourceCourses||[]).includes(a)&&text(e.TargetCourses||[]).includes(b)&&(!$('hide-ended').checked||![...(e.SourceCourses||[]),...(e.TargetCourses||[])].some(c=>{const d=date(c.UnfilteredCourse?.EndDate);return d&&d<today;})));
    const pages=Math.max(1,Math.ceil(filtered.length/25));page=Math.min(page,pages-1);$('export').disabled=!filtered.length;$('table').hidden=!filtered.length;$('empty').hidden=!!filtered.length;$('pagination').hidden=!filtered.length;
    $('empty').innerHTML=records.length?'<strong>No courses match these filters</strong>Try a shorter course code or turn off the expired-date filter.':selected?'<strong>No equivalencies to display</strong>Choose another school or retry your selection.':'<strong>See where your credits could take you</strong>Start by finding your school on the left.';
    $('rows').innerHTML=filtered.slice(page*25,(page+1)*25).map(e=>`<tr><td>${(e.SourceCourses||[]).length>1?'<span class="badge">Course group · keep together</span>':''}${(e.SourceCourses||[]).map(course).join('')||'No source course supplied'}</td><td class="arrow">→</td><td>${(e.TargetCourses||[]).map(course).join('')||'No equivalent supplied'}</td></tr>`).join('');
    $('page-label').textContent=`${filtered.length} ${filtered.length===1?'mapping':'mappings'} · Page ${page+1} of ${pages}`;$('previous').disabled=page===0;$('next').disabled=page===pages-1;
  }
  let browse={term:'',offset:0,next:null,done:false,busy:false,seen:new Set()};
  function schoolButton(s) {
    const button=document.createElement('button');button.className='school';
    button.setAttribute('aria-pressed','false');
    button.innerHTML=`<span class="school-heading"><strong>${esc(s.Name)}</strong>${signal(s.ActiveEquivalencies)}</span><span class="muted">${esc([s.City,s.State].filter(Boolean).join(', '))}</span><span class="muted">${esc(s.ActiveEquivalencies??'—')} active equivalencies listed</span>`;
    button.onclick=()=>load(s,button);return button;
  }
  async function moreSchools() {
    const state=browse;
    if(state.busy||state.done||pending.size)return;
    const token=generation;state.busy=true;$('more-schools').disabled=true;
    status('school-status',schools.length?`Loading more… ${schools.length} schools shown`:'Loading schools…');
    const condition=state.term?`substringof('${state.term.replace(/'/g,"''")}',Sender/Name)`:'Sender/Name ne null';
    const params={'$format':'json',apikey:KEYS.schools,'$expand':'Sender','$select':'ActiveEquivalencies,Sender/Name,Sender/InstitutionId,Sender/City,Sender/State,Sender/WebSiteUrl','$filter':`ReceiverId eq ${target()} and ${condition}`,'$orderby':state.sort==='alphabetical'?'Sender/Name,Sender/InstitutionId':'ActiveEquivalencies desc,Sender/Name,Sender/InstitutionId','$top':'20','$skip':String(state.offset)};
    const url=state.next||BASE+'SenderReceivers?'+new URLSearchParams(params);
    try {
      const data=await request(url,token);
      if(state!==browse||token!==generation)return;
      const next=data.next?new URL(data.next,url).href:null;
      if(next&&new URL(next).origin!==new URL(BASE).origin)throw new Error('Unexpected continuation address from the service.');
      const fingerprint=JSON.stringify(data.rows);
      if(data.rows.length&&state.seen.has(fingerprint))throw new Error('The service repeated a page. Search again to retry.');
      if(data.rows.some(r=>!r.Sender||r.Sender.InstitutionId==null))throw new Error('A school record was incomplete. Please retry.');
      if(!data.rows.length&&next)throw new Error('Unexpected empty page. Please retry.');
      state.seen.add(fingerprint);state.offset+=data.rows.length;state.next=next;state.done=!data.rows.length;
      const ids=new Set(schools.map(s=>s.InstitutionId));
      for(const row of data.rows){const school={...row.Sender,ActiveEquivalencies:row.ActiveEquivalencies};if(ids.has(school.InstitutionId))continue;ids.add(school.InstitutionId);schools.push(school);$('schools').append(schoolButton(school));}
      status('school-status',schools.length?`${schools.length} schools shown${state.done?' · All results loaded':' · Scroll for more'}`:'No schools found for this destination. Try another name.');
    }catch(e){if(state===browse&&token===generation)status('school-status',e.message,true);}
    finally{if(state===browse){state.busy=false;$('more-schools').disabled=false;$('more-schools').hidden=state.done;}}
  }
  function search(event) {
    event?.preventDefault();cancel();resetResults();schools=[];$('schools').replaceChildren();$('schools').scrollTop=0;
    browse={term:$('school-query').value.trim(),sort:$('school-sort').value,offset:0,next:null,done:false,busy:false,seen:new Set()};
    $('more-schools').hidden=true;status('result-status','');moreSchools();
  }
  $('more-schools').onclick=moreSchools;
  $('schools').onscroll=()=>{const list=$('schools');if(list.scrollTop+list.clientHeight>=list.scrollHeight-80)moreSchools();};
  // Clearing the search returns to the initial browse list immediately.
  $('school-query').oninput=()=>{if(!$('school-query').value.trim())search();};
  async function load(s,button){const token=cancel();resetResults();selected=s;updateSourceBrand(s);$('source-label').hidden=false;$('route-arrow').hidden=false;$('detail-destination-badge').hidden=false;root.querySelectorAll('.school').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));$('heading').textContent=s.Name;$('subtitle').textContent='Recorded course equivalents';$('cancel').hidden=false;status('result-status','Loading course equivalents…');$('empty').textContent='Retrieving your school’s course mappings…';
    try{const rows=await all('EquivalencySources',{'$expand':expand,'$select':select,'$filter':`Equivalency/SourceInstitutionId eq ${s.InstitutionId} and Equivalency/TargetInstitutionId eq ${target()}`,'$orderby':'EquivalencySourcesId'},KEYS.courses,token,n=>status('result-status',`Loading… ${n} records received`));if(token!==generation)return;
      if(rows.some(r=>!r.Equivalency||r.Equivalency.EquivalencyId==null))throw new Error('A course mapping was incomplete. Please retry.');records=[...new Map(rows.map(r=>[r.Equivalency.EquivalencyId,r.Equivalency])).values()];for(const id of ['source-filter','target-filter','hide-ended'])$(id).disabled=false;status('result-status',`${records.length} unique mappings loaded`);render();
    }catch(e){if(token===generation){status('result-status',e.message,true);render();}}finally{if(token===generation)$('cancel').hidden=true;}
  }
  $('change-destination').onclick=()=>{const panel=$('destination-settings');panel.hidden=!panel.hidden;$('change-destination').setAttribute('aria-expanded',String(!panel.hidden));};
  $('search-form').onsubmit=search;
  $('school-sort').onchange=search;
  for(const id of ['source-filter','target-filter','hide-ended'])$(id).oninput=()=>{page=0;render();};
  $('previous').onclick=()=>{page--;render();};$('next').onclick=()=>{page++;render();};
  $('cancel').onclick=()=>{cancel();status('school-status','Loading cancelled. Search again to retry.');status('result-status','Loading cancelled. Select a school to retry.');render();};
  const genericCollege='<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 12 16 5l13 7ZM5 27h22M7 24V14m6 10V14m6 10V14m6 10V14"/></svg>';
  const knownDestinations={1006:{name:'University of Tampa',domain:'ut.edu',color:'#b52335'},17:{name:'University of South Florida',domain:'usf.edu',color:'#006747'},1749:{name:'Hillsborough Community College',domain:'hccfl.edu',color:'#165a99'}};
  let brandRevision=0,brandObjectUrl=null;
  // This independent request must not cancel or block course/school pagination.
  function brandRequest(url,responseType='text') {
    return new Promise((resolve,reject)=>{try{GM_xmlhttpRequest({method:'GET',url,responseType,anonymous:true,timeout:12000,onload:r=>r.status>=200&&r.status<300?resolve(r):reject(new Error('Brand unavailable')),onerror:()=>reject(new Error('Brand unavailable')),ontimeout:()=>reject(new Error('Brand unavailable'))});}catch(e){reject(e);}});
  }
  function iconColor(img) {
    try{
      const canvas=document.createElement('canvas');canvas.width=canvas.height=24;
      const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0,24,24);const pixels=ctx.getImageData(0,0,24,24).data;
      let r=0,g=0,b=0,weight=0;
      for(let i=0;i<pixels.length;i+=4){const max=Math.max(pixels[i],pixels[i+1],pixels[i+2]),min=Math.min(pixels[i],pixels[i+1],pixels[i+2]);if(pixels[i+3]<128||max-min<30||max<40)continue;const w=(max-min)/255;r+=pixels[i]*w;g+=pixels[i+1]*w;b+=pixels[i+2]*w;weight+=w;}
      if(!weight)return '#526978';
      let rgb=[r/weight,g/weight,b/weight];
      // Darken the sampled color until it has at least 4.5:1 contrast on white.
      const luminance=v=>{v/=255;return v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4);};
      while(rgb.map(luminance).reduce((sum,x,i)=>sum+x*[.2126,.7152,.0722][i],0)>.183)rgb=rgb.map(x=>x*.9);
      return '#'+rgb.map(x=>Math.round(x).toString(16).padStart(2,'0')).join('');
    }catch{return '#526978';}
  }
  function setDestinationColor(color) {
    host.style.setProperty('--destination-color',color);
    $('destination-badge').style.setProperty('--school-color',color);
    $('detail-destination-badge').style.setProperty('--school-color',color);
  }
  function syncDestinationBadge() {
    $('detail-destination-name').textContent=$('destination').textContent;
    $('detail-destination-icon').replaceChildren(...Array.from($('destination-icon').childNodes).map(n=>n.cloneNode(true)));
  }
  let sourceRevision=0,sourceObjectUrl=null;
  function resetSourceBrand() {
    sourceRevision++;
    if(sourceObjectUrl){URL.revokeObjectURL(sourceObjectUrl);sourceObjectUrl=null;}
    $('source-icon').innerHTML=genericCollege;$('source-icon').hidden=true;
    $('source-badge').style.setProperty('--school-color','#192a38');
  }
  async function updateSourceBrand(school) {
    const revision=sourceRevision,known=knownDestinations[school.InstitutionId];
    $('source-icon').hidden=false;
    $('source-badge').style.setProperty('--school-color',known?known.color:'#526978');
    try{
      let domain=known&&known.domain;
      if(!domain){
        if(!school.WebSiteUrl)return;
        domain=new URL(/^https?:\/\//i.test(school.WebSiteUrl)?school.WebSiteUrl:'https://'+school.WebSiteUrl).hostname;
        if(!/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(domain))return;
      }
      const response=await brandRequest('https://www.google.com/s2/favicons?'+new URLSearchParams({domain_url:'https://'+domain,sz:'64'}),'blob');
      if(revision!==sourceRevision)return;
      const blob=response.response;if(!blob||!blob.size||blob.size>1000000)return;
      const objectUrl=URL.createObjectURL(blob),img=document.createElement('img');img.alt='';
      img.onload=()=>{if(revision!==sourceRevision){URL.revokeObjectURL(objectUrl);return;}$('source-icon').replaceChildren(img);sourceObjectUrl=objectUrl;if(!known)$('source-badge').style.setProperty('--school-color',iconColor(img));};
      img.onerror=()=>URL.revokeObjectURL(objectUrl);img.src=objectUrl;
    }catch{/* Retain generic icon and readable fallback color. */}
  }
  async function updateDestinationBrand(id) {
    const revision=++brandRevision,known=knownDestinations[id];
    if(brandObjectUrl){URL.revokeObjectURL(brandObjectUrl);brandObjectUrl=null;}
    $('destination-icon').innerHTML=genericCollege;
    $('destination').textContent=known?known.name:`Institution ${id}`;
    setDestinationColor(known?known.color:'#526978');syncDestinationBadge();
    try{
      let domain=known&&known.domain;
      if(!domain){
        const params={'$format':'json',apikey:KEYS.schools,'$expand':'Receiver','$select':'Receiver/Name,Receiver/InstitutionId,Receiver/WebSiteUrl','$filter':`ReceiverId eq ${id}`,'$top':'1'};
        const response=await brandRequest(BASE+'SenderReceivers?'+new URLSearchParams(params));
        if(revision!==brandRevision)return;
        const data=JSON.parse(response.responseText),school=data.value&&data.value[0]&&data.value[0].Receiver;
        if(!school)return;
        $('destination').textContent=school.Name||`Institution ${id}`;syncDestinationBadge();
        if(!school.WebSiteUrl)return;
        const url=new URL(/^https?:\/\//i.test(school.WebSiteUrl)?school.WebSiteUrl:'https://'+school.WebSiteUrl);
        domain=url.hostname;
        if(!/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(domain))return;
      }
      const response=await brandRequest('https://www.google.com/s2/favicons?'+new URLSearchParams({domain_url:'https://'+domain,sz:'64'}),'blob');
      if(revision!==brandRevision)return;
      const blob=response.response;
      if(!blob||!blob.size||blob.size>1000000)return;
      const objectUrl=URL.createObjectURL(blob),img=document.createElement('img');
      img.alt='';img.onload=()=>{
        if(revision!==brandRevision){URL.revokeObjectURL(objectUrl);return;}
        $('destination-icon').replaceChildren(img);brandObjectUrl=objectUrl;
        if(!known)setDestinationColor(iconColor(img));syncDestinationBadge();
      };
      img.onerror=()=>URL.revokeObjectURL(objectUrl);img.src=objectUrl;
    }catch{/* Keep the generic college icon; branding must never block search. */}
  }
  // Commit destination changes only through Apply; typing must not affect active requests.
  let receiver=1006;const receiverInput=$('target');
  $('apply').onclick=()=>{const id=Number(receiverInput.value);if(!Number.isSafeInteger(id)||id<=0){receiverInput.reportValidity();status('result-status','Enter a positive institution ID.',true);return;}receiver=id;cancel();resetResults();schools=[];$('schools').replaceChildren();updateDestinationBrand(id);$('destination-settings').hidden=true;$('change-destination').setAttribute('aria-expanded','false');$('debug-mode').open=false;status('result-status','');search();};
  $('export').onclick=()=>{const cell=v=>'"'+String(v??'').replace(/^[=+@\-\t\r]/,"'$&").replace(/"/g,'""')+'"';const data=[['Equivalency ID','Sending school','Receiving institution ID','Source course group','Target course group']];for(const e of filtered)data.push([e.EquivalencyId,selected.Name,receiver,(e.SourceCourses||[]).map(c=>code(c)+' — '+(c.Title||'')).join(' + '),(e.TargetCourses||[]).map(c=>code(c)+' — '+(c.Title||'')).join(' + ')]);const url=URL.createObjectURL(new Blob(['\ufeff'+data.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=`equivalencies-${selected.InstitutionId}-${receiver}.csv`;root.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);};
  const reopen=document.createElement('button');reopen.textContent='Open Transfer Explorer';reopen.style.cssText='position:fixed;bottom:18px;right:18px;z-index:2147483647;padding:12px 18px;background:#b52335;color:white;border:0;border-radius:9px;cursor:pointer';reopen.hidden=true;document.documentElement.append(reopen);
  const originalInert=document.body.inert;document.body.inert=true;
  $('close').onclick=()=>{if(pending.size){status('result-status','Loading cancelled. Select a school or search again.');status('school-status','Search again to retry.');}cancel();host.hidden=true;reopen.hidden=false;document.body.inert=originalInert;};reopen.onclick=()=>{host.hidden=false;reopen.hidden=true;document.body.inert=true;};
  updateDestinationBrand(receiver);
  search();
})();
