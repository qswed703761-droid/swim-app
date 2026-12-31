// 加密與同步。公開的 repo 裡只有密文：
//   data.enc：比賽資料，由 main 發布。
//   user.enc：在 App 裡新增、修改的記錄，放在 record-data 分支，不會觸發網站重新發布。
// 密碼經 PBKDF2 變成 AES-256-GCM 金鑰，只存在裝置裡。
const store=(()=>{
 const REPO='qswed703761-droid/swim-app',NAME='swim-app',BRANCH='record-data',FILE='record/user.enc',API=`https://api.github.com/repos/${REPO}`,
  RAW=`https://raw.githubusercontent.com/${REPO}/${BRANCH}/${FILE}`,SALT='swim-record-v1-8f3b1c',ITER=600000,KINDS=['swims','meets','relays','practice'],
  te=new TextEncoder,td=new TextDecoder,L=localStorage;
 const b64=u=>{let s='';for(const c of new Uint8Array(u))s+=String.fromCharCode(c);return btoa(s)},un=s=>Uint8Array.from(atob(s.replace(/\s/g,'')),c=>c.charCodeAt(0));
 const empty=()=>Object.fromEntries(KINDS.map(k=>[k,{}]));
 let key=null,job=null,again=false,last='',force=false;
 const me={mine:empty(),status:'',badToken:false,onchange(){},onstatus(){}};
 try{Object.assign(me.mine,JSON.parse(L.recordMine||'{}'))}catch(e){}
 const save=()=>{L.recordMine=JSON.stringify(me.mine)};
 const say=s=>{me.status=s;me.onstatus()};
 const use=raw=>crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt']);
 const open=async(j,kind)=>JSON.parse(td.decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:un(j.iv),additionalData:te.encode(kind)},key,un(j.ct))));
 const seal=async(o,kind)=>{const iv=crypto.getRandomValues(new Uint8Array(12));return JSON.stringify({v:1,iv:b64(iv),ct:b64(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:te.encode(kind)},key,te.encode(JSON.stringify(o))))})};
 const file=async()=>{const r=await fetch('data.enc',{cache:'no-cache'});if(!r.ok)throw Error('data '+r.status);return r.text()};
 me.token=()=>L.recordToken||'';
 me.pending=()=>L.recordDirty==='1';
 me.unlock=async pw=>{
  const t=await file(),p=await crypto.subtle.importKey('raw',te.encode(pw.toUpperCase().replace(/[^0-9A-Z]/g,'')),'PBKDF2',false,['deriveBits']);
  const raw=await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:te.encode(SALT),iterations:ITER},p,256);
  key=await use(raw);
  try{const d=await open(JSON.parse(t),'data');last=t;L.recordKey=b64(raw);return d}catch(e){key=null;return null}
 };
 me.resume=async()=>{if(!L.recordKey)return null;key=await use(un(L.recordKey));last=await file();return open(JSON.parse(last),'data')};
 me.fresh=async()=>{try{const t=await file();if(!key||t===last)return null;const d=await open(JSON.parse(t),'data');last=t;return d}catch(e){return null}};
 me.wipe=()=>{for(const k of['recordKey','recordToken','recordMine','recordDirty','recordView'])L.removeItem(k)};
 // 每個連線最多等 20 秒；連不上、逾時和 GitHub 的拒絕要分得出來
 const net=async(u,o)=>{try{return await fetch(u,{cache:'no-store',signal:AbortSignal.timeout(20000),...o})}catch(e){const x=Error(e.message);x.kind=e.name==='TimeoutError'?'slow':navigator.onLine===false?'offline':'net';throw x}};
 const gh=async(p,o={})=>{const r=await net(API+(p?'/'+p:''),{...o,headers:{Accept:'application/vnd.github+json',Authorization:'Bearer '+me.token(),...o.headers}});
  r.step=!p?'查看 repo':p.startsWith('contents/')?(o.method?'寫入記錄':'讀取記錄'):o.method?'建立分支':'查看分支';return r};
 const fail=async r=>{let m='';try{m=(await r.json()).message||''}catch(e){}const e=Error(m);e.code=r.status;e.step=r.step;
  e.kind=r.status===401?'key':r.status===429||r.status===403&&(/rate limit|abuse/i.test(m)||r.headers.get('x-ratelimit-remaining')==='0')?'rate':r.status===403||r.status===404?'perm':'server';return e};
 const why=e=>(({offline:'這台裝置現在沒有網路。',slow:'GitHub 太久沒有回應，請等一下再試。',net:'瀏覽器連不到 api.github.com。可能是網路、防火牆或擋廣告的外掛擋住了，換個網路或關掉外掛再試。',
  key:'GitHub 不認得這把金鑰。可能沒有複製完整、已過期或被刪掉，請重新複製一次。',
  perm:`金鑰是對的，但沒有寫入 ${NAME} 的權限。請到 GitHub 編輯這把金鑰：Repository access 選「Only select repositories」並勾 ${NAME}，Contents 選「Read and write」，存檔後同一把再貼一次。`,
  rate:'GitHub 暫時限制連線次數，請過幾分鐘再試。',server:`GitHub 回報錯誤，請等一下再試。`,
  locked:'線上記錄用現在的密碼解不開，所以先不覆蓋它。',busy:'另一台裝置正在同步，請等一下再試。'}[e.kind]||`發生沒預期的錯誤：${e.name} ${e.message}`)+(e.code&&e.step?`［${e.step}，${e.code}${e.message?'，'+e.message.slice(0,80):''}］`:''));
 // 每筆記錄都有 u（修改時間）；兩邊都有時留比較新的，刪除也是一筆 {gone:true}
 const merge=(a,b)=>{const o=empty();for(const k of KINDS)for(const s of[a[k]||{},b[k]||{}])for(const[i,d]of Object.entries(s))if(!o[k][i]||d.u>o[k][i].u)o[k][i]=d;return o};
 const same=(a,b)=>KINDS.every(k=>{const x=a[k]||{},y=b[k]||{},i=Object.keys(x);return i.length===Object.keys(y).length&&i.every(n=>y[n]&&y[n].u===x[n].u)});
 const read=async t=>{try{return await open(JSON.parse(t),'user')}catch(e){const x=Error(e.message);x.kind='locked';throw x}};
 async function pull(){
  if(!me.token()){const r=await net(RAW);if(r.status===404)return{d:empty()};if(!r.ok)throw await fail(r);return{d:await read(await r.text())}}
  const r=await gh(`contents/${FILE}?ref=${BRANCH}`);if(r.status===404)return{d:empty()};if(!r.ok)throw await fail(r);
  const j=await r.json();return{sha:j.sha,d:await read(td.decode(un(j.content)))};
 }
 // 第一次同步時建立只放記錄的獨立分支，不帶網站的檔案
 async function branch(){
  const r=await gh(`git/ref/heads/${BRANCH}`);if(r.ok)return;if(r.status!==404)throw await fail(r);
  const post=async(p,d)=>{const x=await gh(p,{method:'POST',body:JSON.stringify(d)});if(!x.ok)throw await fail(x);return x.json()};
  const t=await post('git/trees',{tree:[{path:'README.md',mode:'100644',type:'blob',content:'比賽記錄 App 的加密記錄，由 App 自動更新。\n'}]});
  const c=await post('git/commits',{message:'建立記錄分支',tree:t.sha,parents:[]});
  const f=await gh('git/refs',{method:'POST',body:JSON.stringify({ref:'refs/heads/'+BRANCH,sha:c.sha})});if(!f.ok&&f.status!==422)throw await fail(f);
 }
 async function once(){
  const test=force;force=false; // 剛貼金鑰時一定寫一次，確認真的能寫入
  for(let n=0;n<4;n++){
   const r=await pull(),all=merge(r.d,me.mine);
   if(!same(all,me.mine)){me.mine=all;save();me.onchange()}
   if(same(all,r.d)&&!test){L.recordDirty='0';return true}
   if(!me.token())return false;
   if(!r.sha)await branch();
   const w=await gh(`contents/${FILE}`,{method:'PUT',body:JSON.stringify({message:'更新記錄（加密）',branch:BRANCH,sha:r.sha,content:b64(te.encode(await seal(all,'user')))})});
   if(w.ok){if(same(all,me.mine)){L.recordDirty='0';return true}continue}
   if(w.status!==409&&w.status!==422)throw await fail(w);
   await new Promise(f=>setTimeout(f,400*(n+1)));
  }
  const x=Error('conflict');x.kind='busy';throw x;
 }
 const run=async()=>{
  try{do{again=false;say('同步中…');const ok=await once();me.badToken=false;
   say(ok?(me.token()?`已同步 ${new Date().toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit',hour12:false})}。`:'這台還沒設定上傳。'):'新記錄只存在這台裝置，還沒上傳。')}while(again);return null}
  catch(e){me.badToken=!!me.token()&&(e.kind==='key'||e.kind==='perm');say(why(e)+(me.pending()?'新記錄先存在這台裝置。':''));return e}
 };
 // 回傳 null 代表成功，否則是錯誤；已經有同步在跑就排在它後面
 me.sync=()=>{if(!key)return Promise.resolve(null);if(job){again=true;return job}return job=run().finally(()=>{job=null})};
 me.setToken=async t=>{
  if(!t){L.removeItem('recordToken');me.badToken=false;say('已移除金鑰，新記錄只會存在這台裝置。');return''}
  t=t.replace(/[\s\u200b-\u200d\u2060\ufeff]/g,'');
  if(!/^(github_pat_|ghp_)[A-Za-z0-9_]{20,}$/.test(t))return/^(github_pat_|ghp_)/.test(t)?'金鑰不完整，或混到別的字。請在 GitHub 按複製圖示，再整段貼上。':'這不像 GitHub 金鑰。金鑰是 github_pat_ 開頭的一長串，不是密碼，也不是金鑰的名稱。';
  while(job)await job; // 等先前的同步結束，才不會用舊狀態判斷這把金鑰
  const old=me.token();L.recordToken=t;let e=null;
  try{const r=await gh('');if(!r.ok)throw await fail(r);force=true;e=await me.sync()}catch(x){e=x}
  force=false;if(!e)return'';
  if(old)L.recordToken=old;else L.removeItem('recordToken');me.badToken=false;say(old?'金鑰沒有更換，沿用原本那把。':me.pending()?'新記錄只存在這台裝置，還沒上傳。':'這台還沒設定上傳。');
  return why(e);
 };
 const put=(p,d)=>{const[k,i]=p.split('/');me.mine[k][i]={...d,u:Date.now()};L.recordDirty='1';save();me.onchange();me.sync()};
 me.db={doc:p=>({set:async d=>put(p,d),delete:async()=>put(p,{gone:true})})};
 return me;
})();
