# Lance toutes les batteries automatisées (sauf la partie de 20 minutes : tests/realtime.py) et enregistre un résumé honnête.
import json, os, re, subprocess, sys, time
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUITES=[('API : concurrence, cartes, budgets, accès, chrono, fiche, QCM mélangé, fin, reset, sécurité, 429, 413','node tests/test.js',r'(\d+) tests réussis',None),
 ('Arrêt brutal (kill -9) et arrêt propre : reprise du chronomètre, événement non rejoué','node tests/crash-test.js',r'(\d+) contrôles réussis',None),
 ('Sauvegarde puis restauration réelle','node tests/restore-test.js',r'(\d+) contrôles réussis',None),
 ('HTTPS direct Node : chaîne de certificats vérifiée','node tests/tls-test.js',None,'PASS'),
 ('Garde-fous de production (PIN faibles, mode accéléré, volume persistant Railway)','node tests/prod-guard-test.js',r'(\d+) contrôles réussis',None),
 ('Mobile 390 × 844 : 12 écrans (débordements, cibles tactiles, textes)','python3 tests/mobile-audit.py',r'(\d+) écrans conformes',None),
 ('Éléments graphiques : fichiers, validité, affichage réel dans l\'application','python3 tests/assets-check.py',r'(\d+) / (\d+) réussis',None),
 ('Son d\'alerte : logique (bip / muet)','python3 tests/sound-test.py',None,'PASS'),
 ('Coupures réseau et erreurs 502 : message, reprise, pas de plantage','python3 tests/offline-test.py',r'(\d+) / (\d+) réussis',None),
 ('Parcours complet accéléré, vrai serveur, 7 navigateurs, 3 tailles d\'écran','python3 tests/e2e.py',r'(\d+) / (\d+) réussis',None)]
out=[]
for name,cmd,rx,tag in SUITES:
    t=time.time(); p=subprocess.run(cmd,shell=True,cwd=R,capture_output=True,text=True,timeout=600); o=p.stdout+p.stderr
    if tag: n=o.count(tag); ok=(p.returncode==0); det=f'{n} contrôle(s)'
    else:
        m=re.search(rx,o); ok=p.returncode==0 and bool(m) and (len(m.groups())<2 or m.group(1)==m.group(2)); det=(m.group(0) if m else 'résultat introuvable')
    out.append({'suite':name,'cmd':cmd,'statut':'RÉUSSI' if ok else 'ÉCHEC','detail':det,'secondes':int(time.time()-t)}); print(('RÉUSSI ' if ok else 'ÉCHEC  ')+name+' — '+det,flush=True)
json.dump(out,open(R+'/tests/resultats-regression.json','w'),ensure_ascii=False,indent=1)
sys.exit(0 if all(x['statut']=='RÉUSSI' for x in out) else 1)
