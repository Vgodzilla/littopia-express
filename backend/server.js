'use strict';
// LITTOPIA EXPRESS – backend (Node ≥ 22, aucune dépendance, SQLite persistant).
const http=require('node:http'),crypto=require('node:crypto'),{DatabaseSync}=require('node:sqlite');
const CARDS=require('./cards.js'),QCM=require('./qcm.js');
const PORT=+process.env.PORT||3000,SPEED=+process.env.CLOCK_SPEED||1,DB_FILE=process.env.DB_FILE||require('node:path').join(__dirname,'../data/littopia.db'),HOST=process.env.HOST||'127.0.0.1';
const PROD=process.env.NODE_ENV==='production',DEMO=['123456','654321','000000','111111','12345678'];
function pin(n){let v=process.env[n];if(PROD){if(!v||v.length<8||DEMO.includes(v)){console.error(n+' absent ou trop faible (8 caractères minimum, pas de PIN de démonstration) : arrêt.');process.exit(1);}return v;}
 if(!v){v=String(crypto.randomInt(100000,999999));console.log('[dev] '+n+' généré : '+v);}return v;}
const PIN=pin('ADMIN_PIN'),EPIN=pin('EXPERT_PIN');
if(PROD&&(PIN===EPIN||SPEED!==1)){console.error('Production : PIN organisateur et expert distincts, et CLOCK_SPEED doit être absent (mode accéléré interdit).');process.exit(1);}
if(SPEED!==1)console.log('[attention] chronomètre accéléré x'+SPEED+' (tests uniquement)');
const PT=require('node:path'),fs=require('node:fs'),FE=PT.join(__dirname,'../frontend'),MIME={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.svg':'image/svg+xml','.json':'application/json'};
const MEASURES={digues:2,zones_humides:2,dunes:1,repli:3,batiments:1,activites:2},BUDGET=5;
const SEC={'x-content-type-options':'nosniff','referrer-policy':'no-referrer','x-frame-options':'DENY','permissions-policy':'camera=(),microphone=(),geolocation=()','content-security-policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"};
const FAILS=new Map(),TRUST=process.env.TRUST_PROXY==='1';
const HOPS=Math.max(1,+process.env.TRUST_PROXY_HOPS||1);
const ipOf=r=>{if(!TRUST)return r.socket.remoteAddress;const p=String(r.headers['x-forwarded-for']||'').split(',').map(x=>x.trim()).filter(Boolean);return p[p.length-HOPS]||r.socket.remoteAddress;};
const recent=ip=>{const t=Date.now()-300000,a=(FAILS.get(ip)||[]).filter(x=>x>t);FAILS.set(ip,a);return a;};
const limited=(k,n)=>recent(k).length>=n,note=k=>recent(k).push(Date.now());
require('node:fs').mkdirSync(require('node:path').dirname(DB_FILE),{recursive:true,mode:0o700});
if(process.env.RAILWAY_ENVIRONMENT){const PT2=require('node:path'),v=process.env.RAILWAY_VOLUME_MOUNT_PATH;if(!v||!PT2.resolve(DB_FILE).startsWith(PT2.resolve(v)+PT2.sep)){console.error('ARRÊT : aucun volume persistant utilisable (RAILWAY_VOLUME_MOUNT_PATH absent, ou DB_FILE hors du volume). La base serait perdue à chaque redéploiement.');process.exit(1);}}
const db=new DatabaseSync(DB_FILE);
db.exec(`PRAGMA journal_mode=WAL;PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY,code TEXT UNIQUE NOT NULL,state TEXT NOT NULL DEFAULT 'lobby',started_at INTEGER,elapsed_ms REAL NOT NULL DEFAULT 0,event_revealed INTEGER NOT NULL DEFAULT 0,created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,session_id INTEGER NOT NULL REFERENCES sessions(id),prenom TEXT NOT NULL,nom TEXT NOT NULL,kind TEXT NOT NULL DEFAULT 'participant',jpe_group TEXT,team TEXT CHECK(team IN('bleue','verte')),token TEXT UNIQUE NOT NULL,created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS dealt(session_id INTEGER NOT NULL,card_id TEXT NOT NULL,user_id INTEGER UNIQUE NOT NULL REFERENCES users(id),PRIMARY KEY(session_id,card_id));
CREATE TABLE IF NOT EXISTS team_picks(session_id INTEGER NOT NULL,team TEXT NOT NULL,measure_id TEXT NOT NULL,PRIMARY KEY(session_id,team,measure_id));
CREATE TABLE IF NOT EXISTS fiche(session_id INTEGER PRIMARY KEY,measures TEXT NOT NULL DEFAULT '[]',plan10 TEXT NOT NULL DEFAULT '',plan20 TEXT NOT NULL DEFAULT '',compromis TEXT NOT NULL DEFAULT '',desaccord TEXT NOT NULL DEFAULT '',scores TEXT NOT NULL DEFAULT '{}',validated INTEGER NOT NULL DEFAULT 0,updated_at INTEGER);
CREATE TABLE IF NOT EXISTS qcm(user_id INTEGER NOT NULL,q INTEGER NOT NULL,choice TEXT NOT NULL,correct INTEGER NOT NULL,PRIMARY KEY(user_id,q));
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY,session_id INTEGER,msg TEXT,at INTEGER);`);
const q=(s,...a)=>db.prepare(s).get(...a),run=(s,...a)=>db.prepare(s).run(...a);
try{db.exec('ALTER TABLE sessions ADD COLUMN last_seen INTEGER');}catch{}
const beat=()=>{try{run("UPDATE sessions SET last_seen=? WHERE state='running'",Date.now());}catch{}};
{const rs=db.prepare("SELECT id,started_at,last_seen FROM sessions WHERE state='running'").all();
 for(const x of rs)run("UPDATE sessions SET state='paused',elapsed_ms=elapsed_ms+(?-started_at)*?,started_at=NULL WHERE id=?",Math.max(x.started_at,x.last_seen||x.started_at),SPEED,x.id);
 if(rs.length)console.log('[reprise] '+rs.length+' partie(s) mise(s) en pause au redémarrage (temps d\'arrêt non compté) : l\'expert ou l\'organisateur doit reprendre.');}
setInterval(beat,+process.env.HEARTBEAT_MS||5000).unref();for(const sg of['SIGTERM','SIGINT'])process.on(sg,()=>{beat();process.exit(0);});
const cardOf=id=>CARDS.find(c=>c.id===id)||null;
const same=(a,b)=>{a=Buffer.from(String(a));b=Buffer.from(String(b));return a.length===b.length&&crypto.timingSafeEqual(a,b);};
const DUR=20*60000;
function clock(s){let el=s.elapsed_ms+(s.state==='running'?(Date.now()-s.started_at)*SPEED:0);el=Math.min(el,DUR);const m=el/60000;
 return{state:s.state,elapsedMs:Math.floor(el),remainingMs:Math.floor(DUR-el),eventInMs:Math.max(0,Math.floor(8*60000-el)),
  step:s.state==='lobby'?0:s.state==='finished'?8:m<2?1:m<4?2:m<8?3:m<14?5:m<17?6:7,eventDue:el>=8*60000,eventRevealed:!!s.event_revealed,finished:el>=DUR||s.state==='finished'};}
function join(code,prenom,nom){
 const s=q('SELECT * FROM sessions WHERE code=?',code);if(!s)return[404,{error:'session_introuvable'}];
 db.exec('BEGIN IMMEDIATE');
 try{
  const free=CARDS.filter(c=>!q('SELECT 1 x FROM dealt WHERE session_id=? AND card_id=?',s.id,c.id));
  if(!free.length){db.exec('ROLLBACK');run('INSERT INTO alerts(session_id,msg,at) VALUES(?,?,?)',s.id,'paquet épuisé : '+prenom+' '+nom,Date.now());return[409,{error:'paquet_epuise'}];}
  const card=free[crypto.randomInt(free.length)],token=crypto.randomBytes(24).toString('hex');
  const u=run('INSERT INTO users(session_id,prenom,nom,token,created_at) VALUES(?,?,?,?,?)',s.id,prenom,nom,token,Date.now());
  run('INSERT INTO dealt(session_id,card_id,user_id) VALUES(?,?,?)',s.id,card.id,Number(u.lastInsertRowid));
  db.exec('COMMIT');return[201,{token,user:{prenom,nom},card}];
 }catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}
}
function me(token){const u=token&&q('SELECT * FROM users WHERE token=?',token);if(!u)return[401,{error:'non_authentifie'}];SEEN.set(u.id,Date.now());
 const s=q('SELECT * FROM sessions WHERE id=?',u.session_id),d=q('SELECT card_id FROM dealt WHERE user_id=?',u.id);
 return[200,{user:{prenom:u.prenom,nom:u.nom,team:u.team,jpeGroup:u.jpe_group},card:d?cardOf(d.card_id):null,team:u.team?teamView(s.id,u.team):null,clock:clock(s)}];}
function teamView(sid,team){const picks=db.prepare('SELECT measure_id m FROM team_picks WHERE session_id=? AND team=? ORDER BY rowid').all(sid,team).map(r=>r.m),used=picks.reduce((a,m)=>a+MEASURES[m],0);return{name:team,picks,budget:BUDGET,used,left:BUDGET-used};}
const CRIT=['securite','environnement','activites','justice','faisabilite'];
function ficheOf(sid){const f=q('SELECT * FROM fiche WHERE session_id=?',sid)||{measures:'[]',plan10:'',plan20:'',compromis:'',desaccord:'',scores:'{}',validated:0,updated_at:null};
 return{measures:JSON.parse(f.measures),plan10:f.plan10,plan20:f.plan20,compromis:f.compromis,desaccord:f.desaccord,scores:JSON.parse(f.scores),validated:!!f.validated,updatedAt:f.updated_at};}
const picksOf=sid=>({bleue:teamView(sid,'bleue').picks,verte:teamView(sid,'verte').picks});
const who=t=>t&&q('SELECT * FROM users WHERE token=?',t);
function getFiche(t){const u=who(t);if(!u)return[401,{error:'non_authentifie'}];return[200,{fiche:ficheOf(u.session_id),picks:picksOf(u.session_id)}];}
function saveFiche(t,j){const u=who(t);if(!u)return[401,{error:'non_authentifie'}];const sid=u.session_id,cur=ficheOf(sid);if(cur.validated)return[409,{error:'fiche_validee'}];const set={};
 if('measures' in j){const m=j.measures;if(!Array.isArray(m)||m.length>3||new Set(m).size!==m.length||!m.every(x=>x in MEASURES))return[400,{error:'mesures_invalides'}];set.measures=JSON.stringify(m);}
 for(const k of['plan10','plan20','compromis','desaccord'])if(k in j){if(typeof j[k]!=='string'||j[k].length>1500)return[400,{error:'texte_invalide'}];set[k]=j[k];}
 if('scores' in j){const sc=j.scores;if(!sc||typeof sc!=='object')return[400,{error:'notes_invalides'}];for(const[k,v]of Object.entries(sc))if(!CRIT.includes(k)||!Number.isInteger(v)||v<1||v>5)return[400,{error:'notes_invalides'}];set.scores=JSON.stringify({...cur.scores,...sc});}
 run('INSERT OR IGNORE INTO fiche(session_id) VALUES(?)',sid);const ks=Object.keys(set);
 if(ks.length)run('UPDATE fiche SET '+ks.map(k=>k+'=?').join(',')+',updated_at=? WHERE session_id=?',...ks.map(k=>set[k]),Date.now(),sid);
 return[200,{fiche:ficheOf(sid)}];}
const ORD=(uid,qn)=>{const h=crypto.createHash('sha256').update('lx:'+uid+':'+qn).digest(),a=['A','B','C','D'];for(let i=3;i>0;i--){const j=h[i]%(i+1);[a[i],a[j]]=[a[j],a[i]];}return a;};
function qcmGate(t){const u=who(t);if(!u)return[null,[401,{error:'non_authentifie'}]];if(clock(q('SELECT * FROM sessions WHERE id=?',u.session_id)).step<7)return[null,[403,{error:'qcm_non_disponible'}]];return[u,null];}
function qcmGet(t){const[u,e]=qcmGate(t);if(e)return e;const done=db.prepare('SELECT q,choice,correct FROM qcm WHERE user_id=?').all(u.id),by=Object.fromEntries(done.map(d=>[d.q,d]));
 return[200,{questions:QCM.map(x=>{const o=ORD(u.id,x.q),L=['A','B','C','D'];return{q:x.q,titre:x.titre,question:x.question,options:Object.fromEntries(L.map((l,i)=>[l,x.options[o[i]]])),answer:by[x.q]?{choice:by[x.q].choice,correct:!!by[x.q].correct,bonne:L[o.indexOf(x.bonne)],explication:x.explication}:null};}),score:done.reduce((a,d)=>a+d.correct,0),total:QCM.length}];}
function qcmAnswer(t,j){const[u,e]=qcmGate(t);if(e)return e;const x=QCM.find(z=>z.q===j.q);if(!x||!['A','B','C','D'].includes(j.choice))return[400,{error:'reponse_invalide'}];
 const good='ABCD'[ORD(u.id,x.q).indexOf(x.bonne)],ex=q('SELECT correct FROM qcm WHERE user_id=? AND q=?',u.id,x.q);
 if(ex)return[409,{error:'deja_repondu',correct:!!ex.correct,bonne:good,explication:x.explication}];
 const ok=j.choice===good?1:0;run('INSERT INTO qcm(user_id,q,choice,correct) VALUES(?,?,?,?)',u.id,x.q,j.choice,ok);return[200,{correct:!!ok,bonne:good,explication:x.explication}];}
function select(token,j){const u=token&&q('SELECT * FROM users WHERE token=?',token);if(!u)return[401,{error:'non_authentifie'}];if(!u.team)return[409,{error:'pas_d_equipe'}];
 if(!(j.measure in MEASURES)||typeof j.on!=='boolean')return[400,{error:'mesure_ou_valeur_invalide'}];
 db.exec('BEGIN IMMEDIATE');try{const v=teamView(u.session_id,u.team),has=v.picks.includes(j.measure);
  if(j.on&&!has){if(v.used+MEASURES[j.measure]>BUDGET){db.exec('ROLLBACK');return[409,{error:'budget_depasse',...v}];}run('INSERT INTO team_picks(session_id,team,measure_id) VALUES(?,?,?)',u.session_id,u.team,j.measure);}
  else if(!j.on&&has)run('DELETE FROM team_picks WHERE session_id=? AND team=? AND measure_id=?',u.session_id,u.team,j.measure);
  db.exec('COMMIT');}catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}return[200,teamView(u.session_id,u.team)];}
