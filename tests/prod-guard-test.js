'use strict';
// Garde-fous de production : PIN faibles refusés, mode accéléré refusé, Railway sans volume persistant refusé.
const {spawnSync,spawn}=require('node:child_process'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const S=path.join(__dirname,'../backend/server.js'),d=fs.mkdtempSync(path.join(os.tmpdir(),'lx-pg-'));
const run=(env)=>spawnSync('node',[S],{env:{PATH:process.env.PATH,NODE_ENV:'production',PORT:'3087',DB_FILE:path.join(d,'x/l.db'),...env},encoding:'utf8',timeout:4000});
let n=0;const T=(x,c)=>{n++;console.log('PASS',x,c||'');};
let r=run({ADMIN_PIN:'orga',EXPERT_PIN:'expert'});assert.equal(r.status,1);T('PIN de démonstration (orga / expert) refusés en production');
r=run({ADMIN_PIN:'MêmePinPourTous1',EXPERT_PIN:'MêmePinPourTous1'});assert.equal(r.status,1);T('PIN organisateur = PIN expert refusé');
r=run({ADMIN_PIN:'Un-Vrai-Pin-Orga-91',EXPERT_PIN:'Un-Vrai-Pin-Expert-7',CLOCK_SPEED:'60'});assert.equal(r.status,1);T('chronomètre accéléré refusé en production');
r=run({ADMIN_PIN:'Un-Vrai-Pin-Orga-91',EXPERT_PIN:'Un-Vrai-Pin-Expert-7',RAILWAY_ENVIRONMENT:'production'});assert.equal(r.status,1);assert.ok(/volume persistant/.test(r.stderr));T('Railway sans volume persistant : le serveur refuse de démarrer (pas de perte silencieuse de données)');
r=run({ADMIN_PIN:'Un-Vrai-Pin-Orga-91',EXPERT_PIN:'Un-Vrai-Pin-Expert-7',RAILWAY_ENVIRONMENT:'production',RAILWAY_VOLUME_MOUNT_PATH:path.join(d,'autre')});assert.equal(r.status,1);T('Railway avec une base hors du volume : refus');
const s=spawn('node',[S],{env:{PATH:process.env.PATH,NODE_ENV:'production',PORT:'3087',HOST:'127.0.0.1',DB_FILE:path.join(d,'vol/littopia.db'),RAILWAY_ENVIRONMENT:'production',RAILWAY_VOLUME_MOUNT_PATH:path.join(d,'vol'),ADMIN_PIN:'Un-Vrai-Pin-Orga-91',EXPERT_PIN:'Un-Vrai-Pin-Expert-7'},stdio:'ignore'});
(async()=>{let ok=false;for(let i=0;i<40&&!ok;i++){try{ok=(await fetch('http://127.0.0.1:3087/healthz')).status===200;}catch{await new Promise(r=>setTimeout(r,100));}}s.kill();assert.ok(ok);T('Railway avec volume correct : démarrage et /healthz = 200');assert.ok(fs.existsSync(path.join(d,'vol/littopia.db')));T('la base est bien créée sur le volume');console.log(n+' contrôles réussis');})().catch(e=>{console.log('FAIL',e.message);process.exit(1);});
