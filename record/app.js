{
const $=i=>document.getElementById(i),WHO={},
 EV=['50自','100自','200自','400自','50蝶','100蝶','50仰','100仰','50蛙','100蛙','200蛙','200混'],WK='日一二三四五六';
let db=null,swims=[],meets=[],relays=[],practice=[],got={},st={tab:'items',who:'xu',ev:'50自',meet:''},edit=null,undo=null,warned='',pedit=null,reps=[];
try{Object.assign(st,JSON.parse(localStorage.recordView||'{}'))}catch(e){}
const keep=()=>{try{localStorage.recordView=JSON.stringify({...st,meet:''})}catch(e){}};
const el=(t,c,...k)=>{const e=document.createElement(t);if(c)e.className=c;e.append(...k.filter(x=>x!=null));return e};
const p2=n=>String(n).padStart(2,'0');
const fmt=t=>{const h=Math.round(t*100),m=Math.floor(h/6000),s=p2(Math.floor(h%6000/100)),x=p2(h%100);return m?`${m}:${s}.${x}`:`${s}.${x}`};
const today=()=>{const d=new Date;return`${d.getFullYear()}-${p2(d.getMonth()+1)}-${p2(d.getDate())}`};
const day=d=>{const[y,m,n]=d.split('-').map(Number);return new Date(y,m-1,n)};
const md=d=>{const x=day(d);return`${x.getMonth()+1}/${x.getDate()}`},mdw=d=>`${md(d)}(${WK[day(d).getDay()]})`,roc=d=>`${+d.slice(0,4)-1911}年 ${md(d)}`;
const parse=v=>{v=v.trim().replace(/：/g,':');let m;
 if(/^\d{3,6}$/.test(v)){const n=v.padStart(6,'0');m=[0,n.slice(0,2),n.slice(2,4),n.slice(4)]}
 else m=v.match(/^(?:(\d{1,2})[:.])?(\d{1,2})\.(\d{1,2})$/);
 if(!m||+m[2]>59)return null;const t=(+m[1]||0)*60+ +m[2]+ +String(m[3]).padEnd(2,'0')/100;return t>5?Math.round(t*100)/100:null};
const of=(w,ev)=>swims.filter(s=>s.who===w&&s.ev===ev).sort((a,b)=>a.date<b.date?-1:a.date>b.date?1:0);
const best=(w,ev)=>of(w,ev).filter(s=>!s.relay).reduce((a,s)=>!a||s.t<a.t?s:a,null);
const splits=s=>s.s&&s.s.length?s.s.map(x=>x.toFixed(2)).join('｜')+(Math.abs(s.s.reduce((a,b)=>a+b,0)-s.t)>.05?'（分段待查）':''):'';
const NAME={},LEG=['仰','蛙','蝶','自'];
const relayOf=(w,k)=>relays.filter(r=>r.members.includes(NAME[w])&&(!k||r.kind===k)).sort((a,b)=>a.date<b.date?1:a.date>b.date?-1:0);
const relayRow=(r,title)=>{const g=el('span','legs',...r.members.map((m,i)=>el('span',m===NAME[st.who]?'me':'',el('small','',`第 ${i+1} 棒${r.kind==='混接'?' '+LEG[i]:''}`),m,r.s&&r.s[i]?el('small','n',r.s[i].toFixed(2)):null)));
 return el('li','rl',el('span','',title),el('span','t n',fmt(r.t)),g,el('span','sub',[r.group,r.team,r.rank?`第 ${r.rank} 名`:'',r.note].filter(Boolean).join('，')))};
const btn=(txt,on,f)=>{const b=el('button','',txt);b.setAttribute('aria-pressed',on);b.onclick=f;return b};
const go=o=>{Object.assign(st,o);keep();draw()};

function drawNext(){
 const n=meets.filter(m=>m.end>=today()).sort((a,b)=>a.start<b.start?-1:1)[0],w=$('next').firstElementChild;
 $('next').hidden=!n;if(!n)return;
 const d=Math.round((day(n.start)-day(today()))/864e5);
 w.replaceChildren(el('b','',n.name),el('div','',`${mdw(n.start)}–${mdw(n.end)}，${d>0?`還有 ${d} 天`:'比賽中'}${n.items&&n.items.length?'':'。分組還沒公布，公布後會出現在比賽項目。'}`));
}
function drawItems(){
 const have=meets.filter(m=>m.items&&m.items.length).sort((a,b)=>a.start<b.start?1:-1);
 if(!have.length){$('ilist').replaceChildren(el('p','msg','還沒有比賽項目。'));return}
 const up=have.filter(m=>m.end>=today()).pop();
 const cur=have.find(m=>m.id===st.meet)||up||have[0];
 $('meet').replaceChildren(...have.map(m=>{const o=el('option','',`${m.name}（${md(m.start)}–${md(m.end)}）`);o.value=m.id;o.selected=m===cur;return o}));
 const it=cur.items.filter(i=>i.who===st.who).sort((a,b)=>a.no-b.no),out=[];let last='';
 for(const i of it){
  if(i.date!==last)out.push(el('h2','',`${mdw(i.date)}`+(last?'':`　${i.group}`)));last=i.date;
  const r=of(i.who,i.ev).find(s=>!s.relay&&s.date>=cur.start&&s.date<=cur.end),hl=el('span','hl n',`${i.heat}-${i.lane}`);
  hl.append(el('small','',`第 ${i.heat} 組第 ${i.lane} 道`));
  const la=el('span','lanes n');for(let k=cur.lane0;k<=cur.lane1;k++)la.append(el('i',k===i.lane?'me':'',String(k)));
  const b=best(i.who,i.ev);
  const b1=el('button','it',el('span','no n',`第${i.no}項`),el('span','ev',i.ev),hl,la,
   el('span','res',r?`成績 ${fmt(r.t)}${splits(r)?'　分段 '+splits(r):''}`:i.st?i.st:`${b?`目前最佳 ${fmt(b.t)}　`:''}點一下記成績`));
  b1.onclick=()=>open(r||{who:i.who,ev:i.ev,meet:cur.short,date:cur.start});out.push(b1);
 }
 $('ilist').replaceChildren(...(out.length?out:[el('p','msg',`${WHO[st.who]}沒有報這一場。`)]));
 $('copy').onclick=()=>{const t=Object.keys(WHO).map(w=>{let l='';return cur.items.filter(i=>i.who===w).sort((a,b)=>a.no-b.no).map(i=>{const h=i.date!==l?`${mdw(i.date)}${l?'':` ${WHO[w]} ${i.group}`}\n`:'';l=i.date;return`${h}第${i.no}項 ${i.ev} ${i.heat}-${i.lane}`}).join('\n')}).filter(Boolean).join('\n\n');
  navigator.clipboard.writeText(`${cur.name}\n${t}`).then(()=>say('已複製'),()=>say('無法複製，請長按選取文字'))};
}
function row(s,title,note,up){
 const b=el('button','r',el('span','',title),el('span','t n',fmt(s.t)),el('small','',[s.relay,splits(s)].filter(Boolean).join('　')),el('small','d'+(up?' up':''),note||''));
 b.onclick=()=>open(s);return el('li','',b)}
function drawBest(){
 const evs=EV.filter(e=>of(st.who,e).length),isR=/接/.test(st.ev)&&relayOf(st.who,st.ev).length>0,ev=isR?'':evs.includes(st.ev)?st.ev:evs[0];
 $('bests').replaceChildren(...evs.map(e=>{const b=best(st.who,e),x=btn(e,e===ev,()=>go({ev:e}));x.append(el('b','n',b?fmt(b.t):'接力'));return x}),...['自接','混接'].filter(k=>relayOf(st.who,k).length).map(k=>{const x=btn('4×50 '+k,k===st.ev,()=>go({ev:k}));x.append(el('b','n',fmt(Math.min(...relayOf(st.who,k).map(r=>r.t)))));return x}));
 if(isR){$('evname').textContent=`${WHO[st.who]} 4×50 ${st.ev}`;$('chart').style.display='none';$('hist').replaceChildren(...relayOf(st.who,st.ev).map(r=>relayRow(r,`${roc(r.date)} ${r.meet}`)));return}
 $('evname').textContent=ev?`${WHO[st.who]} ${ev}`:'還沒有成績';
 const all=ev?of(st.who,ev):[],ind=all.filter(s=>!s.relay);let pb=null;const notes=new Map;
 for(const s of ind){notes.set(s,pb===null?['首筆']:s.t<pb?[`進步 ${(pb-s.t).toFixed(2)} 秒`,1]:s.t===pb?['平最佳']:[`比最佳慢 ${(s.t-pb).toFixed(2)} 秒`]);pb=pb===null?s.t:Math.min(pb,s.t)}
 $('hist').replaceChildren(...all.slice().reverse().map(s=>row(s,`${roc(s.date)} ${s.meet}`,...(notes.get(s)||['']))));
 chart(ind);
}
function chart(a){
 const g=$('chart');g.replaceChildren();g.style.display=a.length>1?'':'none';if(a.length<2||!g.clientWidth)return;
 const W=g.clientWidth,H=210,L=14,R=W-14,T=30,B=152,x0=+day(a[0].date),x1=+day(a[a.length-1].date),lo=Math.min(...a.map(s=>s.t)),hi=Math.max(...a.map(s=>s.t));
 const X=s=>L+(R-L)*(x1>x0?(day(s.date)-x0)/(x1-x0):.5),Y=s=>T+(B-T)*(hi>lo?(hi-s.t)/(hi-lo):.5);
 const mk=(n,o,t)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',n);for(const k in o)e.setAttribute(k,o[k]);if(t)e.textContent=t;g.append(e)};
 const pts=a.map(s=>`${X(s)},${Y(s)}`);
 mk('polygon',{points:`${L},${H-22} ${pts.join(' ')} ${R},${H-22}`,fill:'var(--water)'});
 mk('polyline',{points:pts.join(' '),fill:'none',stroke:'var(--pool)','stroke-width':3,'stroke-linejoin':'round'});
 const bi=a.reduce((m,s)=>s.t<m.t?s:m),la=a[a.length-1];
 for(const s of a)mk('circle',{cx:X(s),cy:Y(s),r:s===bi?7:4,fill:s===bi?'var(--rope)':'var(--pool)'});
 const lab=(s,t,up)=>{const x=X(s);mk('text',{x,y:Y(s)+(up?-12:22),'text-anchor':x<70?'start':x>W-70?'end':'middle'},t)};
 lab(a[0],fmt(a[0].t),1);if(bi!==a[0])lab(bi,`最佳 ${fmt(bi.t)}`,0);
 if(la!==bi&&la!==a[0]&&(X(la)-X(bi)>90||Y(bi)-Y(la)>0))lab(la,fmt(la.t),1);
 mk('text',{x:L,y:H-4},roc(a[0].date));mk('text',{x:R,y:H-4,'text-anchor':'end'},roc(la.date));
}
function drawMeets(){
 const g=new Map;for(const s of swims.filter(s=>s.who===st.who)){const k=s.date+'|'+s.meet;g.has(k)?g.get(k).push(s):g.set(k,[s])}
 for(const r of relayOf(st.who)){const k=r.date+'|'+r.meet;if(!g.has(k))g.set(k,[])}
 const out=[];for(const k of [...g.keys()].sort().reverse()){const l=g.get(k),[d,n]=k.split('|');out.push(el('h2','',`${roc(d)} ${n}`));
  out.push(el('ol','',...l.sort((a,b)=>EV.indexOf(a.ev)-EV.indexOf(b.ev)).map(s=>{const b=best(s.who,s.ev),pb=!s.relay&&b&&b.t===s.t;return row(s,s.ev,pb?'目前最佳':'',pb)}),...relayOf(st.who).filter(r=>r.date===d&&r.meet===n).map(r=>relayRow(r,'4×50 '+r.kind))))}
 $('meets').replaceChildren(...(out.length?out:[el('p','msg','還沒有成績。')]));
}
function drawPrac(){
 const a=practice.filter(p=>p.who===st.who).sort((x,y)=>x.date<y.date?1:x.date>y.date?-1:(y.at||0)-(x.at||0)),evs=[...new Set(a.map(p=>p.ev))].sort((x,y)=>parseInt(x)-parseInt(y)),f=evs.includes(st.pf)?st.pf:'';
 $('pf').hidden=!a.length;$('pf').replaceChildren(...['',...evs].map(e=>{const o=el('option','',e||'全部項目');o.value=e;o.selected=e===f;return o}));
 const l=a.filter(p=>!f||p.ev===f),b=f&&best(st.who,f);
 $('psum').textContent=f?`練習最快 ${fmt(Math.min(...l.flatMap(p=>p.times)))}${b?`，比賽最佳 ${fmt(b.t)}`:''}`:'';
 const out=[];let last='';
 for(const p of l){if(p.date!==last)out.push(el('h2','',`${+p.date.slice(0,4)-1911}年 ${mdw(p.date)}`));last=p.date;
  const m=Math.min(...p.times),avg=p.times.reduce((x,y)=>x+y,0)/p.times.length;
  const r=el('button','r',el('span','',p.ev),el('small','d',p.times.length>1?`${p.times.length} 趟，平均 ${fmt(avg)}`:''),el('span','reps n',...p.times.map(t=>el('span',p.times.length>1&&t===m?'f':'',fmt(t)))),p.note?el('span','nt',p.note):null);
  r.onclick=()=>popen(p);out.push(r)}
 $('plist').replaceChildren(...(out.length?out:[el('p','msg',`還沒有${WHO[st.who]}的練習記錄。按上面的按鈕記第一筆，會跟比賽成績分開。`)]));
}
function draw(){
 const ready=got.swims&&got.meets;$('msg').hidden=ready;
 for(const t of['items','best','meets','prac']){$(t).hidden=!ready||st.tab!==t;$('t-'+t).setAttribute('aria-selected',st.tab===t)}
 $('who').replaceChildren(...Object.keys(WHO).map(w=>btn(WHO[w],w===st.who,()=>go({who:w}))));
 if(!ready)return;drawNext();({items:drawItems,best:drawBest,meets:drawMeets,prac:drawPrac})[st.tab]();
}
for(const t of['items','best','meets','prac'])$('t-'+t).onclick=()=>go({tab:t});
$('meet').onchange=e=>go({meet:e.target.value});
const say=(t,u)=>{undo=u||null;$('undo').hidden=!u;$('toast').firstElementChild.textContent=t;$('toast').hidden=false;clearTimeout(say.t);say.t=setTimeout(()=>$('toast').hidden=true,u?8000:2500)};
$('undo').onclick=async()=>{const u=undo;$('toast').hidden=true;if(u)try{await u()}catch(e){say('復原失敗，請再試一次')}};

$('f-ev').append(...EV.map(e=>el('option','',e)));
const F=['who','ev','meet','date','relay','time','split'];
function open(s,vals){
 s=s||{who:st.who,ev:st.tab==='best'&&EV.includes(st.ev)?st.ev:'50自',date:today(),meet:''};edit=s.id||null;
 const v=vals||[s.who,s.ev,s.meet||'',s.date,s.relay||'',s.t?fmt(s.t):'',(s.s||[]).join(' ')];
 F.forEach((f,i)=>$('f-'+f).value=v[i]);
 $('names').replaceChildren(...[...new Set(swims.map(x=>x.meet))].map(n=>{const o=el('option');o.value=n;return o}));
 $('fh').textContent=edit?'修改成績':'記成績';$('del').hidden=!edit;$('err').textContent='';if(!$('dlg').open)$('dlg').showModal();if(s.meet&&!edit)$('f-time').focus();
}
$('add').onclick=()=>st.tab==='prac'?popen():open();$('cancel').onclick=()=>$('dlg').close();
const plain=s=>{const{id,...d}=s;return d};
$('form').onsubmit=async e=>{e.preventDefault();
 const v=Object.fromEntries(F.map(f=>[f,$('f-'+f).value.trim()])),t=parse(v.time),sp=v.split?v.split.split(/[\s,，｜|]+/).map(parse):[],E=m=>$('err').textContent=m;
 if(!v.meet)return E('請填比賽名稱。');if(!v.date)return E('請選日期。');if(!t)return E('成績看不懂，請打成 34.83 或 1:19.07。');
 if(sp.includes(null))return E('分段看不懂，請用空格分開，例如 37.10 42.58。');
 const sum=sp.reduce((a,b)=>a+b,0);if(sp.length&&Math.abs(sum-t)>.05&&warned!==v.split+v.time){warned=v.split+v.time;return E(`分段加起來是 ${fmt(sum)}，跟成績 ${fmt(t)} 不一樣。確定沒錯就再按一次儲存。`)}
 if(!db)return E('現在連不上資料，請稍後再存。');
 const d={who:v.who,ev:v.ev,meet:v.meet,date:v.date,relay:v.relay,t,s:sp},old=!d.relay&&best(d.who,d.ev),id=edit||'u'+Date.now().toString(36)+Math.random().toString(36).slice(2,6);
 $('save').disabled=true;
 try{await db.doc('swims/'+id).set(d);$('dlg').close();say(!edit&&old&&t<old.t?`已存，進步 ${(old.t-t).toFixed(2)} 秒`:'已存')}
 catch(x){E('沒有存成功，請再按一次儲存。')}
 $('save').disabled=false};
$('del').onclick=async()=>{const s=swims.find(x=>x.id===edit);if(!s||!db)return;
 try{await db.doc('swims/'+s.id).set({gone:true});$('dlg').close();say(`已刪除 ${s.ev} ${fmt(s.t)}`,()=>db.doc('swims/'+s.id).set(plain(s)))}catch(x){$('err').textContent='刪除失敗，請再試一次。'}};

$('pf').onchange=e=>go({pf:e.target.value});
const P=['who','date','dist','stroke','times','note'];
const split=v=>v?v.split(/[\s,，、]+/).map(parse):[];
function drawReps(){$('preps').replaceChildren(...reps.map((t,i)=>{const b=el('button','n',`${fmt(t)} ✕`);b.type='button';b.setAttribute('aria-label',`刪掉第 ${i+1} 趟 ${fmt(t)}`);b.onclick=()=>{reps.splice(i,1);drawReps()};return b}))}
$('pmore').onclick=()=>{const t=split($('p-times').value.trim());if(!t.length||t.includes(null)){$('perr').textContent='先打這一趟的秒數，例如 3520。'}else{reps.push(...t);$('p-times').value='';$('perr').textContent='';drawReps()}$('p-times').focus()};
function popen(p,vals,rs){reps=rs||(p&&p.times?p.times.slice():[]);drawReps();pedit=p&&p.id||null;const e=p&&p.ev||st.pev||'50自';
 const v=vals||[p?p.who:st.who,p?p.date:today(),String(parseInt(e)),e.replace(/^\d+/,''),'',p?p.note||'':''];
 P.forEach((f,i)=>$('p-'+f).value=v[i]);$('ph').textContent=pedit?'修改練習':'記練習秒數';$('pdel').hidden=!pedit;$('perr').textContent='';if(!$('pdlg').open)$('pdlg').showModal();if(!pedit)$('p-times').focus()}
$('padd').onclick=()=>popen();$('pcancel').onclick=()=>$('pdlg').close();
$('pform').onsubmit=async e=>{e.preventDefault();const v=Object.fromEntries(P.map(f=>[f,$('p-'+f).value.trim()])),t=[...reps,...split(v.times)],E=m=>$('perr').textContent=m;
 if(!v.date)return E('請選日期。');if(!t.length||t.includes(null))return E('秒數看不懂，請打數字，例如 3520 或 11907。');if(!db)return E('現在連不上資料，請稍後再存。');
 const old=practice.find(x=>x.id===pedit),ev=v.dist+v.stroke,id=pedit||'p'+Date.now().toString(36)+Math.random().toString(36).slice(2,6);$('psave').disabled=true;
 try{await db.doc('practice/'+id).set({who:v.who,date:v.date,ev,times:t,note:v.note,at:old&&old.at||Date.now()});$('pdlg').close();go({pev:ev,who:v.who});say('已存')}catch(x){E('沒有存成功，請再按一次儲存。')}
 $('psave').disabled=false};
$('pdel').onclick=async()=>{const p=practice.find(x=>x.id===pedit);if(!p||!db)return;
 try{await db.doc('practice/'+p.id).delete();$('pdlg').close();say(`已刪除 ${p.ev}`,()=>db.doc('practice/'+p.id).set(plain(p)))}catch(x){$('perr').textContent='刪除失敗，請再試一次。'}};

const ro=new ResizeObserver(()=>{if(st.tab==='best'&&got.swims&&got.meets)chart(EV.includes(st.ev)?of(st.who,st.ev).filter(s=>!s.relay):[])});ro.observe($('best'));

// 比賽資料在 data.enc（加密）；自己新增、修改的在 store（同一個 id 以 store 為準）
const base={swims:[],meets:[],relays:[],practice:[]};
const mix=n=>{const m=new Map(base[n].map(x=>[x.id,x]));for(const[id,x]of Object.entries(store.mine[n]))x.gone?m.delete(id):m.set(id,{...x,id});return[...m.values()]};
const load=()=>{swims=mix('swims');meets=mix('meets');relays=mix('relays');practice=mix('practice');draw()};
function show(d){
 Object.assign(base,d);for(const w in d.who){WHO[w]=d.who[w].s;NAME[w]=d.who[w].f}
 if(!WHO[st.who])st.who=Object.keys(WHO)[0];
 for(const f of['f-who','p-who'])$(f).replaceChildren(...Object.keys(WHO).map(w=>{const o=el('option','',WHO[w]);o.value=w;return o}));
 got.swims=got.meets=1;db=store.db;$('lock').hidden=true;$('body').hidden=false;$('add').hidden=false;load();
}
store.onchange=load;
store.onstatus=()=>{const t=store.token();$('sync').replaceChildren(store.status+' ',el('b','',t?'同步設定':'設定同步'));$('sinfo').textContent=store.status;$('setup').hidden=!!t&&!store.badToken;$('forget').hidden=!t};
$('add').hidden=true;
$('lock').onsubmit=async e=>{e.preventDefault();$('unlock').disabled=true;$('lerr').textContent='';
 try{const d=await store.unlock($('pw').value);if(d){$('pw').value='';show(d);store.sync()}else $('lerr').textContent='密碼不對，請再檢查一次。'}catch(x){$('lerr').textContent='讀不到資料，請確認有網路再試一次。'}
 $('unlock').disabled=false};
$('sync').onclick=()=>{store.onstatus();$('serr').textContent='';$('sdlg').showModal()};$('sclose').onclick=()=>$('sdlg').close();
$('sform').onsubmit=async e=>{e.preventDefault();const t=$('tok').value.trim();if(!t)return $('serr').textContent='請貼上金鑰。';
 $('serr').textContent='檢查中…';const m=await store.setToken(t);$('serr').textContent=m;if(!m){$('tok').value='';$('sdlg').close();say('已開始同步')}};
$('forget').onclick=()=>{store.setToken('');store.onstatus()};
let sure=0;$('wipe').onclick=()=>{if(Date.now()-sure>5000){sure=Date.now();$('sinfo').textContent=(store.pending()?'注意：這台還有沒上傳的記錄，清除後就找不回來。':'')+'再按一次「清除這台裝置」，就會移除密碼、金鑰和這台的記錄。';return}store.wipe();location.reload()};
addEventListener('online',()=>store.sync());
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&got.swims){store.fresh().then(d=>d&&show(d));store.sync()}});
(async()=>{let d=null;try{d=await store.resume()}catch(e){}if(d){show(d);store.sync()}else{$('msg').hidden=true;$('lock').hidden=false}})();
if('serviceWorker'in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
}
