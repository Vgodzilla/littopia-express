'use strict';
const {spawn}=require('node:child_process'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
fs.rmSync('/tmp/lx-test-bk',{recursive:true,force:true});const P=3099,B='http://127.0.0.1:'+P,PIN='123456',DBF='/tmp/lx-test.db';
for(const f of [DBF,DBF+'-wal',DBF+'-shm'])fs.rmSync(f,{force:true});
const srv=spawn('node',[path.join(__dirname,'../backend/server.js')],{env:{...process.env,PORT:P,ADMIN_PIN:PIN,DB_FILE:DBF,AUTOBACKUP_MS:'700',BACKUP_DIR:'/tmp/lx-test-bk',EXPERT_PIN:'654321',TRUST_PROXY:'1',CLOCK_SPEED:'600'},stdio:'inherit'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const api=async(m,p,body,h={})=>{const r=await fetch(B+p,{method:m,headers:{'content-type':'application/json','x-forwarded-for':'198.51.100.'+IPN,...h},body:body?JSON.stringify(body):undefined});return{s:r.status,j:await r.json()};};
const adm={'x-admin-pin':PIN};let ok=0;
let IPN=1;const T=async(n,f)=>{IPN++;try{await f();ok++;console.log('PASS',n);}catch(e){console.log('FAIL',n,'\n ',e.message);process.exitCode=1;}};
(async()=>{await sleep(800);
 const {j:{code}}=await api('POST','/api/admin/sessions',null,adm);const toks=[];
 const raw=p=>new Promise(r=>require('node:http').get({host:'127.0.0.1',port:P,path:p},x=>{x.resume();r(x.statusCode);}));
 await T('fichiers sensibles inaccessibles (base, sources, traversée de chemin)',async()=>{for(const p of['/littopia.db','/backend/server.js','/%2e%2e/backend/server.js','/..%2fbackend%2fcards.js','/../data/littopia.db','/.env'])assert.notEqual(await raw(p),200,p);});
 await T('en-têtes de sécurité sur pages et API',async()=>{for(const p of['/','/api/me']){const h=(await fetch(B+p)).headers;assert.equal(h.get('x-content-type-options'),'nosniff');assert.ok(h.get('content-security-policy').includes("script-src 'self'"));assert.equal(h.get('x-frame-options'),'DENY');}});
 await T('requêtes invalides : JSON malformé, corps trop gros, route inconnue, sans fuite d\'informations',async()=>{
  assert.equal((await fetch(B+'/api/join',{method:'POST',headers:{'content-type':'application/json'},body:'{pas du json'})).status,400);
  const r2=await fetch(B+'/api/join',{method:'POST',body:'x'.repeat(200000)}).catch(()=>null);assert.ok(!r2||r2.status===413);
  const r3=await fetch(B+'/api/inconnu'),tx=await r3.text();assert.equal(r3.status,404);const j3=JSON.parse(tx);assert.deepEqual(Object.keys(j3),['error']);assert.ok(!/ at |\.js|sqlite|\/mnt\//i.test(j3.error));});
 await T('point de santé /healthz et fichiers compressés avec ETag (chargement rapide sur réseau moyen)',async()=>{
  assert.equal((await fetch(B+'/healthz')).status,200);
  const r=await fetch(B+'/app.js',{headers:{'accept-encoding':'gzip'}});assert.equal(r.status,200);assert.equal(r.headers.get('content-encoding'),'gzip');const et=r.headers.get('etag');assert.ok(et);
  assert.equal((await fetch(B+'/app.js',{headers:{'if-none-match':et}})).status,304);});
 await T('accès admin refusé sans PIN',async()=>assert.equal((await api('POST','/api/admin/sessions')).s,401));
 await T('8 inscriptions simultanées = 8 cartes distinctes',async()=>{
  const rs=await Promise.all(Array.from({length:8},(_,i)=>api('POST','/api/join',{code,prenom:i<2?'Alex':'P'+i,nom:i<2?'Martin':'N'+i})));
  rs.forEach(r=>{assert.equal(r.s,201);toks.push(r.j.token);});
  assert.equal(new Set(rs.map(r=>r.j.card.id)).size,8);});
 await T('9e participant refusé (paquet épuisé) et alerte organisateur',async()=>{
  assert.deepEqual((await api('POST','/api/join',{code,prenom:'Z',nom:'Z'})).j,{error:'paquet_epuise'});
  assert.equal((await api('GET','/api/admin/sessions/'+code,null,adm)).j.alerts.length,1);});
 await T('deux homonymes : comptes et jetons distincts',async()=>assert.equal(new Set(toks.slice(0,2)).size,2));
 await T('la carte est conservée à la reconnexion',async()=>{
  const a=await api('GET','/api/me',null,{authorization:'Bearer '+toks[3]}),b=await api('GET','/api/me',null,{authorization:'Bearer '+toks[3]});
  assert.equal(a.s,200);assert.equal(a.j.card.id,b.j.card.id);});
 await T('jeton invalide refusé',async()=>assert.equal((await api('GET','/api/me',null,{authorization:'Bearer x'})).s,401));
 await T('code de session inconnu',async()=>assert.equal((await api('POST','/api/join',{code:'XXXXXX',prenom:'a',nom:'b'})).s,404));
 const ex={'x-expert-pin':'654321'},as=t=>({authorization:'Bearer '+t});let ps;
 await T('expert : lecture et pilotage oui, création de session et équipes non',async()=>{
  assert.equal((await api('POST','/api/admin/sessions',null,ex)).s,401);assert.equal((await api('POST','/api/expert/sessions',null,ex)).s,403);
  assert.equal((await api('GET','/api/expert/sessions/'+code,null,ex)).s,200);assert.equal((await api('GET','/api/expert/sessions/'+code,null,adm)).s,401);});
 await T('équipes : 4+4, une 5e personne refusée, sans équipe pas de sélection',async()=>{
  ps=(await api('GET','/api/admin/sessions/'+code,null,adm)).j.participants;
  assert.equal((await api('POST','/api/team/select',{measure:'dunes',on:true},as(toks[0]))).s,409);
  for(let i=0;i<8;i++)assert.equal((await api('PUT','/api/admin/users/'+ps[i].id+'/team',{team:i<4?'bleue':'verte'},adm)).s,200);
  assert.equal((await api('PUT','/api/admin/users/'+ps[4].id+'/team',{team:'bleue'},adm)).s,409);});
 await T('budget serveur : 5 ressources par équipe, équipes indépendantes',async()=>{
  const tm={};for(const t of toks){tm[(await api('GET','/api/me',null,as(t))).j.user.team]=t;}
  const sel=(t,m,on=true)=>api('POST','/api/team/select',{measure:m,on},as(t));
  assert.equal((await sel(tm.bleue,'digues')).j.left,3);assert.equal((await sel(tm.bleue,'zones_humides')).j.left,1);
  assert.equal((await sel(tm.bleue,'repli')).s,409);assert.equal((await sel(tm.bleue,'batiments')).j.left,0);assert.equal((await sel(tm.bleue,'dunes')).s,409);
  assert.equal((await sel(tm.verte,'repli')).j.left,2);assert.deepEqual((await api('GET','/api/me',null,as(tm.verte))).j.team.picks,['repli']);
  assert.equal((await sel(tm.bleue,'digues',false)).j.left,2);});
 await T('organisateur : réémission du jeton d\'un étudiant',async()=>{
  const card={};for(const t of toks)card[t]=(await api('GET','/api/me',null,as(t))).j.card.id;
  const r=await api('POST','/api/admin/users/'+ps[5].id+'/reissue',null,adm);assert.equal(r.s,200);
  const bad=[];for(const t of toks)if((await api('GET','/api/me',null,as(t))).s===401)bad.push(t);
  assert.equal(bad.length,1);assert.equal((await api('GET','/api/me',null,as(r.j.token))).j.card.id,card[bad[0]]);toks[toks.indexOf(bad[0])]=r.j.token;});
 await T('le serveur sert l\'application',async()=>{const r=await fetch(B+'/');assert.equal(r.status,200);assert.ok((await r.text()).includes('LITTOPIA'));});
 const me=()=>api('GET','/api/me',null,{authorization:'Bearer '+toks[0]}).then(r=>r.j.clock);
 await T('un jeton de participant n\'ouvre aucune route admin/expert',async()=>{for(const h of[{'x-admin-pin':toks[0]},{'x-expert-pin':toks[0]}]){assert.equal((await api('GET','/api/admin/sessions/'+code,null,h)).s,401);assert.equal((await api('GET','/api/expert/sessions/'+code,null,h)).s,401);}});
 await T('limitation séparée : 60 codes de session erronés tolérés (fautes de frappe), 61e refusé',async()=>{const h={'x-forwarded-for':'203.0.113.77'};let l;for(let i=0;i<60;i++)l=(await api('POST','/api/join',{code:'ZZZZZZ',prenom:'a',nom:'b'},h)).s;assert.equal(l,404);assert.equal((await api('POST','/api/join',{code:'ZZZZZZ',prenom:'a',nom:'b'},h)).s,429);});
 await T('limitation derrière un proxy : une valeur X-Forwarded-For forgée par le client ne contourne pas le blocage',async()=>{let l;for(let i=0;i<12;i++)l=(await api('GET','/api/admin/sessions/'+code,null,{'x-admin-pin':'mauvais','x-forwarded-for':'10.9.8.'+i+', 203.0.113.55'})).s;assert.equal(l,429);});
 await T('limitation des essais de PIN (429 après 10 échecs)',async()=>{const h={'x-admin-pin':'mauvais','x-forwarded-for':'203.0.113.9'};let l;for(let i=0;i<12;i++)l=(await api('GET','/api/admin/sessions/'+code,null,h)).s;assert.equal(l,429);});
 await T('chronomètre : lobby puis démarrage serveur',async()=>{assert.equal((await me()).step,0);await api('POST','/api/admin/sessions/'+code+'/start',null,adm);await sleep(300);assert.ok((await me()).elapsedMs>100000);});
 await T('pause : le temps est figé pour tous, reprise OK',async()=>{await api('POST','/api/admin/sessions/'+code+'/pause',null,adm);const a=await me();await sleep(300);const b=await me();assert.equal(a.elapsedMs,b.elapsedMs);assert.equal(b.state,'paused');await api('POST','/api/admin/sessions/'+code+'/resume',null,adm);await sleep(200);assert.ok((await me()).elapsedMs>a.elapsedMs);});
 await T('sauvegardes : automatiques pendant la partie (cohérentes), téléchargement réservé à l\'organisateur',async()=>{
  for(let i=0;i<30&&!(fs.existsSync('/tmp/lx-test-bk')&&fs.readdirSync('/tmp/lx-test-bk').some(x=>x.startsWith('littopia-auto-')));i++)await sleep(200);
  const f=fs.readdirSync('/tmp/lx-test-bk').find(x=>x.startsWith('littopia-auto-'));assert.ok(f,'aucune sauvegarde automatique');
  const {DatabaseSync}=require('node:sqlite'),c=new DatabaseSync('/tmp/lx-test-bk/'+f,{readOnly:true});assert.equal(c.prepare('PRAGMA integrity_check').get().integrity_check,'ok');c.close();
  const r=await fetch(B+'/api/admin/backup',{headers:{'x-admin-pin':PIN,'x-forwarded-for':'198.51.100.99'}});assert.equal(r.status,200);const buf=Buffer.from(await r.arrayBuffer());assert.equal(buf.slice(0,15).toString(),'SQLite format 3');
  assert.equal((await fetch(B+'/api/admin/backup',{headers:{'x-expert-pin':'654321','x-forwarded-for':'198.51.100.98'}})).status,401);assert.equal((await fetch(B+'/api/admin/backup',{headers:{'x-forwarded-for':'198.51.100.97'}})).status,401);});
 await T('état de connexion des participants (en ligne / jamais connecté)',async()=>{
  const n=(await api('POST','/api/join',{code,prenom:'Jamais',nom:'Connecté'}));if(n.s===201){const v=(await api('GET','/api/admin/sessions/'+code,null,adm)).j.participants;assert.equal(v.find(p=>p.prenom==='Jamais').seenMs,null);}
  await api('GET','/api/me',null,as(toks[1]));const w=(await api('GET','/api/admin/sessions/'+code,null,adm)).j.participants;assert.ok(w.some(p=>p.seenMs!==null&&p.seenMs<5000));});
 await T('événement dû à 8 min (temps accéléré) et révélé une seule fois',async()=>{
  for(let i=0;i<30&&!(await me()).eventDue;i++)await sleep(100);assert.ok((await me()).eventDue);
  assert.equal((await api('POST','/api/admin/sessions/'+code+'/reveal-event',null,adm)).s,200);
  assert.equal((await api('POST','/api/admin/sessions/'+code+'/reveal-event',null,adm)).s,409);assert.equal((await me()).eventRevealed,true);});
 await T('fiche commune : validée côté serveur, partagée entre les deux équipes',async()=>{
  const put=(t,b)=>api('PUT','/api/fiche',b,as(t));
  assert.equal((await put(toks[0],{measures:['digues','dunes','repli','activites']})).s,400);assert.equal((await put(toks[0],{measures:['digues','digues']})).s,400);assert.equal((await put(toks[0],{measures:['inconnue']})).s,400);
  assert.equal((await put(toks[0],{plan10:'x'.repeat(2000)})).s,400);assert.equal((await put(toks[0],{scores:{securite:6}})).s,400);assert.equal((await put(toks[0],{scores:{inconnu:3}})).s,400);
  assert.equal((await put('faux',{plan10:'a'})).s,401);
  assert.equal((await put(toks[0],{measures:['digues','dunes','repli'],plan10:'Entretien et dunes'})).s,200);assert.equal((await put(toks[7],{scores:{securite:4},compromis:'Accord mixte'})).s,200);
  const g=(await api('GET','/api/fiche',null,as(toks[5]))).j;assert.deepEqual(g.fiche.measures,['digues','dunes','repli']);assert.equal(g.fiche.plan10,'Entretien et dunes');assert.equal(g.fiche.scores.securite,4);assert.equal(g.fiche.compromis,'Accord mixte');});
 await T('validation de la fiche : trois mesures exigées, expert ou organisateur seulement, puis lecture seule',async()=>{
  const s2=(await api('POST','/api/admin/sessions',null,adm)).j.code;assert.equal((await api('POST','/api/expert/sessions/'+s2+'/validate-fiche',null,ex)).s,409);
  assert.equal((await api('POST','/api/admin/sessions/'+code+'/validate-fiche',null,as(toks[0]))).s,401);
  assert.equal((await api('POST','/api/expert/sessions/'+code+'/validate-fiche',null,ex)).s,200);assert.equal((await api('PUT','/api/fiche',{plan20:'x'},as(toks[0]))).j.error,'fiche_validee');});
 await T('QCM : fermé avant la 17e minute, correction serveur, une seule réponse par question',async()=>{
  assert.equal((await api('GET','/api/qcm',null,as(toks[0]))).s,403);await api('POST','/api/admin/sessions/'+code+'/pause',null,adm);
  for(let i=0;i<4&&(await me()).step<7;i++)assert.equal((await api('POST','/api/expert/sessions/'+code+'/next',null,ex)).s,200);assert.equal((await me()).step,7);
  const g=await api('GET','/api/qcm',null,as(toks[0]));assert.equal(g.s,200);assert.equal(g.j.questions.length,5);const raw=JSON.stringify(g.j);assert.ok(!raw.includes('"bonne"')&&!raw.includes('universelle'));
  const QC=require('../backend/qcm.js'),good=(qs,n)=>Object.entries(qs[n-1].options).find(([l,x])=>x===QC[n-1].options[QC[n-1].bonne])[0];
  const g1=good(g.j.questions,1),bad=g1==='A'?'B':'A';
  const a=(await api('POST','/api/qcm/answer',{q:1,choice:bad},as(toks[0]))).j;assert.deepEqual([a.correct,a.bonne],[false,g1]);assert.ok(a.explication.includes('universelle'));
  const orders=new Set();for(const k of toks){const r=await api('GET','/api/qcm',null,as(k));orders.add(good(r.j.questions,1)+good(r.j.questions,2)+good(r.j.questions,3));}assert.ok(orders.size>=3,'ordre des réponses identique pour tous');
  assert.equal(good((await api('GET','/api/qcm',null,as(toks[0]))).j.questions,1),g1);
  assert.equal((await api('POST','/api/qcm/answer',{q:1,choice:'B'},as(toks[0]))).s,409);assert.equal((await api('POST','/api/qcm/answer',{q:9,choice:'B'},as(toks[0]))).s,400);assert.equal((await api('POST','/api/qcm/answer',{q:2,choice:'Z'},as(toks[0]))).s,400);
  let sc=0;for(let n=2;n<=5;n++){const r=(await api('POST','/api/qcm/answer',{q:n,choice:'B'},as(toks[0]))).j;sc+=r.correct?1:0;}
  assert.equal((await api('GET','/api/qcm',null,as(toks[0]))).j.score,sc);assert.equal((await api('GET','/api/qcm',null,as(toks[1]))).j.score,0);});
 await T('fin de partie : temps figé, résultats pour l\'organisateur, étape finale',async()=>{
  assert.equal((await api('POST','/api/expert/sessions/'+code+'/finish',null,ex)).s,200);const a=await me();await sleep(200);const b=await me();assert.equal(a.elapsedMs,b.elapsedMs);assert.equal(b.step,8);assert.equal(b.state,'finished');
  const r=(await api('GET','/api/admin/sessions/'+code+'/results',null,adm)).j;assert.equal(r.qcm.length,8);assert.equal(r.fiche.validated,true);assert.equal(r.qcm.filter(x=>x.answered===5).length,1);
  assert.equal((await api('GET','/api/admin/sessions/'+code+'/results',null,{'x-expert-pin':'654321'})).s,401);});
 await T('organisateur : groupe JPE, réinitialisation confirmée et réservée',async()=>{
  assert.equal((await api('PUT','/api/admin/users/'+ps[0].id+'/group',{group:'Master 2 UAE'},adm)).s,200);assert.equal((await api('GET','/api/admin/sessions/'+code,null,adm)).j.participants.find(p=>p.id===ps[0].id).group,'Master 2 UAE');
  assert.equal((await api('POST','/api/expert/sessions/'+code+'/reset',{confirm:code},ex)).s,403);assert.equal((await api('POST','/api/admin/sessions/'+code+'/reset',{confirm:'NON'},adm)).s,409);
  assert.equal((await api('POST','/api/admin/sessions/'+code+'/reset',{confirm:code},adm)).s,200);const v=(await api('GET','/api/admin/sessions/'+code,null,adm)).j;assert.equal(v.participants.length,0);assert.equal(v.cardsLeft,8);assert.equal(v.clock.state,'lobby');assert.equal(v.fiche.measures,0);
  assert.equal((await api('GET','/api/me',null,as(toks[0]))).s,401);assert.equal((await api('POST','/api/join',{code,prenom:'Nouveau',nom:'Départ'})).s,201);});
 console.log(ok+' tests réussis');srv.kill();})();
