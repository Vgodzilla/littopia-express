'use strict';
// Restauration d'une sauvegarde. ARRÊTER LE SERVEUR AVANT. Usage : node restore.js <sauvegarde.db>
const {DatabaseSync}=require('node:sqlite'),PT=require('node:path'),fs=require('node:fs');
const SRC=process.argv[2],DST=process.env.DB_FILE||PT.join(__dirname,'../data/littopia.db');
if(!SRC||!fs.existsSync(SRC)){console.error('Usage : node restore.js <sauvegarde.db>  (arrêter le serveur avant)');process.exit(2);}
try{const c=new DatabaseSync(SRC,{readOnly:true});if(c.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw new Error('contrôle d\'intégrité en échec');c.prepare('SELECT count(*) n FROM sessions').get();c.close();}
catch(e){console.error('Sauvegarde invalide, rien n\'a été modifié : '+e.message);process.exit(1);}
const keep=PT.join(PT.dirname(DST),'avant-restauration-'+new Date().toISOString().replace(/[:.]/g,'-'));fs.mkdirSync(keep,{recursive:true,mode:0o700});
for(const x of['','-wal','-shm'])if(fs.existsSync(DST+x))fs.renameSync(DST+x,PT.join(keep,PT.basename(DST)+x));
fs.copyFileSync(SRC,DST);fs.chmodSync(DST,0o600);console.log('Restauration OK. Ancienne base conservée dans '+keep);
