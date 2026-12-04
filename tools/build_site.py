# Fabrique le dossier « site/ » (pages statiques) relié à Supabase. Usage : python3 tools/build_site.py <URL_SUPABASE>
import os, re, shutil, sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); url=(sys.argv[1] if len(sys.argv)>1 else os.environ.get('SUPABASE_URL','')).rstrip('/')
assert re.fullmatch(r'https://[a-z0-9]{20}\.supabase\.co',url),'URL Supabase attendue : https://<ref>.supabase.co'
out=R+'/site'; shutil.rmtree(out,ignore_errors=True); shutil.copytree(R+'/frontend',out)
open(out+'/config.js','w').write(f"window.LX_API='{url}/functions/v1';\n")
csp=f"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self' {url}; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
for p in ('index.html','admin.html'):
    s=open(f'{out}/{p}',encoding='utf-8').read(); s=s.replace('<head>',f'<head><meta http-equiv="Content-Security-Policy" content="{csp}">',1); open(f'{out}/{p}','w',encoding='utf-8').write(s)
open(out+'/.nojekyll','w').write('')
print('site/ prêt, relié à',url)
