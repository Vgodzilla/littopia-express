'use strict';
// HTTPS direct (sans Caddy) avec une autorité locale générée par deploy/make-local-cert.sh : la chaîne est VÉRIFIÉE, pas ignorée.
const {spawn,spawnSync}=require('node:child_process'),https=require('node:https'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'lx-tls-')),P=3095;
assert.equal(spawnSync('sh',[path.join(__dirname,'../deploy/make-local-cert.sh'),'127.0.0.1',dir]).status,0);
const v=spawnSync('openssl',['verify','-CAfile',path.join(dir,'ca.crt'),path.join(dir,'server.pem')],{encoding:'utf8'});assert.ok(v.stdout.includes('OK'));console.log('PASS certificat serveur signé par l\'autorité locale (openssl verify)');
const srv=spawn('node',[path.join(__dirname,'../backend/server.js')],{env:{...process.env,PORT:P,DB_FILE:path.join(dir,'t.db'),ADMIN_PIN:'Tls-Test-Admin1',EXPERT_PIN:'Tls-Test-Expert1',TLS_KEY:path.join(dir,'server.key'),TLS_CERT:path.join(dir,'server.pem')},stdio:'ignore'});
const get=(ca)=>new Promise((res,rej)=>https.get({host:'127.0.0.1',port:P,path:'/',ca},r=>{r.resume();res(r.statusCode);}).on('error',rej));
(async()=>{let st;for(let i=0;i<50;i++){try{st=await get(fs.readFileSync(path.join(dir,'ca.crt')));break;}catch(e){if(i===49)throw e;await new Promise(r=>setTimeout(r,100));}}
 assert.equal(st,200);console.log('PASS page servie en HTTPS, chaîne vérifiée avec ca.crt');
 await assert.rejects(()=>get(undefined),/self.signed|unable to verify|UNABLE_TO_VERIFY/i);console.log('PASS sans ca.crt, le navigateur refuserait : l\'installation de ca.crt sur les appareils est bien nécessaire');
 srv.kill();})().catch(e=>{console.log('FAIL',e.message);srv.kill();process.exit(1);});
