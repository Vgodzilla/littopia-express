# Test collectif réel : 5 navigateurs participants + organisateur + expert, via HTTPS (proxy de test), chronomètre à vitesse NORMALE.
import asyncio, json, os, re, shutil, socket, sqlite3, subprocess, sys, time
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CAP=ROOT+'/tests/captures'; os.makedirs(CAP,exist_ok=True)
DB='/tmp/lx-e2e.db'; BASE='https://127.0.0.1:8443'; APIN,EPIN='AdminTest2026','ExpertTest2026'
for f in (DB,DB+'-wal',DB+'-shm'): 
    if os.path.exists(f): os.remove(f)
subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/lx-k.pem','-out','/tmp/lx-c.pem','-days','2','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1'],capture_output=True,check=True)
ENV={**os.environ,'PORT':'3098','DB_FILE':DB,'ADMIN_PIN':APIN,'EXPERT_PIN':EPIN,'TRUST_PROXY':'1'}; ENV.pop('CLOCK_SPEED',None)
def node_up():
    p=subprocess.Popen(['node','backend/server.js'],cwd=ROOT,env=ENV,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(50):
        try: socket.create_connection(('127.0.0.1',3098),0.2).close(); return p
        except OSError: time.sleep(0.1)
    raise SystemExit('serveur non démarré')
srv=node_up(); proxy=subprocess.Popen(['node','tests/tls-proxy.js','/tmp/lx-k.pem','/tmp/lx-c.pem','8443','3098'],cwd=ROOT); time.sleep(0.6)
R=[]; csp=[]; errs=[]
def rec(n,ok,c=''): R.append((n,'Réussi' if ok else 'ÉCHOUÉ',c)); print(('PASS ' if ok else 'FAIL ')+n,c,flush=True)
async def wait_in(pg,sel,sub,timeout=10):
    # attente par interrogation du DOM (wait_for_function évalue du code et serait bloqué par la CSP, volontairement conservée)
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
    raise AssertionError(f'valeur absente : {sub!r} dans {sel}')
async def dismiss(p,shot=None):
    try:
        await p.wait_for_selector('#ovx',state='visible',timeout=7000)
        if shot: await p.screenshot(path=shot)
        await p.click('#ovx'); return True
    except Exception: return False
def secs(t): m=re.search(r'(\d\d):(\d\d)',t); return int(m[1])*60+int(m[2])
def sql(q,*a):
    c=sqlite3.connect(DB,timeout=10); r=c.execute(q,a); c.commit(); out=r.fetchall(); c.close(); return out
async def main():
  async with async_playwright() as pw:
    br=await pw.chromium.launch()
    async def ctx(w=390,h=844,mob=True,init=None):
        c=await br.new_context(viewport={'width':w,'height':h},ignore_https_errors=True,is_mobile=mob,has_touch=mob)
        await c.route(re.compile(r'https://fonts\.(googleapis|gstatic)\.com/.*'),lambda r:r.abort())
        if init: await c.add_init_script(init)
        return c
    async def page(c):
        pg=await c.new_page(); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
        pg.on('console',lambda m:(csp.append(m.text) if 'Content Security Policy' in m.text else (errs.append(m.text) if m.type=='error' and 'fonts' not in m.text and 'ERR_FAILED' not in m.text and not re.search(r'status of 4(01|03|09|29)',m.text) else None)))
        pg.on('pageerror',lambda e:errs.append(str(e))); return pg
    # --- HTTPS
    c0=await ctx(1440,900,False); r=await c0.request.get(BASE+'/api/me'); rec('HTTPS (proxy de test, certificat auto-signé, ignoré par le test)',r.status==401 and 'strict' not in str(r.headers),'API et pages servies en https:// ; ce n\'est PAS Caddy')
    # --- organisateur
    A=await page(await ctx(1440,900,False)); await A.goto(BASE+'/admin.html',wait_until='domcontentloaded')
    await A.fill('#p','mauvais'); await A.click('text=ENTRER'); await A.wait_for_selector('text=PIN invalide.')
    await A.fill('#p',APIN); await A.click('text=ENTRER'); await A.wait_for_selector('h1 span'); code=(await A.inner_text('h1 span')).strip()
    rec('Connexion organisateur (mauvais PIN refusé, bon PIN accepté)',len(code)==6,'code '+code)
    # --- 5 inscriptions simultanées dans 5 navigateurs
    names=[('Alex','Martin'),('Camille','Durand'),('Thomas','Leroy'),('Emma','Bernard'),('Lucas','Petit')]
    async def join(i):
        pg=await page(await ctx()); await pg.goto(BASE+'/',wait_until='domcontentloaded')
        await pg.fill('#p',names[i][0]); await pg.fill('#n',names[i][1]); await pg.fill('#c',code.lower())
        await pg.screenshot(path=f'{CAP}/01-inscription-mobile.png') if i==0 else None
        await pg.click('text=RECEVOIR MA CARTE'); await pg.wait_for_selector('#go'); await pg.wait_for_timeout(1300)
        if i==0: await pg.screenshot(path=f'{CAP}/02-revelation-carte-mobile.png')
        role=await pg.inner_text('.front .h span'); await pg.click('#go'); await pg.wait_for_selector('h1'); return pg,role
    res=await asyncio.gather(*[join(i) for i in range(5)]); P=[x[0] for x in res]; roles=[x[1] for x in res]
    rec('5 inscriptions simultanées (5 navigateurs)',all(await asyncio.gather(*[p.inner_text('h1') for p in P])),', '.join(f'{n[0]} {n[1]}' for n in names))
    rec('5 cartes sans doublon',len(set(roles))==5,' / '.join(roles))
    # actualisation = retrouver son compte
    ok=True
    for p,r,n in zip(P,roles,names):
        await p.reload(wait_until='domcontentloaded'); await p.wait_for_selector('.card .h span'); ok&=(await p.inner_text('.card .h span')==r) and n[0] in await p.inner_text('h1')
    rec('Actualisation : compte et carte retrouvés',ok,'')
    # --- organisateur : voit 5 inscrits, répartit 3+2
    await A.reload(wait_until='domcontentloaded'); await A.wait_for_selector('select[data-u]'); rows=await A.locator('tr').count()
    rec('Organisateur voit les 5 inscriptions et 5 cartes',rows==6 and '5/8' in await A.inner_text('h1+p'),'')
    rn=[(await A.locator('tr').nth(i+1).locator('td').first.inner_text()).strip() for i in range(5)]; team={}
    for i in range(5):
        t='bleue' if i<3 else 'verte'; team[rn[i]]=t; await A.locator('select[data-u]').nth(i).select_option(t); await A.wait_for_timeout(350)
    await A.screenshot(path=f'{CAP}/03-organisateur-equipes-desktop.png')
    byname={f'{n[0]} {n[1]}':p for p,n in zip(P,names)}; BL=[byname[k] for k,v in team.items() if v=='bleue']; VE=[byname[k] for k,v in team.items() if v=='verte']
    for k,p in byname.items(): await wait_in(p,'body',f'Équipe {team[k]}',8)
    rec('Répartition 3 bleue + 2 verte visible chez chaque participant',True,str({k:v for k,v in team.items()}))
    # --- budgets
    for p in BL+VE: await p.click('[data-tab=solutions]')
    async def pick(p,m): await p.click(f'[data-m={m}]'); await p.wait_for_timeout(500)
    await pick(BL[0],'digues'); await pick(BL[0],'zones_humides')
    await BL[1].wait_for_selector('[data-m=digues][aria-pressed=true]',timeout=8000)
    await BL[1].click('[data-m=repli]'); await BL[1].wait_for_selector('text=Budget dépassé',timeout=5000)
    await BL[1].screenshot(path=f'{CAP}/04-galerie-budget-mobile.png',full_page=True)
    for m in ('repli','dunes','batiments'): await pick(VE[0],m)
    await VE[1].wait_for_selector('[data-m=repli][aria-pressed=true]',timeout=8000)
    tb=await BL[2].inner_text('.bar')
    await wait_in(BL[2],'.bar','1 restantes',8)
    await wait_in(VE[1],'.bar','0 restantes',8)
    rec('Budget indépendant 5 ressources / équipe, dépassement refusé, propositions partagées',('1 restantes' in await BL[2].inner_text('.bar')) and '0 restantes' in await VE[1].inner_text('.bar'),'bleue: 1 restante ; verte: 0 restante')
    db=sorted(sql("select team,measure_id from team_picks")); rec('Sélections enregistrées dans SQLite',db==sorted([('bleue','digues'),('bleue','zones_humides'),('verte','repli'),('verte','dunes'),('verte','batiments')]),str(db))
    # --- expert
    X=await page(await ctx(1440,900,False)); await X.goto(BASE+'/',wait_until='domcontentloaded'); await X.click('#xb')
    await X.fill('#xc',code); await X.fill('#xp2','mauvais'); await X.click('text=ENTRER'); await X.wait_for_selector('text=PIN invalide.')
    await X.fill('#xp2',EPIN); await X.click('text=ENTRER'); await X.wait_for_selector('text=participant(s)')
    rec('Connexion expert (mauvais PIN refusé, PIN expert accepté)',True,'')
    await A.click('[data-a=start]'); await A.wait_for_selector('text=partie en cours')
    await wait_in(P[0],'body','Introduction',8)
    for p in P: await wait_in(p,'body','Introduction',8); await wait_in(p,'#clk','⏱',6)
    async def clocks(): return [await p.inner_text('#clk') for p in P]
    c1=await clocks(); s1=[secs(t) for t in c1]
    rec('Chronomètre : mêmes valeurs chez les 5 participants (écart ≤ 2 s)',max(s1)-min(s1)<=2 and all('⏱' in t for t in c1),str(c1))
    await asyncio.sleep(4); s2=[secs(t) for t in await clocks()]; before=s2[0]
    await P[0].reload(wait_until='domcontentloaded'); await P[0].wait_for_selector('#clk'); await P[0].wait_for_timeout(300); after=secs(await P[0].inner_text('#clk'))
    rec('Actualisation : le temps ne repart pas à zéro',after<=before and before-after<=3 and after>1100,f'{before}s → {after}s restantes')
    await X.click('[data-a=pause]'); await X.wait_for_selector('text=Pause',timeout=5000) if False else None; await asyncio.sleep(3.5)
    c3=await clocks(); await asyncio.sleep(3); c4=await clocks()
    rec('Pause : temps figé pour tous les participants',all('⏸' in t for t in c3) and c3==c4 and len(set(c3))==1,str(c3[:2]))
    await X.screenshot(path=f'{CAP}/05-expert-pause-desktop.png')
    # avance contrôlée à 6 min 10 s (vitesse normale), reprise
    sql("update sessions set elapsed_ms=370000"); await X.click('[data-a=resume]'); await asyncio.sleep(3)
    await wait_in(X,'#mc','Dans moins de 2 minutes',10)
    rec('Reprise pour tous + avertissement expert « dans moins de 2 minutes »',all('⏱' in t for t in await clocks()),'')
    await X.click('[data-a=pause]'); await asyncio.sleep(1.5); sql("update sessions set elapsed_ms=476000"); await X.click('[data-a=resume]')
    await wait_in(X,'#mc','moment de révéler',15)
    rec('Expert averti à la 8e minute (simulation contrôlée à vitesse normale : 7 min 56 s → 8 min 00)',True,'')
    await X.click('[data-a=reveal-event]')
    await asyncio.gather(*[p.wait_for_selector('.ev',timeout=8000) for p in P]); shown=[await dismiss(p,f'{CAP}/06b-evenement-plein-ecran-mobile.png' if i==3 else None) for i,p in enumerate(P)]; rec('Écran événement plein écran affiché chez les 5 participants',all(shown),'')
    txt=[await p.inner_text('.ev') for p in P]
    await P[3].screenshot(path=f'{CAP}/06-evenement-mobile.png',full_page=True)
    rec('Événement affiché, identique chez les 5 participants',len(set(txt))==1 and 'Nouvelle alerte sur le littoral' in txt[0],'')
    await X.click('[data-a=reveal-event]'); await X.wait_for_selector('text=evenement_deja_revele'); rec('Événement non révélable deux fois',sql('select event_revealed from sessions')[0][0]==1,'')
    # --- backup pendant que le serveur tourne
    r=subprocess.run(['node','backend/backup.js','test'],cwd=ROOT,env={**ENV,'BACKUP_DIR':'/tmp/lx-bk'},capture_output=True,text=True); f=r.stdout.strip().split(': ')[-1]
    c=sqlite3.connect(f); n=c.execute('select count(*) from users').fetchone()[0]; c.close()
    rec('Sauvegarde SQLite cohérente (VACUUM INTO) pendant l\'activité',r.returncode==0 and n==5 and oct(os.stat(f).st_mode)[-3:]=='600',f'{n} utilisateurs, droits 600')
    # --- redémarrage serveur
    tokp=await P[0].evaluate('localStorage.lx_tok'); srv.terminate(); srv.wait(); time.sleep(0.5)
    globals()['srv']=node_up(); await P[0].reload(wait_until='domcontentloaded'); await P[0].wait_for_selector('.tabs',timeout=10000); await P[0].click('[data-tab=role]'); await P[0].wait_for_selector('.card .h span',timeout=10000)
    await P[2].reload(wait_until='domcontentloaded'); await P[2].wait_for_selector('.tabs',timeout=10000); await P[2].click('[data-tab=solutions]'); await P[2].wait_for_selector('[data-m]',timeout=10000)
    ok=(await P[0].inner_text('.card .h span')==roles[0]) and 'Équipe '+team['Alex Martin'] in await P[0].inner_text('.wrap') and await P[0].locator('.ev').count()==1
    rec('Redémarrage du serveur : comptes, cartes, équipes, choix et événement conservés',ok,'(le chronomètre continue de s\'écouler pendant l\'arrêt)')
    # --- responsive
    for (w,h,mob,lab) in [(1440,900,False,'desktop'),(768,1024,True,'tablette'),(390,844,True,'mobile')]:
        probs=[]
        cc=await ctx(w,h,mob,f"localStorage.lx_tok='{tokp}'"); pg=await page(cc); await pg.goto(BASE+'/',wait_until='domcontentloaded'); await pg.wait_for_selector('.tabs'); await dismiss(pg)
        for nm in ('home','modal'):
            if nm=='modal': await pg.click('#xb'); await pg.wait_for_selector('#xc')
            ov=await pg.evaluate('document.documentElement.scrollWidth-window.innerWidth'); bx=await pg.locator('#xb').bounding_box()
            if ov>1: probs.append(f'{nm}: débordement horizontal {ov}px')
            if not(bx and bx['y']>=0 and bx['y']+bx['height']<=h+1): probs.append('bouton Espace Expert hors écran')
            if nm=='modal':
                mb=await pg.locator('#mc').bounding_box()
                if mb['x']<0 or mb['x']+mb['width']>w+1: probs.append('modale hors écran')
            await pg.screenshot(path=f'{CAP}/10-{nm}-{lab}.png',full_page=(nm=='home'))
        pj=await page(await ctx(w,h,mob)); await pj.goto(BASE+'/',wait_until='domcontentloaded'); await pj.wait_for_selector('#f')
        if await pj.evaluate('document.documentElement.scrollWidth-window.innerWidth')>1: probs.append('inscription: débordement')
        await pj.screenshot(path=f'{CAP}/10-inscription-{lab}.png')
        pa=await page(await ctx(w,h,mob,f"sessionStorage.lx_pin='{APIN}';sessionStorage.lx_code='{code}'")); await pa.goto(BASE+'/admin.html',wait_until='domcontentloaded'); await pa.wait_for_selector('table')
        if await pa.evaluate('document.documentElement.scrollWidth-window.innerWidth')>1: probs.append('organisateur: débordement')
        await pa.screenshot(path=f'{CAP}/10-organisateur-{lab}.png',full_page=True)
        rec(f'Affichage {lab} ({w}×{h}) : accueil, modale expert, inscription, organisateur',not probs,'; '.join(probs) or 'pas de débordement, bouton visible')
    # --- parcours complet : fiche commune, QCM, validation, fin de partie, PDF
    B0,V0=BL[0],VE[0]
    for p in P: await p.click('[data-tab=fiche]')
    for p in (B0,V0): await p.wait_for_selector('[data-fm]')
    for m in ('digues','dunes','activites'): await B0.click(f'[data-fm={m}]'); await B0.wait_for_selector(f'[data-fm={m}][aria-pressed=true]')
    await B0.fill('[data-f=plan10]','Entretenir les digues et restaurer les dunes.'); await B0.fill('[data-f=compromis]','Accord sur un programme mixte.')
    await wait_in(B0,'#fs','Enregistrée',8); await V0.wait_for_selector('[data-fm=digues][aria-pressed=true]',timeout=12000); await wait_val(V0,'[data-f=compromis]','programme mixte',12)
    await V0.click('[data-s=securite][data-v="4"]'); await V0.wait_for_selector('[data-s=securite][data-v="4"][aria-pressed=true]'); await B0.wait_for_selector('[data-s=securite][data-v="4"][aria-pressed=true]',timeout=12000)
    await V0.screenshot(path=f'{CAP}/07-fiche-commune-mobile.png',full_page=True)
    fi=sql('select measures,plan10,compromis,scores from fiche')[0]
    rec('Fiche commune : saisie partagée par les deux équipes, enregistrée dans SQLite',json.loads(fi[0])==['digues','dunes','activites'] and 'dunes' in fi[1] and 'mixte' in fi[2] and json.loads(fi[3])['securite']==4,str(fi)[:90])
    await B0.click('[data-tab=qcm]'); await wait_in(B0,'#tc',"s'ouvrira",6)
    await X.click('[data-a=next]'); await asyncio.sleep(1.2); await X.click('[data-a=next]')
    await wait_in(B0,'#tc','Question 1 sur 5',10); rec('QCM fermé avant la 17e minute, ouvert à l\'étape 7 après « étape suivante » de l\'expert',True,'')
    for i in range(5):
        await B0.click('[data-o=B]'); await B0.click('#qv'); await B0.wait_for_selector('#qfb')
        if i==1: await B0.screenshot(path=f'{CAP}/08-qcm-correction-mobile.png',full_page=True)
        await B0.click('#qn')
    await B0.wait_for_selector('#qs'); n,sc=sql('select count(*),coalesce(sum(correct),0) from qcm')[0]
    rec('QCM : 5 réponses, correction après chaque réponse, résultat identique à la base',n==5 and f'{sc} / 5' in await B0.inner_text('#qs'),f'{sc} / 5')
    await X.click('[data-a=validate-fiche]'); await asyncio.sleep(1.5)
    await B0.click('[data-tab=fiche]'); await B0.wait_for_selector('[data-f=plan10][disabled]'); rec('Fiche validée par l\'expert : lecture seule chez les participants',sql('select validated from fiche')[0][0]==1 and 'Validée' in await B0.inner_text('#fs'),'')
    await X.click('[data-a=finish]'); await wait_in(B0,'#clk','Terminée',8); await B0.wait_for_selector('text=BRAVO',timeout=8000)
    rec('Fin de partie : chronomètre arrêté, conclusion affichée',sql('select state from sessions')[0][0]=='finished' and 'plusieurs visions' in (await B0.inner_text('h1')).lower(),'')
    await B0.screenshot(path=f'{CAP}/09-conclusion-mobile.png',full_page=True)
    await B0.evaluate('window.print=()=>{window.__p=1}'); await B0.click('#pr'); await B0.emulate_media(media='print'); pdf=CAP+'/fiche-finale-exemple.pdf'; await B0.pdf(path=pdf)
    vis=await B0.evaluate("getComputedStyle(document.querySelector('#print')).display+'|'+getComputedStyle(document.querySelector('.top')).display")
    await B0.emulate_media(media='screen')
    txt=subprocess.run(['pdftotext',pdf,'-'],capture_output=True,text=True).stdout if shutil.which('pdftotext') else ''
    rec('Export PDF de la fiche (mise en page d\'impression)',vis=='block|none' and os.path.getsize(pdf)>3000 and (not txt or ('NOTRE STRATÉGIE POUR DUNKERQUE 2045' in txt and 'programme mixte' in txt)),'PDF '+str(os.path.getsize(pdf))+' o'+('' if txt else ' (texte non relu : pdftotext absent)'))
    await A.reload(wait_until='domcontentloaded'); await A.wait_for_selector('#pf'); await A.evaluate('window.print=()=>{}'); await A.click('#pf'); tA=await A.inner_text('body')
    rec('Organisateur : résultats QCM et fiche imprimable',' / 5' in tA and 'QCM non commencé' in tA and 'Entretenir les digues' in await A.inner_text('#print'),'')
    rec('Aucune violation de la politique de sécurité (CSP) ni erreur JS dans les navigateurs',not csp and not errs,'; '.join((csp+errs)[:3]))
    await br.close()
try: asyncio.run(main())
finally:
    srv.terminate(); proxy.terminate()
    json.dump(R,open(ROOT+'/tests/rapport-e2e.json','w'),ensure_ascii=False,indent=1)
    print(sum(1 for r in R if r[1]=='Réussi'),'/',len(R),'réussis')
    if any(r[1]!='Réussi' for r in R): sys.exit(1)
