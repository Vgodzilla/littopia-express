# Contrôle individuel des éléments graphiques : fichiers, validité, tailles, puis affichage RÉEL dans l'application (8 rôles, transitions).
import asyncio, glob, json, os, re, struct, subprocess, sys, time, xml.etree.ElementTree as ET
from playwright.async_api import async_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A=R+'/assets'; out=[]
def rec(n,ok,c=''): out.append(ok); print(('PASS ' if ok else 'FAIL ')+n,c,flush=True)
def png(p): d=open(p,'rb').read(32); return struct.unpack('>II',d[16:24]) if d[:8]==b'\x89PNG\r\n\x1a\n' else (0,0)
ROLES=['elu','habitant','portuaire','technicien','association','biodiversite','generations','amenagement']
TRN=['01-entrer-dans-le-scenario','02-les-deux-visions','03-les-solutions','04-l-evenement-imprevu','05-l-expert-intervient','06-construire-un-compromis']
MAS=['neutre','heureuse','curieuse','concentree','inquiete','surprise','encourageante','victorieuse']
ICN={'categories':['protection','nature','adaptation','repli','reorganisation','expert'],'objectifs':['securite','environnement','activites','justice','faisabilite'],'ressources':['ressource_disponible','cout_mesure','budget_restant','ressources_consommees']}
def both(paths): 
    miss=[p for p in paths if not os.path.exists(f'{A}/{p}.svg') or not os.path.exists(f'{A}/{p}.png')]
    bad=[p for p in paths if os.path.exists(f'{A}/{p}.svg') and (ET.parse(f'{A}/{p}.svg') is None or min(png(f'{A}/{p}.png'))<16)]
    return miss,bad
for lab,paths in [('8 illustrations de rôle',[f'roles/role-{r}' for r in ROLES]),('6 transitions (large)',[f'transitions/{t}' for t in TRN]),('6 transitions (compactes)',[f'transitions/{t}-compact' for t in TRN]),('8 expressions de la mascotte',[f'brand/mascotte/mascotte-{m}' for m in MAS]),('15 pictogrammes × 3 variantes',[f'icons/{f}/{n}{s}' for f,ns in ICN.items() for n in ns for s in('','-mono','-small')]),('6 badges de catégorie',[f'icons/categories/{n}-badge' for n in ICN['categories']])]:
    m,b=both(paths); rec(f'{lab} : SVG valide + PNG non vide',not m and not b,f'manquants={m[:2]} invalides={b[:2]}' if m or b else f'{len(paths)} paires')
pdf=lambda p:len(re.findall(rb'/Type\s*/Page[^s]',open(p,'rb').read()))
rec('Planches PDF (5 pages : mascotte, rôles, transitions, pictogrammes, badges)',pdf(A+'/planches-graphiques.pdf')==5,str(pdf(A+'/planches-graphiques.pdf'))+' pages'); rec('Document de référence PDF (12 sections)',pdf(R+'/docs/LITTOPIA_EXPRESS_Design_System.pdf')>=6 and all(f'{n}. ' in open(R+'/docs/LITTOPIA_EXPRESS_Design_System.html',encoding='utf-8').read() for n in range(1,13)),str(pdf(R+'/docs/LITTOPIA_EXPRESS_Design_System.pdf'))+' pages')
tk=json.load(open(R+'/frontend/tokens.json')); css=open(R+'/frontend/variables.css').read()
rec('tokens.json = variables.css (couleurs)',all(f'--{k}:{v}' in css for k,v in tk['color'].items()),f"{len(tk['color'])} couleurs")
# --- affichage réel dans l'application
DB='/tmp/lx-assets.db'; [os.remove(f) for f in glob.glob(DB+'*')]
env={**os.environ,'PORT':'3093','DB_FILE':DB,'ADMIN_PIN':'Assets-Admin-1','EXPERT_PIN':'Assets-Expert-1'}; env.pop('CLOCK_SPEED',None)
srv=subprocess.Popen(['node','backend/server.js'],cwd=R,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.2)
import urllib.request
def api(m,p,b=None,h={}):
    r=urllib.request.Request('http://127.0.0.1:3093'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'content-type':'application/json',**h}); return json.load(urllib.request.urlopen(r))
code=api('POST','/api/admin/sessions',None,{'x-admin-pin':'Assets-Admin-1'})['code']; toks=[api('POST','/api/join',{'code':code,'prenom':f'P{i}','nom':'Test'}) for i in range(8)]
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(); seen=set(); os.makedirs(R+'/tests/captures/roles',exist_ok=True); pagesok=[]
        for t in toks:
            c=await b.new_context(viewport={'width':390,'height':844},is_mobile=True); await c.add_init_script(f"localStorage.lx_tok='{t['token']}'"); pg=await c.new_page(); await pg.goto('http://127.0.0.1:3093/',wait_until='domcontentloaded'); await pg.click('[data-tab=role]'); await pg.wait_for_selector('.card svg[aria-label^="Rôle"]')
            lab=await pg.locator('.card svg[aria-label^="Rôle"]').get_attribute('aria-label'); seen.add(lab); ok=lab=='Rôle '+t['card']['id']; pagesok.append(ok)
            await pg.locator('.card').screenshot(path=f"{R}/tests/captures/roles/role-{t['card']['id']}.png")
            if t is toks[0]:
                for tab,keys in [('scenario','t1'),('equipes','t2'),('solutions','t3'),('bilan','t6')]:
                    await pg.click(f'[data-tab={tab}]'); await pg.wait_for_selector('.tr svg',timeout=5000); rec(f'Transition affichée dans l’écran « {tab} »',await pg.locator('.tr svg').count()==1)
            await c.close()
        rec('8 illustrations de rôle affichées dans l’application, la bonne pour chaque carte',all(pagesok) and len(seen)==8,f'{len(seen)} rôles distincts'); await b.close()
asyncio.run(main()); srv.terminate()
print(sum(out),'/',len(out),'réussis'); sys.exit(0 if all(out) else 1)