function admin(path,method,role,j){
 if(method==='GET'&&path==='/api/admin/ping')return[200,{role}];
 if(method==='POST'&&path==='/api/admin/sessions'){if(role!=='admin')return[403,{error:'reserve_organisateur'}];const A='ABCDEFGHJKMNPQRSTUVWXYZ23456789';let c;
  do{c=Array.from({length:6},()=>A[crypto.randomInt(A.length)]).join('');}while(q('SELECT 1 x FROM sessions WHERE code=?',c));
  run('INSERT INTO sessions(code,created_at) VALUES(?,?)',c,Date.now());return[201,{code:c}];}
 const um=path.match(/^\/api\/admin\/users\/(\d+)\/(team|reissue|group)$/);
 if(um){if(role!=='admin')return[403,{error:'reserve_organisateur'}];const u=q('SELECT * FROM users WHERE id=?',+um[1]);if(!u)return[404,{error:'utilisateur_introuvable'}];
  if(um[2]==='group'){run('UPDATE users SET jpe_group=? WHERE id=?',String(j.group||'').trim().slice(0,60)||null,u.id);return[200,{ok:true}];}
  if(um[2]==='reissue'){const t=crypto.randomBytes(24).toString('hex');run('UPDATE users SET token=? WHERE id=?',t,u.id);return[200,{token:t}];}
  const s=q('SELECT * FROM sessions WHERE id=?',u.session_id);if(s.state!=='lobby')return[409,{error:'partie_commencee'}];
  const tm=j.team===undefined?null:j.team;if(tm!==null&&tm!=='bleue'&&tm!=='verte')return[400,{error:'equipe'}];
  if(tm&&q('SELECT count(*) n FROM users WHERE session_id=? AND team=? AND id<>?',s.id,tm,u.id).n>=4)return[409,{error:'equipe_complete'}];
  run('UPDATE users SET team=? WHERE id=?',tm,u.id);return[200,{ok:true}];}
 const m=path.match(/^\/api\/admin\/sessions\/([A-Z0-9]+)(?:\/(start|pause|resume|reveal-event|next|finish|validate-fiche|reset|fiche|results))?$/);if(!m)return[404,{error:'introuvable'}];
 const s=q('SELECT * FROM sessions WHERE code=?',m[1]);if(!s)return[404,{error:'session_introuvable'}];
 const act=m[2];
 if(act==='fiche')return[200,{fiche:ficheOf(s.id),picks:picksOf(s.id)}];
 if(act==='results'){const us=db.prepare('SELECT id,prenom,nom FROM users WHERE session_id=? ORDER BY id').all(s.id);return[200,{fiche:ficheOf(s.id),picks:picksOf(s.id),qcm:us.map(u=>({prenom:u.prenom,nom:u.nom,score:q('SELECT coalesce(sum(correct),0) n FROM qcm WHERE user_id=?',u.id).n,answered:q('SELECT count(*) n FROM qcm WHERE user_id=?',u.id).n})),clock:clock(s)}];}
 if(!act){const p=db.prepare('SELECT u.id,u.prenom,u.nom,u.team,u.jpe_group g,d.card_id FROM users u LEFT JOIN dealt d ON d.user_id=u.id WHERE u.session_id=? ORDER BY u.id').all(s.id);
  return[200,{participants:p.map(x=>({id:x.id,prenom:x.prenom,nom:x.nom,team:x.team,group:x.g,card:x.card_id,seenMs:SEEN.has(x.id)?Date.now()-SEEN.get(x.id):null})),fiche:{validated:ficheOf(s.id).validated,measures:ficheOf(s.id).measures.length},cardsLeft:CARDS.length-p.length,alerts:db.prepare('SELECT msg,at FROM alerts WHERE session_id=?').all(s.id),clock:clock(s)}];}
 if(method!=='POST')return[405,{error:'methode'}];
 if(act==='start'&&s.state==='lobby')run("UPDATE sessions SET state='running',started_at=? WHERE id=?",Date.now(),s.id);
 else if(act==='pause'&&s.state==='running')run("UPDATE sessions SET state='paused',elapsed_ms=elapsed_ms+(?-started_at)*?,started_at=NULL WHERE id=?",Date.now(),SPEED,s.id);
 else if(act==='resume'&&s.state==='paused')run("UPDATE sessions SET state='running',started_at=? WHERE id=?",Date.now(),s.id);
 else if(act==='reveal-event'){if(run('UPDATE sessions SET event_revealed=1 WHERE id=? AND event_revealed=0',s.id).changes!==1)return[409,{error:'evenement_deja_revele'}];}
 else if(act==='next'&&(s.state==='running'||s.state==='paused')){const nb=[0,2,4,8,14,17,20].map(x=>x*60000).find(b=>b>clock(s).elapsedMs+500);if(nb===undefined)return[409,{error:'derniere_etape'}];run('UPDATE sessions SET elapsed_ms=?,started_at=? WHERE id=?',nb,s.state==='running'?Date.now():null,s.id);}
 else if(act==='finish'&&(s.state==='running'||s.state==='paused'))run("UPDATE sessions SET state='finished',elapsed_ms=elapsed_ms+CASE WHEN state='running' THEN (?-started_at)*? ELSE 0 END,started_at=NULL WHERE id=?",Date.now(),SPEED,s.id);
 else if(act==='validate-fiche'){if(ficheOf(s.id).measures.length!==3)return[409,{error:'trois_mesures_requises'}];run('UPDATE fiche SET validated=1 WHERE session_id=?',s.id);}
 else if(act==='reset'){if(role!=='admin')return[403,{error:'reserve_organisateur'}];if(j.confirm!==s.code)return[409,{error:'confirmation_requise'}];
  db.exec('BEGIN IMMEDIATE');try{run('DELETE FROM qcm WHERE user_id IN(SELECT id FROM users WHERE session_id=?)',s.id);for(const t of['dealt','team_picks','fiche','alerts'])run('DELETE FROM '+t+' WHERE session_id=?',s.id);run('DELETE FROM users WHERE session_id=?',s.id);run("UPDATE sessions SET state='lobby',started_at=NULL,elapsed_ms=0,event_revealed=0 WHERE id=?",s.id);db.exec('COMMIT');}catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}}
 else return[409,{error:'action_impossible_dans_cet_etat'}];
 return[200,{clock:clock(q('SELECT * FROM sessions WHERE id=?',s.id))}];}
