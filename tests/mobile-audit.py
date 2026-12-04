# Audit mobile 390 × 844 de TOUS les écrans (participant, événement, expert, organisateur) : débordements, cibles tactiles, petits textes.
import asyncio, glob, json, os, re, subprocess, sys, time, urllib.request
from playwright.async_api import async_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DB='/tmp/lx-mob.db'; [os.remove(f) for f in glob.glob(DB+'*')]; CAP=R+'/tests/captures/mobile'; os.makedirs(CAP,exist_ok=True)
AP,EP='Mobile-Admin-2026','Mobile-Expert-2026'
env={**os.environ,'PORT':'3086','DB_FILE':DB,'ADMIN_PIN':AP,'EXPERT_PIN':EP}; env.pop('CLOCK_SPEED',None)
srv=subprocess.Popen(['node','backend/server.js'],cwd=R,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.3)
def api(m,p,b=None,h={}):
    r=urllib.request.Request('http://127.0.0.1:3086'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'content-type':'application/json',**h}); return json.load(urllib.request.urlopen(r))
AD={'x-admin-pin':AP}; code=api('POST','/api/admin/sessions',None,AD)['code']; U=[api('POST','/api/join',{'code':code,'prenom':n,'nom':'Mobile'}) for n in ['Alexandrine','Bo','Camille','Dominique','Emmanuelle']]
for i,u in enumerate(U): pass
us=api('GET',f'/api/admin/sessions/{code}',None,AD)['participants']
for i,u in enumerate(us): api('PUT',f'/api/admin/users/{u["id"]}/team',{'team':'bleue' if i<3 else 'verte'},AD)
api('POST',f'/api/admin/sessions/{code}/start',None,AD)
JS="""()=>{const W=innerWidth,out={ov:document.documentElement.scrollWidth-W,wide:[],small:[],tiny:[],sc:[]};
const inScroll=e=>{for(let p=e.parentElement;p;p=p.parentElement){const o=getComputedStyle(p).overflowX;if((o==='auto'||o==='scroll')&&p.scrollWidth>p.clientWidth+1)return p;}return null};
document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect(),cs=getComputedStyle(e);if(!r.width||cs.visibility==='hidden'||cs.display==='none')return;
 const sp=inScroll(e);if(sp){if(!out.sc.includes(sp.id||sp.className))out.sc.push(sp.id||sp.className||sp.tagName);return;}
 if(r.right>W+0.5||r.left<-0.5)out.wide.push((e.id||e.className||e.tagName).toString().slice(0,30)+':'+Math.round(r.right));
 if(/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(e.tagName)&&e.type!=='hidden'&&(r.height<43||r.width<43)&&cs.position!=='absolute')out.small.push((e.textContent||e.id||e.tagName).trim().slice(0,22)+' '+Math.round(r.width)+'x'+Math.round(r.height));
 if(e.childNodes.length&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(cs.fontSize)<11.5)out.tiny.push((e.textContent||'').trim().slice(0,20)+' '+cs.fontSize);});
return out;}"""
issues=[]
def rep(name,o):
    bad=[]
    if o['ov']>0: bad.append(f"débordement de page {o['ov']}px")
    if o['wide']: bad.append('éléments hors écran: '+', '.join(o['wide'][:4]))
    if o['sc']: bad.append('défilement horizontal interne: '+', '.join(map(str,o['sc'][:3])))
    if o['small']: bad.append('cibles < 44 px: '+', '.join(o['small'][:5]))
    if o['tiny']: bad.append('texte < 11,5 px: '+', '.join(o['tiny'][:3]))
    print(('OK     ' if not bad else 'À CORR.')+' '+name+(' — '+' | '.join(bad) if bad else ''),flush=True); issues.append((name,bad))
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(); c=await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2); await c.route(re.compile(r'https://fonts\..*'),lambda r:r.abort())
        await c.add_init_script(f"localStorage.lx_tok='{U[0]['token']}'"); pg=await c.new_page(); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
        # inscription (nouveau contexte sans jeton)
        c0=await b.new_context(viewport={'width':390,'height':844},is_mobile=True); q=await c0.new_page(); await q.goto('http://127.0.0.1:3086/',wait_until='domcontentloaded'); await q.wait_for_selector('#f'); rep('Inscription',await q.evaluate(JS)); await q.screenshot(path=CAP+'/01-inscription.png'); await c0.close()
        await pg.goto('http://127.0.0.1:3086/',wait_until='domcontentloaded'); await pg.wait_for_selector('.tabs')
        for tab in ['role','scenario','equipes','solutions','fiche','qcm','bilan']:
            await pg.click(f'[data-tab={tab}]'); await pg.wait_for_timeout(700); rep('Onglet '+tab,await pg.evaluate(JS)); await pg.screenshot(path=f'{CAP}/02-{tab}.png',full_page=True)
        # événement
        api('POST',f'/api/expert/sessions/{code}/reveal-event',None,{'x-expert-pin':EP}); await pg.wait_for_selector('#ovx',state='visible',timeout=8000); rep('Alerte événement (plein écran)',await pg.evaluate(JS)); await pg.screenshot(path=CAP+'/03-evenement.png'); await pg.click('#ovx')
        # expert
        await pg.click('#xb'); await pg.fill('#xc',code); await pg.fill('#xp2',EP); await pg.click('text=ENTRER'); await pg.wait_for_selector('text=participant(s)'); rep('Espace expert (fenêtre)',await pg.evaluate(JS)); await pg.screenshot(path=CAP+'/04-expert.png'); await pg.click('#xx')
        # QCM ouvert + bilan terminé
        for _ in range(5): api('POST',f'/api/admin/sessions/{code}/next',None,AD)
        await pg.click('[data-tab=qcm]'); await pg.wait_for_selector('[data-o]'); rep('QCM (question)',await pg.evaluate(JS)); await pg.screenshot(path=CAP+'/05-qcm.png',full_page=True)
        # organisateur
        a=await b.new_context(viewport={'width':390,'height':844},is_mobile=True); await a.add_init_script(f"sessionStorage.lx_pin='{AP}';sessionStorage.lx_code='{code}'"); ap=await a.new_page(); await ap.goto('http://127.0.0.1:3086/admin.html',wait_until='domcontentloaded'); await ap.wait_for_selector('table'); rep('Organisateur',await ap.evaluate(JS)); await ap.screenshot(path=CAP+'/06-organisateur.png',full_page=True)
        await b.close()
asyncio.run(main()); srv.terminate(); n=sum(1 for _,b in issues if b); print(f'\n{len(issues)-n} écrans conformes, {n} à corriger'); json.dump(issues,open(R+'/tests/mobile-audit.json','w'),ensure_ascii=False,indent=1); sys.exit(0 if n==0 else 1)
