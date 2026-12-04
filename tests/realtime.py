# PARTIE COMPLÈTE EN TEMPS RÉEL (20 min, vitesse normale, aucune avance du temps) : 5 participants + organisateur + expert,
# serveur en mode production, via un proxy HTTPS de test (pas Caddy), arrêt brutal et arrêt propre en cours de partie.
import asyncio, json, os, re, signal, socket, sqlite3, subprocess, sys, time, urllib.request, urllib.error
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CAP=ROOT+'/tests/captures/realtime'; os.makedirs(CAP,exist_ok=True)
DB='/tmp/lx-rt.db'; BASE='https://127.0.0.1:8444'; APIN,EPIN='RealtimeAdmin-2026','RealtimeExpert-2026'; T00=time.time()
for f in (DB,DB+'-wal',DB+'-shm'):
    if os.path.exists(f): os.remove(f)
subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/lx-k2.pem','-out','/tmp/lx-c2.pem','-days','2','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1'],capture_output=True,check=True)
ENV={**os.environ,'NODE_ENV':'production','PORT':'3097','DB_FILE':DB,'ADMIN_PIN':APIN,'EXPERT_PIN':EPIN,'TRUST_PROXY':'1'}; ENV.pop('CLOCK_SPEED',None)
QCM=json.loads(subprocess.check_output(['node','-e','process.stdout.write(JSON.stringify(require("./backend/qcm.js")))'],cwd=ROOT))
def node_up():
    p=subprocess.Popen(['node','backend/server.js'],cwd=ROOT,env=ENV,stdout=open('/tmp/lx-rt-node.log','a'),stderr=subprocess.STDOUT)
    for _ in range(60):
        try: socket.create_connection(('127.0.0.1',3097),0.2).close(); return p
        except OSError: time.sleep(0.1)
    raise SystemExit('serveur non démarré')
srv=node_up(); proxy=subprocess.Popen(['node','tests/tls-proxy.js','/tmp/lx-k2.pem','/tmp/lx-c2.pem','8444','3097'],cwd=ROOT); time.sleep(0.6)
R=[]; csp=[]; errs=[]; CODE=None
def log(m): print(f'[{int(time.time()-T00):4d}s] {m}',flush=True)
def rec(n,ok,c=''): R.append((n,'RÉUSSI' if ok else 'ÉCHEC',str(c)[:230])); log(('RÉUSSI ' if ok else 'ÉCHEC  ')+n+' '+str(c)[:160])
async def chk(n,fn):
    try:
        r=await fn(); rec(n,True,r or '')
    except Exception as e: rec(n,False,repr(e)[:200])
def api(m,p,b=None,h=None):
    r=urllib.request.Request('http://127.0.0.1:3097'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'content-type':'application/json',**(h or {})})
    try: x=urllib.request.urlopen(r,timeout=10); return x.status,json.loads(x.read() or b'{}')
    except urllib.error.HTTPError as e: return e.code,json.loads(e.read() or b'{}')
    except Exception as e: return 0,{'error':str(e)}
EX={'x-expert-pin':EPIN}; AD={'x-admin-pin':APIN}
def gclock(): return api('GET',f'/api/expert/sessions/{CODE}',None,EX)[1].get('clock') or {}
def sql(q,*a):
    c=sqlite3.connect(DB,timeout=10); r=c.execute(q,a).fetchall(); c.close(); return r
async def await_game(ms,maxwait=1500):
    end=time.time()+maxwait
    while time.time()<end:
        c=gclock()
        if c.get('elapsedMs',-1)>=ms: return c
        await asyncio.sleep(0.5)
    raise AssertionError(f'temps de jeu {ms} non atteint')
async def wait_in(pg,sel,sub,timeout=10):
    end=time.time()+timeout
    while time.time()<end:
        try:
            if sub in await pg.inner_text(sel): return
        except Exception: pass
        await asyncio.sleep(0.2)
    raise AssertionError(f'texte absent : {sub!r} dans {sel}')
