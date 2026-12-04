# Rejoue le scénario de la fin de la partie réelle : redémarrage du serveur DERRIÈRE un proxy HTTPS (connexions persistantes périmées → 502 transitoires),
# puis rechargement de l'écran de conclusion par 5 participants. L'écran doit réapparaître seul, sans action de l'utilisateur.
import asyncio, glob, json, os, re, signal, socket, subprocess, sys, time, urllib.request
from playwright.async_api import async_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DB='/tmp/lx-rp.db'; [os.remove(f) for f in glob.glob(DB+'*')]
subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/lx-k3.pem','-out','/tmp/lx-c3.pem','-days','2','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1'],capture_output=True,check=True)
env={**os.environ,'PORT':'3089','DB_FILE':DB,'ADMIN_PIN':'Replay-Admin-1','EXPERT_PIN':'Replay-Expert-1','TRUST_PROXY':'1'}; env.pop('CLOCK_SPEED',None)
def up():
    p=subprocess.Popen(['node','backend/server.js'],cwd=R,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(60):
        try: socket.create_connection(('127.0.0.1',3089),0.2).close(); return p
        except OSError: time.sleep(0.1)
srv=up(); proxy=subprocess.Popen(['node','tests/tls-proxy.js','/tmp/lx-k3.pem','/tmp/lx-c3.pem','8445','3089'],cwd=R); time.sleep(0.6)
def api(m,p,b=None,h={}):
    r=urllib.request.Request('http://127.0.0.1:3089'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'content-type':'application/json',**h}); return json.load(urllib.request.urlopen(r))
code=api('POST','/api/admin/sessions',None,{'x-admin-pin':'Replay-Admin-1'})['code']; toks=[api('POST','/api/join',{'code':code,'prenom':f'P{i}','nom':'R'})['token'] for i in range(5)]
api('POST',f'/api/admin/sessions/{code}/start',None,{'x-admin-pin':'Replay-Admin-1'}); api('POST',f'/api/admin/sessions/{code}/finish',None,{'x-admin-pin':'Replay-Admin-1'})
async def main():
    global srv
    async with async_playwright() as pw:
        b=await pw.chromium.launch(); pages=[]
        for t in toks:
            c=await b.new_context(viewport={'width':390,'height':844},ignore_https_errors=True); await c.add_init_script(f"localStorage.lx_tok='{t}';sessionStorage.lx_tab='bilan'"); await c.route(re.compile(r'https://fonts\..*'),lambda r:r.abort()); p=await c.new_page(); await p.goto('https://127.0.0.1:8445/',wait_until='domcontentloaded'); await p.wait_for_selector('h1:has-text("plusieurs visions")',timeout=10000); pages.append(p)
        srv.send_signal(signal.SIGTERM); srv.wait(); time.sleep(3); srv=up()
        await asyncio.gather(*[p.reload(wait_until='domcontentloaded') for p in pages]); ok=0
        for p in pages:
            try: await p.wait_for_selector('h1:has-text("plusieurs visions")',timeout=10000); ok+=1
            except Exception: pass
        print(('PASS' if ok==5 else 'FAIL'),f'après redémarrage derrière le proxy : {ok}/5 pages retrouvent l\'écran de conclusion sans intervention'); await b.close(); return ok==5
r=asyncio.run(main()); srv.terminate(); proxy.terminate(); sys.exit(0 if r else 1)
