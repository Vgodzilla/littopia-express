'use strict';
// Arrêt BRUTAL (kill -9) en pleine partie : données conservées, chronomètre mis en pause à l'heure du dernier battement, événement non rejouable.
const {spawn}=require('node:child_process'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'lx-cr-')),P=3094,B='http://127.0.0.1:'+P,adm={'x-admin-pin':'Crash-Test-1'},ex={'x-expert-pin':'Crash-Expert-1'};
const env={...process.env,PORT:P,DB_FILE:path.join(dir,'d.db'),ADMIN_PIN:'Crash-Test-1',EXPERT_PIN:'Crash-Expert-1',HEARTBEAT_MS:'300'};delete env.CLOCK_SPEED;
const up=async()=>{const s=spawn('node',[path.join(__dirname,'../backend/server.js')],{env,stdio:'ignore'});for(let i=0;i<50;i++){try{await fetch(B+'/api/me');return s;}catch{await new Promise(r=>setTimeout(r,100));}}throw new Error('non démarré');};
const api=async(m,p,b,h={})=>{const r=await fetch(B+p,{method:m,headers:{'content-type':'application/json',...h},body:b?JSON.stringify(b):undefined});return{s:r.status,j:await r.json()};};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{let srv=await up(),n=0;const T=(x,c)=>{n++;console.log('PASS',x,c||'');};
 const code=(await api('POST','/api/admin/sessions',null,adm)).j.code,u=(await api('POST','/api/join',{code,prenom:'Test',nom:'Crash'})).j;
 await api('POST','/api/admin/sessions/'+code+'/start',null,adm);await sleep(2200);await api('POST','/api/expert/sessions/'+code+'/reveal-event',null,ex);await sleep(600);
 srv.kill('SIGKILL');const tKill=Date.now();await sleep(3500);srv=await up();
 const me=(await api('GET','/api/me',null,{authorization:'Bearer '+u.token})).j;
 assert.equal(me.card.id,u.card.id);T('après kill -9 : compte et carte conservés');
 assert.equal(me.clock.state,'paused');assert.ok(me.clock.elapsedMs>1800&&me.clock.elapsedMs<3400,'elapsed '+me.clock.elapsedMs);T('chronomètre en pause à l\'heure du dernier battement, arrêt non compté',me.clock.elapsedMs+' ms (arrêt de '+(Date.now()-tKill)+' ms non compté)');
 assert.equal(me.clock.eventRevealed,true);assert.equal((await api('POST','/api/expert/sessions/'+code+'/reveal-event',null,ex)).s,409);T('événement déjà révélé : pas de seconde révélation');
 assert.equal((await api('POST','/api/expert/sessions/'+code+'/resume',null,ex)).s,200);await sleep(700);const c2=(await api('GET','/api/me',null,{authorization:'Bearer '+u.token})).j.clock;assert.equal(c2.state,'running');assert.ok(c2.elapsedMs>me.clock.elapsedMs);T('reprise par l\'expert : le chronomètre repart de là où il s\'était arrêté');
 srv.kill('SIGTERM');await sleep(500);srv=await up();const c3=(await api('GET','/api/me',null,{authorization:'Bearer '+u.token})).j.clock;assert.equal(c3.state,'paused');assert.ok(Math.abs(c3.elapsedMs-c2.elapsedMs)<1500);T('arrêt propre (SIGTERM) : temps conservé à la seconde près');
 srv.kill();console.log(n+' contrôles réussis');})().catch(e=>{console.log('FAIL',e.message);process.exit(1);});