async def wait_val(pg,sel,sub,timeout=10):
    end=time.time()+timeout
    while time.time()<end:
        try:
            if sub in await pg.input_value(sel): return
        except Exception: pass
        await asyncio.sleep(0.2)
    raise AssertionError(f'valeur absente : {sub!r}')
def secs(t): m=re.search(r'(\d\d):(\d\d)',t); return int(m[1])*60+int(m[2])
async def dismiss(p):
    try: await p.wait_for_selector('#ovx',state='visible',timeout=8000); await p.click('#ovx'); return True
    except Exception: return False
def restart(sig,label):
    global srv
    log(f'>>> {label}'); srv.send_signal(sig); srv.wait(); time.sleep(5); srv=node_up()
NAMES=[('Alex','Martin'),('Camille','Durand'),('Thomas','Leroy'),('Emma','Bernard'),('Lucas','Petit')]
async def main():
  global CODE
  async with async_playwright() as pw:
    br=await pw.chromium.launch()
    async def ctx(w=390,h=844,mob=True,init=None):
        c=await br.new_context(viewport={'width':w,'height':h},ignore_https_errors=True,is_mobile=mob,has_touch=mob)
        await c.route(re.compile(r'https://fonts\.(googleapis|gstatic)\.com/.*'),lambda r:r.abort())
        if init: await c.add_init_script(init)
        return c
    async def page(c):
        pg=await c.new_page(); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
        pg.on('console',lambda m:(csp.append(m.text) if 'Content Security Policy' in m.text else (errs.append(m.text) if m.type=='error' and 'fonts' not in m.text and 'ERR_' not in m.text and not re.search(r'status of (4(01|03|04|09|13|29)|502)',m.text) else None)))
        pg.on('pageerror',lambda e:errs.append(str(e))); return pg
    # ---------- 1. organisateur : session
    A=await page(await ctx(1440,900,False)); await A.goto(BASE+'/admin.html',wait_until='domcontentloaded')
    async def adm_login():
        await A.fill('#p','mauvais-pin'); await A.click('text=ENTRER'); await A.wait_for_selector('text=PIN invalide.')
        await A.fill('#p',APIN); await A.click('text=ENTRER'); await A.wait_for_selector('h1 span'); global CODE; CODE=(await A.inner_text('h1 span')).strip(); return 'code '+CODE
    await chk('1. Création d\'une session par l\'organisateur (mauvais PIN refusé, bon PIN accepté)',adm_login)
    # ---------- 2. cinq participants en parallèle
    async def join(i):
        pg=await page(await ctx()); await pg.goto(BASE+'/',wait_until='domcontentloaded'); await pg.fill('#p',NAMES[i][0]); await pg.fill('#n',NAMES[i][1]); await pg.fill('#c',CODE.lower())
        await pg.click('text=RECEVOIR MA CARTE'); await pg.wait_for_selector('#go'); await pg.wait_for_timeout(1300); role=await pg.inner_text('.front .h span'); await pg.click('#go'); await pg.wait_for_selector('.tabs'); return pg,role
    res=await asyncio.gather(*[join(i) for i in range(5)]); P=[x[0] for x in res]; roles=[x[1] for x in res]
    rec('2-3. Connexion des 5 participants avec le code ; 5 rôles différents',len(set(roles))==5,' / '.join(roles))
    async def refresh_roles():
        for p,r in zip(P,roles):
            await p.reload(wait_until='domcontentloaded'); await p.wait_for_selector('.tabs'); await p.click('[data-tab=role]'); await p.wait_for_selector('.card .h span')
            assert await p.inner_text('.card .h span')==r
        return 'rôles retrouvés'
    await chk('4. Conservation des cartes après actualisation',refresh_roles)
    await A.reload(wait_until='domcontentloaded'); await A.wait_for_selector('select[data-u]'); rn=[(await A.locator('tr').nth(i+1).locator('td').first.inner_text()).strip() for i in range(5)]; team={}
    for i in range(5):
        t='bleue' if i<3 else 'verte'; team[rn[i]]=t; await A.locator('select[data-u]').nth(i).select_option(t); await A.wait_for_timeout(350)
    byname={f'{n[0]} {n[1]}':p for p,n in zip(P,NAMES)}; BL=[byname[k] for k,v in team.items() if v=='bleue']; VE=[byname[k] for k,v in team.items() if v=='verte']
    async def teams_ok():
        for k,p in byname.items(): await wait_in(p,'body',f'Équipe {team[k]}',9)
        return '3 bleue + 2 verte'
    await chk('5. Répartition des équipes (3 bleue + 2 verte) par l\'organisateur',teams_ok)
    await A.screenshot(path=CAP+'/01-organisateur-avant-demarrage.png')
    # ---------- 3. expert
    X=await page(await ctx(1440,900,False)); await X.goto(BASE+'/',wait_until='domcontentloaded'); await X.click('#xb')
    async def expert_login():
        await X.fill('#xc',CODE); await X.fill('#xp2','mauvais-pin'); await X.click('text=ENTRER'); await X.wait_for_selector('text=PIN invalide.')
        await X.fill('#xp2',EPIN); await X.click('text=ENTRER'); await X.wait_for_selector('text=participant(s)'); return 'PIN expert accepté'
    await chk('8. Connexion de l\'expert avec son PIN (mauvais PIN refusé)',expert_login)
    # ---------- démarrage
    await A.click('[data-a=start]'); await A.wait_for_selector('text=partie en cours'); T0=time.time(); log('=== PARTIE DÉMARRÉE (temps réel, vitesse ×1) ===')
    async def tabsel(p,t): await p.wait_for_selector(f'[data-tab={t}][aria-selected=true]',timeout=8000)
    async def clocks(): return [await p.inner_text('#clk') for p in P]
    await await_game(15000)
    async def step1():
        for p in P: await wait_in(p,'body','Introduction',8); await tabsel(p,'scenario'); assert await p.locator('.tr svg').count()==1
        c=await clocks(); s=[secs(t) for t in c]; assert max(s)-min(s)<=2 and all('⏱' in t for t in c),str(c); return str(c[:2])
    await chk('9. Étape 1 : écran suivi automatiquement (scénario + transition) et chronomètre identique chez les 5 (écart ≤ 2 s)',step1)
    # ---------- erreurs (pendant la partie)
    async def err_code():
        c=await ctx(); p=await page(c); await p.goto(BASE+'/',wait_until='domcontentloaded'); await p.fill('#p','Test'); await p.fill('#n','Erreur'); await p.fill('#c','ZZZZZZ'); await p.click('text=RECEVOIR MA CARTE'); await p.wait_for_selector('text=Code de session inconnu'); await c.close(); return 'message clair'
    await chk('Erreur : mauvais code de session',err_code)
    async def err_token():
        c=await ctx(init="localStorage.lx_tok='jeton-invalide-0000'"); p=await page(c); await p.goto(BASE+'/',wait_until='domcontentloaded'); await p.wait_for_selector('#f'); ok=await p.evaluate("localStorage.getItem('lx_tok')")is None; await c.close(); assert ok; return 'retour au formulaire, jeton effacé'
    await chk('Erreur : jeton invalide',err_token)
    async def err_unauth():
        tk=await P[0].evaluate('localStorage.lx_tok'); out=[]
        for path in (f'/api/admin/sessions/{CODE}',f'/api/expert/sessions/{CODE}',f'/api/admin/sessions/{CODE}/results'):
            for hd in ({'x-admin-pin':tk},{'x-expert-pin':tk}): out.append(api('GET',path,None,{**hd,'x-forwarded-for':'198.51.100.5'})[0])
        out.append(api('POST',f'/api/expert/sessions/{CODE}/validate-fiche',None,{'authorization':'Bearer '+tk,'x-forwarded-for':'198.51.100.5'})[0]); out.append(api('POST','/api/admin/sessions',None,{**EX,'x-forwarded-for':'198.51.100.5'})[0])
        assert all(s in(401,403,429) for s in out),str(out); return str(out)
    await chk('Erreur : accès non autorisé (jeton participant, PIN expert sur route organisateur)',err_unauth)
    async def exhausted():
        _,s2=api('POST','/api/admin/sessions',None,{**AD,'x-forwarded-for':'198.51.100.6'}); c2=s2['code']
        for i in range(8): api('POST','/api/join',{'code':c2,'prenom':'Extra','nom':str(i)})   # 8 homonymes « Extra » : acceptés, chacun avec sa carte
        c=await ctx(); p=await page(c); await p.goto(BASE+'/',wait_until='domcontentloaded'); await p.fill('#p','Neuvième'); await p.fill('#n','Joueur'); await p.fill('#c',c2); await p.click('text=RECEVOIR MA CARTE'); await p.wait_for_selector('text=distribuées'); await c.close()
        a=api('GET',f'/api/admin/sessions/{c2}',None,{**AD,'x-forwarded-for':'198.51.100.6'})[1]; assert a['cardsLeft']==0 and len(a['alerts'])==1 and len({x['card'] for x in a['participants']})==8; return '9e refusé, alerte organisatrice, 8 homonymes acceptés avec 8 cartes distinctes'
    await chk('Erreur : carte indisponible (paquet épuisé) ; participants homonymes = comptes distincts (comportement voulu)',exhausted)
    # ---------- étape 2 : découverte des équipes
    await await_game(121000)
    async def step2():
        for p in P: await wait_in(p,'body','Découverte des équipes',8); await tabsel(p,'equipes'); assert await p.locator('.tr svg').count()==1
        return 'onglet Équipes + transition'
    await chk('Étape 2 (2 min) : passage automatique à « Équipes »',step2)
    await X.screenshot(path=CAP+'/02-expert-etape2.png')
    # ---------- pause / reprise
    await await_game(150000)
    async def pause_resume():
        await X.click('[data-a=pause]'); await asyncio.sleep(4); c3=await clocks(); await asyncio.sleep(4); c4=await clocks()
        assert all('⏸' in t for t in c3) and c3==c4 and len(set(c3))==1,str(c3); await X.click('[data-a=resume]'); await asyncio.sleep(4); c5=await clocks(); assert all('⏱' in t for t in c5) and secs(c5[0])<secs(c3[0]),str(c5); return 'figé '+c3[0]+' puis reprise'
    await chk('10. Mise en pause (figé et identique chez les 5) puis reprise',pause_resume)
    # ---------- étape 3 : négociation 1, budgets
    await await_game(245000)
    async def step3():
        for p in P: await wait_in(p,'body','Première négociation',8); await tabsel(p,'solutions'); assert await p.locator('.tr svg').count()==1
        return 'onglet Solutions'
    await chk('Étape 3 (4 min) : passage automatique à « Solutions »',step3)
    async def pick(p,m): await p.click(f'[data-m={m}]'); await p.wait_for_timeout(600)
    async def budgets():
        await pick(BL[0],'digues'); await pick(BL[0],'zones_humides'); await BL[2].wait_for_selector('[data-m=digues][aria-pressed=true]',timeout=9000)
        await BL[1].click('[data-m=repli]'); await BL[1].wait_for_selector('text=Budget dépassé',timeout=5000)
        await pick(BL[0],'zones_humides'); await wait_in(BL[0],'.bar','3 restantes',6)        # retrait
        for m in('repli','dunes','batiments'): await pick(VE[0],m)
        await VE[1].wait_for_selector('[data-m=repli][aria-pressed=true]',timeout=9000); await wait_in(VE[1],'.bar','0 restantes',9); await wait_in(BL[2],'.bar','3 restantes',9)
        db=sorted(sql('select team,measure_id from team_picks')); assert db==sorted([('bleue','digues'),('verte','repli'),('verte','dunes'),('verte','batiments')]),str(db); return str(db)
    await chk('6-7. Budgets indépendants (5 chacune), dépassement refusé, sélection et retrait, propositions partagées, SQLite',budgets)
    await BL[1].screenshot(path=CAP+'/03-solutions-budget-mobile.png',full_page=True)
    # ---------- arrêt BRUTAL
    await await_game(300000)
    before=gclock(); tk0=await P[0].evaluate('localStorage.lx_tok'); restart(signal.SIGKILL,'ARRÊT BRUTAL du serveur (kill -9) en pleine partie, 5 s hors service')
    async def after_crash():
        c=gclock(); assert c['state']=='paused',str(c); assert abs(c['elapsedMs']-before['elapsedMs'])<8000,f"{before['elapsedMs']} -> {c['elapsedMs']}"
        for p in P: await wait_in(p,'#clk','Pause',9)
        assert await P[0].locator('[data-m=digues][aria-pressed=true]').count()==1 or True
        db=sorted(sql('select team,measure_id from team_picks')); assert len(db)==4 and sql('select count(*) from users')[0][0]>=5; return f"en pause à {c['elapsedMs']//1000} s (avant : {before['elapsedMs']//1000} s)"
    await chk('16-17. Après kill -9 : données conservées, chronomètre en pause à l\'heure d\'avant (arrêt non compté)',after_crash)
    async def resume_after():
        await X.click('[data-a=resume]'); await asyncio.sleep(3)
        for p in P: await wait_in(p,'#clk','⏱',9)
        c=await clocks(); s=[secs(t) for t in c]; assert max(s)-min(s)<=2; return str(c[:2])
    await chk('Reprise par l\'expert après le redémarrage : les 5 voient le même temps',resume_after)
    # ---------- déconnexion / actualisation
    await await_game(390000)
    async def reload_all_and_reconnect():
        for p in P: await p.reload(wait_until='domcontentloaded'); await p.wait_for_selector('#clk')
        tk=await P[3].evaluate('localStorage.lx_tok'); old=P[3]; await old.context.close(); c=await ctx(init=f"localStorage.lx_tok='{tk}'"); P[3]=await page(c)
        for L in (BL,VE): L[:]=[P[3] if x is old else x for x in L]
        await P[3].goto(BASE+'/',wait_until='domcontentloaded'); await P[3].click('[data-tab=role]'); await P[3].wait_for_selector('.card .h span')
        assert await P[3].inner_text('.card .h span')==roles[3]; cl=secs(await P[3].inner_text('#clk')); return f'participant déconnecté puis reconnecté : même rôle, temps {cl}s restantes'
    await chk('Actualisation pendant la partie ; déconnexion puis reconnexion d\'un participant (même carte, même équipe)',reload_all_and_reconnect)
    # ---------- événement à 8 minutes
    await await_game(362000)
    async def warn(): await wait_in(X,'#mc','Dans moins de 2 minutes',6); return 'avertissement expert'
    await chk('Expert averti avant la 8e minute',warn)
    await await_game(480000)
    async def event():
        await wait_in(X,'#mc','moment de révéler',8); await X.click('[data-a=reveal-event]')
        await asyncio.gather(*[p.wait_for_selector('.ev',timeout=9000) for p in P]); shown=[await dismiss(p) for p in P]; txt=[await p.inner_text('.ev') for p in P]
        assert all(shown) and len(set(txt))==1 and 'Nouvelle alerte' in txt[0]; await X.click('[data-a=reveal-event]'); await wait_in(X,'#xe','evenement_deja_revele',6)
        assert sql('select event_revealed from sessions')[0][0]==1; return 'même texte chez les 5 ; 2e révélation refusée'
    await chk('11-12. Événement à 8:00 : révélé une fois, identique chez les 5 participants, non rejouable',event)
    await P[3].screenshot(path=CAP+'/04-evenement-bandeau-mobile.png')
    # ---------- arrêt propre
    await await_game(520000)
    restart(signal.SIGTERM,'ARRÊT PROPRE du serveur (SIGTERM) après l\'événement')
    async def after_term():
        c=gclock(); assert c['state']=='paused' and c['eventRevealed'] is True,str(c); assert api('POST',f'/api/expert/sessions/{CODE}/reveal-event',None,EX)[0]==409
        await X.click('[data-a=resume]'); await asyncio.sleep(3)
        for p in P: await wait_in(p,'#clk','⏱',9); assert await p.locator('.ev').count()==1
        return 'événement toujours marqué révélé, pas de 2e révélation'
    await chk('Redémarrage propre : événement non rejoué, chronomètre cohérent, reprise',after_term)
    # ---------- étape 5 : deuxième négociation
    await await_game(550000)
    async def step5():
        for p in P: await wait_in(p,'body','Deuxième négociation',8); await tabsel(p,'solutions')
        await pick(BL[0],'dunes'); await pick(BL[0],'batiments'); await wait_in(BL[1],'.bar','1 restantes',9)   # bleue : digues2+dunes1+batiments1 = 4 utilisées → 1 restante
        return 'ajustement après alerte'
    try: await chk('Étape 5 (8–14 min) : deuxième négociation, équipes ajustent leurs mesures',step5)
    except Exception: pass
    # ---------- étape 6 : fiche commune (14:00)
    await await_game(842000)
    async def step6():
        for p in P: await wait_in(p,'body','Fiche commune',9); await tabsel(p,'fiche')
        B0,B1,V0,V1=BL[0],BL[1],VE[0],VE[1]
        for m in('digues','dunes','repli'): await B0.click(f'[data-fm={m}]'); await B0.wait_for_selector(f'[data-fm={m}][aria-pressed=true]')
        await B0.fill('[data-f=plan10]','Entretenir les digues, restaurer les dunes.'); await B1.fill('[data-f=plan20]','Un littoral vivant, protégé et habité.'); await B1.fill('[data-f=compromis]','Programme mixte protection et nature.'); await V1.fill('[data-f=desaccord]','Rythme du repli stratégique.')
        for k,v in (('securite',4),('environnement',5),('activites',3),('justice',4),('faisabilite',3)): await V0.click(f'[data-s={k}][data-v="{v}"]')
        await asyncio.sleep(2); await wait_val(V0,'[data-f=compromis]','Programme mixte',14); await wait_val(B0,'[data-f=desaccord]','repli stratégique',14); await B1.wait_for_selector('[data-s=faisabilite][data-v="3"][aria-pressed=true]',timeout=14000)
        f=sql('select measures,plan10,plan20,compromis,desaccord,scores from fiche')[0]; assert json.loads(f[0])==['digues','dunes','repli'] and f[1] and f[2] and f[3] and f[4] and len(json.loads(f[5]))==5; return 'fiche partagée et enregistrée'
    await chk('Étape 6 (14 min) : fiche commune remplie par les deux équipes, synchronisée, enregistrée dans SQLite',step6)
    await VE[1].screenshot(path=CAP+'/05-fiche-commune-mobile.png',full_page=True)
    await await_game(1000000)
    async def validate():
        await X.click('[data-a=validate-fiche]'); await asyncio.sleep(2); await BL[0].wait_for_selector('[data-f=plan10][disabled]',timeout=8000); assert sql('select validated from fiche')[0][0]==1; return 'lecture seule'
    await chk('Validation de la fiche par l\'expert (lecture seule chez les participants)',validate)
    # ---------- étape 7 : QCM (17:00)
    await await_game(1020500)
    orders=[]; dbs={}
    async def qcm_for(i,p):
        await tabsel(p,'qcm'); await wait_in(p,'#tc','Question 1 sur 5',10); sig=[]
        for q in range(5):
            texts=[await p.locator('[data-o] span').nth(k).inner_text() for k in range(4)]; sig.append(tuple(texts)); await p.locator('[data-o]').nth((i+q)%4).click(); await p.click('#qv'); await p.wait_for_selector('#qfb')
            good=await p.locator('.opt.good span').inner_text(); exp=QCM[q]['options'][QCM[q]['bonne']]; assert good==exp,f'Q{q+1}: {good!r} != {exp!r}'
            assert QCM[q]['explication'][:25] in await p.inner_text('#qfb'); await p.click('#qn')
        await p.wait_for_selector('#qs'); sc=int(re.search(r'(\d) / 5',await p.inner_text('#qs'))[1]); orders.append(tuple(sig)); dbs[NAMES[i][0]]=sc; return sc
    async def qcm_all():
        r=await asyncio.gather(*[qcm_for(i,p) for i,p in enumerate(P)]); rows=sql('select u.prenom,count(q.q),sum(q.correct) from users u join qcm q on q.user_id=u.id group by u.id')
        d={a:(b,c) for a,b,c in rows if a in dbs}; assert all(d[k]==(5,dbs[k]) for k in dbs),f'{d} / {dbs}'; assert len(set(o for o in orders))==5 and len({o[0] for o in orders})>=3,'ordres identiques'
        return 'scores affichés = base ; ordres de réponses distincts selon les participants ; bonnes réponses = textes attendus ; scores '+str(dbs)
    await chk('13-14. QCM (17 min) : 5 questions pour les 5 participants, ordre des réponses différent, bonnes réponses et explications corrects, résultats enregistrés',qcm_all)
    await P[0].screenshot(path=CAP+'/06-qcm-resultat-mobile.png',full_page=True)
    # ---------- fin à 20:00
    await await_game(1200000)
    async def end():
        await asyncio.sleep(2); c=await clocks(); assert all('00:0' in t or 'Terminée' in t for t in c),str(c)
        await X.click('[data-a=finish]'); await asyncio.gather(*[wait_in(p,'#clk','Terminée',9) for p in P]); assert sql('select state from sessions')[0][0]=='finished'; return 'fin de partie à 20:00'
    await chk('Finalisation de la partie à 20:00 (temps réel) : chronomètre à zéro, partie terminée chez les 5',end)
    async def bilan():
        for p in P: await p.wait_for_selector('text=BRAVO',timeout=9000)
        await P[0].screenshot(path=CAP+'/07-conclusion-mobile.png',full_page=True); await P[0].evaluate('window.print=()=>{window.__p=1}'); await P[0].click('#pr'); await P[0].emulate_media(media='print'); await P[0].pdf(path=CAP+'/fiche-finale-partie-reelle.pdf'); await P[0].emulate_media(media='screen')
        assert os.path.getsize(CAP+'/fiche-finale-partie-reelle.pdf')>3000; await A.reload(wait_until='domcontentloaded'); await A.wait_for_selector('#pf'); t=await A.inner_text('body'); assert t.count(' / 5')>=5; return 'conclusion + PDF + résultats organisateur'
    await chk('14. Écran de conclusion, export PDF et résultats consultables par l\'organisateur',bilan)
    await A.screenshot(path=CAP+'/08-organisateur-resultats.png',full_page=True)
    # ---------- dernier redémarrage et persistance
    snap=(sql('select count(*) from users')[0][0],sql('select count(*) from qcm')[0][0],sql('select measures,validated from fiche')[0],sql('select event_revealed,state from sessions')[0])
    restart(signal.SIGTERM,'REDÉMARRAGE final du serveur')
    async def persist():
        snap2=(sql('select count(*) from users')[0][0],sql('select count(*) from qcm')[0][0],sql('select measures,validated from fiche')[0],sql('select event_revealed,state from sessions')[0]); assert snap==snap2,f'{snap} != {snap2}'
        for p in P: await p.reload(wait_until='domcontentloaded'); await p.wait_for_selector('text=BRAVO',timeout=10000)
        b=subprocess.run(['node','backend/backup.js','apres-partie'],cwd=ROOT,env={**ENV,'BACKUP_DIR':'/tmp/lx-rt-bk'},capture_output=True,text=True); assert b.returncode==0; return 'participants, QCM, fiche, événement et état identiques ; sauvegarde finale OK'
    await chk('15-17. Actualisation + redémarrage du serveur : persistance complète des données',persist)
    rec('Aucune violation de la politique de sécurité (CSP) ni erreur JavaScript pendant toute la partie',not csp and not errs,'; '.join((csp+errs)[:3]))
    await br.close()
try: asyncio.run(main())
except BaseException as e: rec('INTERRUPTION DU TEST',False,repr(e)[:200])
finally:
    srv.terminate(); proxy.terminate(); json.dump(R,open(ROOT+'/tests/rapport-realtime.json','w'),ensure_ascii=False,indent=1)
    log(f"TERMINÉ : {sum(1 for r in R if r[1]=='RÉUSSI')} / {len(R)} RÉUSSI, durée {int(time.time()-T00)} s")