const SC=new Map(),SEEN=new Map();
const BK=process.env.BACKUP_DIR||PT.join(__dirname,'../backups');
function snapshot(label){fs.mkdirSync(BK,{recursive:true,mode:0o700});const f=PT.join(BK,'littopia-'+label+'-'+new Date().toISOString().replace(/[:.]/g,'-')+'.db');db.exec("VACUUM INTO '"+f.replace(/'/g,"''")+"'");fs.chmodSync(f,0o600);return f;}
function rotate(){try{for(const x of fs.readdirSync(BK).filter(x=>x.startsWith('littopia-auto-')).sort().slice(0,-30))fs.unlinkSync(PT.join(BK,x));}catch{}}
setInterval(()=>{try{if(db.prepare("SELECT 1 x FROM sessions WHERE state IN('running','paused') LIMIT 1").get()){snapshot('auto');rotate();}}catch(e){console.error('sauvegarde automatique échouée');}},+process.env.AUTOBACKUP_MS||600000).unref();
const handler=(req,res)=>{let b='';req.on('data',c=>{b+=c;if(b.length>1e5){res.writeHead(413,{...SEC,'content-type':'application/json'});res.end('{"error":"trop_volumineux"}');req.destroy();}});req.on('end',()=>{
 let G=0;const IP=ipOf(req);const out=(r)=>{if(G&&(r[0]===401||r[0]===404))note(IP+'|'+G);res.writeHead(r[0],{...SEC,'content-type':'application/json; charset=utf-8','cache-control':'no-store'});res.end(JSON.stringify(r[1]));};
 try{const path=new URL(req.url,'http://x').pathname;G=(path.startsWith('/api/admin/')||path.startsWith('/api/expert/'))?1:path==='/api/join'?2:0;if(G&&limited(IP+'|'+G,G===1?10:60))return out([429,{error:'trop_de_tentatives'}]);let j={};try{j=b?JSON.parse(b):{};}catch{return out([400,{error:'json'}]);}
  const ex=path.startsWith('/api/expert/'),ad=path.startsWith('/api/admin/');
  if(ex||ad){const h=req.headers,role=ex?(same(h['x-expert-pin']||'',EPIN)?'expert':null):(same(h['x-admin-pin']||'',PIN)?'admin':null);if(!role)return out([401,{error:'pin_invalide'}]);
   if(role==='admin'&&path==='/api/admin/backup'&&req.method==='GET'){const f=snapshot('manuel'),buf=fs.readFileSync(f);res.writeHead(200,{...SEC,'content-type':'application/octet-stream','content-disposition':'attachment; filename="'+PT.basename(f)+'"','cache-control':'no-store'});return res.end(buf);}
   return out(admin(ex?path.replace('/api/expert/','/api/admin/'):path,req.method,role,j));}
  if(req.method==='POST'&&path==='/api/join'){const c=s=>String(s||'').trim().replace(/\s+/g,' ').slice(0,60);
   const code=c(j.code).toUpperCase(),prenom=c(j.prenom),nom=c(j.nom);if(!code||!prenom||!nom)return out([400,{error:'champs_obligatoires'}]);return out(join(code,prenom,nom));}
  if(req.method==='GET'&&path==='/api/me')return out(me((req.headers.authorization||'').replace(/^Bearer /,'')));
  if(req.method==='POST'&&path==='/api/team/select')return out(select((req.headers.authorization||'').replace(/^Bearer /,''),j));
  if(req.method==='GET'&&path==='/healthz'){try{q('SELECT 1 x');return out([200,{ok:true}]);}catch(e){return out([500,{ok:false}]);}}
  if(req.method==='GET'&&!path.startsWith('/api/')){const f=PT.normalize(PT.join(FE,decodeURIComponent(path==='/'?'/index.html':path)));if(f.startsWith(FE+PT.sep)&&!/(^|[\\/])\./.test(PT.relative(FE,f))&&fs.existsSync(f)&&fs.statSync(f).isFile()){const st=fs.statSync(f);let c=SC.get(f);if(!c||c.m!==st.mtimeMs){const buf=fs.readFileSync(f),ct=MIME[PT.extname(f)]||'application/octet-stream';c={m:st.mtimeMs,buf,ct,gz:/^(text|application\/json|image\/svg)/.test(ct)?require('node:zlib').gzipSync(buf,{level:9}):null,etag:'W/"'+st.size+'-'+Math.floor(st.mtimeMs)+'"'};SC.set(f,c);}
   const h={...SEC,'cache-control':'no-cache','content-type':c.ct,etag:c.etag,vary:'Accept-Encoding'};if(req.headers['if-none-match']===c.etag){res.writeHead(304,h);return res.end();}
   if(c.gz&&/\bgzip\b/.test(req.headers['accept-encoding']||'')){res.writeHead(200,{...h,'content-encoding':'gzip'});return res.end(c.gz);}res.writeHead(200,h);return res.end(c.buf);}}
  const tk=(req.headers.authorization||'').replace(/^Bearer /,'');
  if(path==='/api/fiche'&&req.method==='GET')return out(getFiche(tk));
  if(path==='/api/fiche'&&req.method==='PUT')return out(saveFiche(tk,j));
  if(path==='/api/qcm'&&req.method==='GET')return out(qcmGet(tk));
  if(path==='/api/qcm/answer'&&req.method==='POST')return out(qcmAnswer(tk,j));
  out([404,{error:'introuvable'}]);}catch(e){console.error(e);out([500,{error:'serveur'}]);}});};
const TLS=process.env.TLS_KEY&&process.env.TLS_CERT;
(TLS?require('node:https').createServer({key:fs.readFileSync(process.env.TLS_KEY),cert:fs.readFileSync(process.env.TLS_CERT)},handler):http.createServer(handler)).listen(PORT,HOST,()=>console.log('LITTOPIA EXPRESS à l\'écoute sur '+HOST+':'+PORT+(TLS?' (HTTPS)':'')));
