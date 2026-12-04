# Perte de connexion / réponse 502 du proxy : message visible, aucune erreur JavaScript, reprise automatique, l'organisateur n'est pas déconnecté.
import asyncio, glob, json, os, re, subprocess, sys, time, urllib.request
from playwright.async_api import async_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DB='/tmp/lx-off.db'; [os.remove(f) for f in glob.glob(DB+'*')]
env={**os.environ,'PORT':'3090','DB_FILE':DB,'ADMIN_PIN':'Offline-Admin-1','EXPERT_PIN':'Offline-Expert-1'}; env.pop('CLOCK_SPEED',None)
srv=subprocess.Popen(['node','backend/server.js'],cwd=R,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.3)
def api(m,p,b=None,h={}):
    r=urllib.request.Request('http://127.0.0.1:3090'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'content-type':'application/json',**h}); return json.load(urllib.request.urlopen(r))
code=api('POST','/api/admin/sessions',None,{'x-admin-pin':'Offline-Admin-1'})['code']; tk=api('POST','/api/join',{'code':code,'prenom':'Test','nom':'Hors-ligne'})['token']
out=[]
def rec(n,ok,c=''): out.append(ok); print(('PASS ' if ok else 'FAIL ')+n,c,flush=True)
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(); c=await b.new_context(viewport={'width':390,'height':844}); await c.add_init_script(f"localStorage.lx_tok='{tk}'"); pg=await c.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and not re.search(r'(status of 5\d\d|ERR_INTERNET_DISCONNECTED|ERR_NAME_NOT_RESOLVED|ERR_FAILED)',m.text) else None)
        await pg.goto('http://127.0.0.1:3090/',wait_until='domcontentloaded'); await pg.wait_for_selector('.tabs'); name=await pg.inner_text('h1')
        await c.set_offline(True); await pg.wait_for_selector('#cn',state='visible',timeout=8000); rec('Participant : coupure réseau → message « Connexion interrompue » visible',True)
        rec('Participant : l\'écran reste affiché (pas de retour au formulaire)',await pg.inner_text('h1')==name)
        await c.set_offline(False); await pg.wait_for_selector('#cn',state='hidden',timeout=8000); rec('Participant : reprise automatique au retour du réseau',True)
        await pg.route('**/api/me',lambda r:r.fulfill(status=502,body='Bad Gateway')); await pg.wait_for_selector('#cn',state='visible',timeout=8000); rec('Participant : réponse 502 du proxy → message, pas de plantage',True)
        await pg.unroute('**/api/me'); await pg.wait_for_selector('#cn',state='hidden',timeout=8000); rec('Participant : reprise après le 502',True)
        a=await b.new_page(viewport={'width':1200,'height':800}); await a.add_init_script("sessionStorage.lx_pin='Offline-Admin-1';sessionStorage.lx_code='%s'"%code); await a.goto('http://127.0.0.1:3090/admin.html',wait_until='domcontentloaded'); await a.wait_for_selector('table')
        await a.route('**/api/admin/**',lambda r:r.abort()); await a.wait_for_selector('#cn',state='visible',timeout=9000); rec('Organisateur : coupure → message, tableau conservé (pas de retour à la connexion)',await a.locator('table').count()==1 and await a.locator('#p').count()==0)
        await a.unroute('**/api/admin/**'); await a.wait_for_selector('#cn',state='hidden',timeout=9000); rec('Organisateur : reprise automatique',True)
        api('POST',f'/api/admin/sessions/{code}/start',None,{'x-admin-pin':'Offline-Admin-1'}); api('POST',f'/api/admin/sessions/{code}/finish',None,{'x-admin-pin':'Offline-Admin-1'})
        c3=await b.new_context(viewport={'width':390,'height':844}); await c3.add_init_script(f"localStorage.lx_tok='{tk}';sessionStorage.lx_tab='bilan'"); q=await c3.new_page(); n={'k':0}
        async def once(route):
            n['k']+=1; await (route.fulfill(status=502,body='Bad Gateway') if n['k']==1 else route.continue_())
        await q.route('**/api/fiche',once); await q.goto('http://127.0.0.1:3090/',wait_until='domcontentloaded')
        try: await q.wait_for_selector('h1:has-text("plusieurs visions")',timeout=9000); okb=True
        except Exception: okb=False
        rec('Un 502 unique pendant le chargement du Bilan : message puis reprise automatique de l\'écran',okb and n['k']>=2)
        rec('Aucune erreur JavaScript pendant les coupures',not errs,'; '.join(errs[:2])); await b.close()
asyncio.run(main()); srv.terminate(); print(sum(out),'/',len(out),'réussis'); sys.exit(0 if all(out) else 1)
