'use strict';
// Sauvegarde cohérente (compatible WAL) : VACUUM INTO produit un instantané complet, même pendant les écritures.
// Usage : node backup.js [étiquette]   (ex. avant-evenement, apres-evenement)
const {DatabaseSync}=require('node:sqlite'),PT=require('node:path'),fs=require('node:fs');
const SRC=process.env.DB_FILE||PT.join(__dirname,'../data/littopia.db'),DIR=process.env.BACKUP_DIR||PT.join(__dirname,'../backups');
fs.mkdirSync(DIR,{recursive:true,mode:0o700});
const out=PT.join(DIR,'littopia-'+(process.argv[2]||'manuel').replace(/[^\w-]/g,'')+'-'+new Date().toISOString().replace(/[:.]/g,'-')+'.db');
const db=new DatabaseSync(SRC,{readOnly:true});db.exec("VACUUM INTO '"+out.replace(/'/g,"''")+"'");db.close();fs.chmodSync(out,0o600);
const c=new DatabaseSync(out,{readOnly:true}),ok=c.prepare('PRAGMA integrity_check').get().integrity_check==='ok';c.close();
console.log(ok?'Sauvegarde OK : '+out:'ÉCHEC du contrôle d\'intégrité : '+out);process.exit(ok?0:1);
