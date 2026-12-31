// 加密與同步。公開的 repo 裡只有密文：
//   data.enc：比賽資料，由 main 發布。
//   user.enc：在 App 裡新增、修改的記錄，放在 record-data 分支，不會觸發網站重新發布。
// 密碼經 PBKDF2 變成 AES-256-GCM 金鑰，只存在裝置裡。
const store=(()=>{
 const REPO='qswed703761-droid/swim-app',BRANCH='record-data',FILE='record/user.enc',API=`https://api.github.com/repos/${REPO}/`,
  RAW=`https://raw.githubusercontent.com/${REPO}/${BRANCH}/${FILE}`,SALT='swim-record-v1-8f3b1c',ITER=600000,KINDS=['swims','meets','relays','practice'],
  te=new TextEncoder,td=new TextDecoder,L=localStorage;
 const b64=u=>{let s='';for(const c of new Uint8Array(u))s+=String.fromCharCode(c);return btoa(s)},un=s=>Uint8Array.from(atob(s.replace(/\s/g,'')),c=>c.charCodeAt(0));
 const empty=()=>Object.fromEntries(KINDS.map(k=>[k,{}]));
 let key=null,busy=false,again=false,last='',force=false;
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
 const gh=(p,o={})=>fetch(API+p,{cache:'no-store',...o,headers:{Accept:'application/vnd.github+json',Authorization:'Bearer '+me.token(),...o.headers}});
 const fail=r=>{const e=Error('GitHub '+r.status);e.code=r.status;return e};
 // 每筆記錄都有 u（修改時間）；兩邊都有時留比較新的，刪除也是一筆 {gone:true}
 const merge=(a,b)=>{const o=empty();for(const k of KINDS)for(const s of[a[k]||{},b[k]||{}])for(const[i,d]of Object.entries(s))if(!o[k][i]||d.u>o[k][i].u)o[k][i]=d;return o};
 const same=(a,b)=>KINDS.every(k=>{const x=a[k]||{},y=b[k]||{},i=Object.keys(x);return i.length===Object.keys(y).length&&i.every(n=>y[n]&&y[n].u===x[n].u)});
 async function pull(){
  if(!me.token()){const r=await fetch(RAW,{cache:'no-store'});if(r.status===404)return{d:empty()};if(!r.ok)throw fail(r);return{d:await open(await r.json(),'user')}}
  const r=await gh(`contents/${FILE}?ref=${BRANCH}`);if(r.status===404)return{d:empty()};if(!r.ok)throw fail(r);
  const j=await r.json();return{sha:j.sha,d:await open(JSON.parse(td.decode(un(j.content))),'user')};
 }
 async function branch(){
  const r=await gh(`git/ref/heads/${BRANCH}`);if(r.ok)return;if(r.status!==404)throw fail(r);
  const m=await gh('git/ref/heads/main');if(!m.ok)throw fail(m);
  const c=await gh('git/refs',{method:'POST',body:JSON.stringify({ref:'refs/heads/'+BRANCH,sha:(await m.json()).object.sha})});if(!c.ok&&c.status!==422)throw fail(c);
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
   if(w.status!==409&&w.status!==422)throw fail(w);
   await new Promise(f=>setTimeout(f,400*(n+1)));
  }
  throw Error('忙碌');
 }
 me.sync=async()=>{
  if(!key)return;if(busy){again=true;return}busy=true;
  try{do{again=false;say('同步中…');const ok=await once();me.badToken=false;
   say(ok?(me.token()?`已同步 ${new Date().toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit',hour12:false})}。`:'這台還沒設定上傳。'):'新記錄只存在這台裝置，還沒上傳。')}while(again)}
  catch(e){me.badToken=[401,403,404].includes(e.code)&&!!me.token();
   say(me.badToken?'金鑰失效或權限不夠，請重新貼一次。記錄還在這台裝置。':e.name==='OperationError'?'線上記錄解不開，先不覆蓋它。記錄還在這台裝置。':me.pending()?'連不上，記錄先存在這台裝置，連上網會再傳。':'連不上，顯示的是這台裝置上次的資料。')}
  busy=false;
 };
 me.setToken=async t=>{
  if(!t){L.removeItem('recordToken');me.badToken=false;say('已移除金鑰，新記錄只會存在這台裝置。');return''}
  const old=me.token();L.recordToken=t;
  try{const r=await gh('');if(!r.ok)throw fail(r);force=true;await me.sync();
   if(me.badToken)throw Error('perm');if(force||!/^已同步/.test(me.status))throw Error('net');return''}
  catch(e){if(old)L.recordToken=old;else L.removeItem('recordToken');me.badToken=false;me.onstatus();
   return e.code||e.message==='perm'?'這把金鑰不能寫入 swim-app。請確認有勾 swim-app，而且 Contents 是 Read and write。':'連不上 GitHub，請確認網路再試一次。'}
 };
 const put=(p,d)=>{const[k,i]=p.split('/');me.mine[k][i]={...d,u:Date.now()};L.recordDirty='1';save();me.onchange();me.sync()};
 me.db={doc:p=>({set:async d=>put(p,d),delete:async()=>put(p,{gone:true})})};
 return me;
})();
