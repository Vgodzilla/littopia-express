# Génère toute la bibliothèque graphique (SVG + PNG + planches PDF) à partir d'un seul fichier. Usage : python3 tools/build_assets.py
import os, json, re
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A=ROOT+'/assets'
INK='#174B83'; ST=f'stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"'
# ---------- mascotte : corps, casque et couleurs IDENTIQUES à la phase 1 ; seules les expressions varient
BODY='<path d="M50 8C50 8 12 52 12 78a38 38 0 0 0 76 0C88 52 50 8 50 8Z" fill="#5BB8E8"/><path d="M26 76q0-16 10-30" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" opacity=".6"/><path d="M28 62a22 14 0 0 1 44 0z" fill="#FFC857"/><rect x="24" y="60" width="52" height="7" rx="3" fill="#E0A62E"/>'
dot=lambda x,y,r=5:f'<circle cx="{x}" cy="{y}" r="{r}" fill="{INK}"/>'
big=lambda x:f'<circle cx="{x}" cy="80" r="7" fill="#fff" stroke="{INK}" stroke-width="3"/><circle cx="{x}" cy="80" r="3" fill="{INK}"/>'
FACE={
'neutre':dot(39,80)+dot(61,80)+f'<path d="M41 93q9 8 18 0" {ST}/>',
'heureuse':dot(39,80)+dot(61,80)+f'<path d="M38 90q12 16 24 0z" fill="{INK}"/>',
'curieuse':dot(39,80)+f'<circle cx="61" cy="79" r="6.5" fill="#fff" stroke="{INK}" stroke-width="3"/><circle cx="63" cy="78" r="3" fill="{INK}"/><path d="M54 68q8-6 16-1" stroke="{INK}" stroke-width="3.5" fill="none" stroke-linecap="round"/><path d="M45 95q6 4 11-1" {ST}/>',
'concentree':dot(39,81)+dot(61,81)+f'<path d="M29 71l14 5M71 71l-14 5" stroke="{INK}" stroke-width="3.5" stroke-linecap="round"/><path d="M42 95h16" {ST}/>',
'inquiete':dot(39,81)+dot(61,81)+f'<path d="M29 76l14-6M71 76l-14-6" stroke="{INK}" stroke-width="3.5" stroke-linecap="round"/><path d="M40 96q5-5 10 0t10 0" {ST}/><path d="M80 62q5 8 0 11q-5-3 0-11z" fill="#fff" stroke="{INK}" stroke-width="2"/>',
'surprise':big(39)+big(61)+f'<ellipse cx="50" cy="95" rx="6" ry="8" fill="{INK}"/>',
'encourageante':dot(39,80)+f'<path d="M55 80q6-7 12 0" {ST}/><path d="M39 91q11 11 22 0" {ST}/><path d="M80 52l3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1z" fill="#FFC857" stroke="#E0A62E" stroke-width="1.5"/>',
'victorieuse':f'<path d="M33 82q6-9 12 0M55 82q6-9 12 0" {ST}/><path d="M36 90q14 18 28 0z" fill="{INK}"/><path d="M15 66q-10-14-5-30M85 66q10-14 5-30" stroke="#5BB8E8" stroke-width="8" stroke-linecap="round" fill="none"/><circle cx="10" cy="34" r="6" fill="#5BB8E8"/><circle cx="90" cy="34" r="6" fill="#5BB8E8"/><g fill="#FFC857"><circle cx="-4" cy="20" r="3"/><circle cx="104" cy="22" r="3"/><circle cx="50" cy="-2" r="3"/></g>'}
def M(m,x=0,y=0,s=1): return f'<g transform="translate({x} {y}) scale({s})">{BODY}{FACE[m]}</g>'
def svg(vb,inner,w=None,label=''): 
    a=vb.split(); return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{w or a[2]}" height="{round((w or float(a[2]))*float(a[3])/float(a[2]))}" role="img" aria-label="{label}">{inner}</svg>'
def person(x,y,c,s=1): return f'<g transform="translate({x} {y}) scale({s})"><circle cx="0" cy="-26" r="7" fill="#F6D5B5"/><path d="M-10 0V-8q0-12 10-12t10 12V0z" fill="{c}"/></g>'
WAVE=lambda y,c,w=600,h=300:f'<path d="M0 {y}Q{w/8} {y-18} {w/4} {y}T{w/2} {y}T{w*.75} {y}T{w} {y}V{h}H0Z" fill="{c}"/>'
# ---------- illustrations de rôle (300×120)
V3='viewBox="0 0 300 120"'
ROLES={
'elu':('#DCEEFF','<rect x="80" y="52" width="140" height="50" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M70 52l80-34 80 34z" fill="#2878D0" stroke="#174B83" stroke-width="3"/><g fill="#DCEEFF" stroke="#174B83" stroke-width="2"><rect x="94" y="60" width="12" height="42"/><rect x="124" y="60" width="12" height="42"/><rect x="164" y="60" width="12" height="42"/><rect x="194" y="60" width="12" height="42"/></g><path d="M150 52V14" stroke="#174B83" stroke-width="3"/><path d="M150 14h26l-6 8 6 8h-26z" fill="#F28C45"/><rect x="60" y="102" width="180" height="8" rx="3" fill="#9AA9BA"/>'),
'habitant':('#DCEEFF','<path d="M0 96Q40 86 80 96T160 96T240 96T300 96V120H0Z" fill="#2878D0"/><rect x="100" y="52" width="80" height="48" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M92 54l48-34 48 34z" fill="#E76A67" stroke="#174B83" stroke-width="3"/><rect x="128" y="72" width="20" height="28" fill="#F28C45"/><rect x="156" y="66" width="16" height="16" fill="#DCEEFF" stroke="#174B83" stroke-width="2"/><g transform="translate(220 100)"><circle cx="0" cy="-28" r="8" fill="#F6D5B5"/><path d="M-11 0V-9q0-13 11-13t11 13V0z" fill="#35A875"/></g>'),
'portuaire':('#DCEEFF','<path d="M0 88Q40 78 80 88T160 88T240 88T300 88V120H0Z" fill="#2878D0"/><path d="M40 90l12 16h96l12-16z" fill="#174B83"/><rect x="62" y="70" width="30" height="20" fill="#F28C45"/><rect x="94" y="70" width="30" height="20" fill="#35A875"/><rect x="78" y="50" width="30" height="20" fill="#E76A67"/><path d="M200 100V24h60M214 24l-14 34M250 24v22" stroke="#F28C45" stroke-width="6" fill="none" stroke-linecap="round"/><rect x="240" y="46" width="20" height="12" fill="#FFC857"/>'),
'technicien':('#F2F4F7','<rect x="44" y="18" width="212" height="86" rx="8" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M44 46h212M44 74h212M97 18v86M150 18v86M203 18v86" stroke="#DCEEFF" stroke-width="2"/><path d="M60 92l40-22 36 12 52-34 44 20" stroke="#2878D0" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="170" y="86" width="86" height="14" rx="3" fill="#FFC857" stroke="#E0A62E" stroke-width="2" transform="rotate(-10 213 93)"/><path d="M60 28a22 14 0 0 1 44 0z" fill="#FFC857"/><rect x="56" y="26" width="52" height="6" rx="3" fill="#E0A62E"/>'),
'association':('#E1F5E9','<path d="M150 104V50" stroke="#1E7A52" stroke-width="5" stroke-linecap="round"/><path d="M150 70C150 40 120 28 90 30c0 28 20 42 60 40z" fill="#35A875" stroke="#1E7A52" stroke-width="3"/><path d="M150 84c0-24 24-34 54-32 0 24-18 36-54 32z" fill="#5BC590" stroke="#1E7A52" stroke-width="3"/><rect x="214" y="44" width="56" height="34" rx="6" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M242 72s-14-8-14-16a7 7 0 0 1 14-2 7 7 0 0 1 14 2c0 8-14 16-14 16z" fill="#E76A67"/><path d="M242 78v28" stroke="#174B83" stroke-width="4"/><path d="M30 106h240" stroke="#1E7A52" stroke-width="4" stroke-linecap="round"/>'),
'biodiversite':('#E1F5E9','<ellipse cx="150" cy="104" rx="130" ry="12" fill="#5BB8E8"/><g stroke="#1E7A52" stroke-width="4" stroke-linecap="round"><path d="M50 106V58M62 106V48M74 106V62M236 106V54M248 106V44M260 106V60"/></g><g transform="translate(110 70)"><ellipse cx="22" cy="14" rx="22" ry="14" fill="#fff" stroke="#174B83" stroke-width="3"/><circle cx="48" cy="2" r="9" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M56 0l12 4-12 4z" fill="#FFC857"/><circle cx="50" cy="0" r="2" fill="#174B83"/><path d="M14 28v10M28 28v10" stroke="#F28C45" stroke-width="3"/></g><circle cx="216" cy="38" r="20" fill="#DCEEFF" fill-opacity=".7" stroke="#174B83" stroke-width="4"/><path d="M230 52l18 18" stroke="#174B83" stroke-width="6" stroke-linecap="round"/>'),
'generations':('#FFF0E3','<circle cx="236" cy="30" r="20" fill="#FFC857"/><path d="M0 104Q80 90 160 104T300 100V120H0Z" fill="#35A875"/><g transform="translate(96 104) scale(1.5)"><circle cx="0" cy="-26" r="7" fill="#F6D5B5"/><path d="M-10 0V-8q0-12 10-12t10 12V0z" fill="#2878D0"/></g><g transform="translate(150 104)"><circle cx="0" cy="-22" r="6" fill="#F6D5B5"/><path d="M-8 0V-6q0-10 8-10t8 10V0z" fill="#F28C45"/></g><path d="M182 104V84" stroke="#1E7A52" stroke-width="4" stroke-linecap="round"/><path d="M182 88c0-12-8-16-18-16 0 10 6 16 18 16zM182 84c0-10 8-14 18-14 0 10-6 14-18 14z" fill="#35A875" stroke="#1E7A52" stroke-width="2"/>'),
'amenagement':('#EFE9FB','<rect x="40" y="14" width="220" height="92" rx="8" fill="#fff" stroke="#4B3392" stroke-width="3"/><rect x="54" y="28" width="56" height="34" fill="#DCEEFF"/><rect x="118" y="28" width="40" height="34" fill="#E1F5E9"/><rect x="166" y="28" width="80" height="22" fill="#FFF0E3"/><rect x="166" y="56" width="36" height="38" fill="#EFE9FB" stroke="#7A5CC7"/><rect x="54" y="70" width="104" height="24" fill="#F6D58E"/><path d="M210 66h36M210 76h36M210 86h36" stroke="#7A5CC7" stroke-width="3"/><g fill="#F28C45" stroke="#B3541A" stroke-width="2"><path d="M96 40c-8 0-8 12 0 20 8-8 8-20 0-20z"/><path d="M222 30c-8 0-8 12 0 20 8-8 8-20 0-20z"/></g>')}
# ---------- pictogrammes 48×48 : (p = tracé principal rempli, l = trait, d = détail supprimé en petite taille)
CAT={'protection':('#2878D0','#DCEEFF'),'nature':('#35A875','#E1F5E9'),'adaptation':('#1FB5B0','#D7F3F2'),'repli':('#F28C45','#FFF0E3'),'reorganisation':('#7A5CC7','#EFE9FB'),'expert':('#174B83','#FFC857')}
ICON={
'protection':[('p','M6 38l6-18h24l6 18z'),('d','M6 44q4-3 8 0t8 0t8 0t8 0')],
'nature':[('l','M24 40V22'),('p','M24 22C24 14 18 10 10 10c0 8 5 12 14 12z'),('p','M24 28c0-6 5-10 14-10 0 7-5 11-14 11z')],
'adaptation':[('p','M8 22l16-12 16 12z'),('l','M12 22h24v10H12zM16 32v10M32 32v10'),('d','M4 45q5-3 10 0t10 0t10 0t10 0')],
'repli':[('p','M26 20l10-8 10 8v16H26z'),('l','M22 28H6m6-6l-6 6 6 6'),('d','M4 43q4-3 8 0t8 0')],
'reorganisation':[('p','M6 8h14v14H6z'),('p','M28 26h14v14H28z'),('l','M26 12h14m-5-5l5 5-5 5M22 36H8m5-5l-5 5 5 5')],
'expert':[('p','M8 16h32v22H8z'),('l','M18 16v-5h12v5'),('d','M8 26h32M22 26v4h4v-4')],
'securite':[('p','M24 5l15 5v12c0 10-7 17-15 21C16 39 9 32 9 22V10z'),('d','M17 25l7-6 7 6M19 24v8h10v-8')],
'environnement':[('p','M10 38C10 20 22 9 40 8c0 18-9 30-26 31z'),('l','M10 40l14-16'),('d','M18 30l8-3')],
'activites':[('l','M8 40h32M14 40V10h22M14 16l-6 8M34 10v10'),('p','M24 40v-9h12v9z')],
'justice':[('l','M24 8v32M14 42h20M10 14h28'),('p','M10 14l-5 12h10z'),('p','M38 14l-5 12h10z')],
'faisabilite':[('p','M24 14a10 10 0 1 0 .1 0z'),('l','M24 4v6M24 38v6M4 24h6M38 24h6M10 10l4 4M34 34l4 4M38 10l-4 4M10 38l4-4'),('d','M19 24l4 4 7-8')],
'ressource_disponible':[('p','M24 8a16 16 0 1 0 .1 0z'),('d','M24 16c-4 5-6 7-6 10a6 6 0 0 0 12 0c0-3-2-5-6-10z')],
'cout_mesure':[('p','M20 8a12 12 0 1 0 .1 0z'),('p','M28 28h14v10l-7 6-7-6z'),('d','M15 20h10')],
'budget_restant':[('p','M10 16c0-3 6-5 14-5s14 2 14 5-6 5-14 5-14-2-14-5z'),('l','M10 16v8c0 3 6 5 14 5s14-2 14-5v-8M10 24v8c0 3 6 5 14 5s14-2 14-5v-8')],
'ressources_consommees':[('l','M20 10a14 14 0 1 0 .1 0z" stroke-dasharray="4 4'),('l','M38 24h8m-4-4l4 4-4 4')]}
FAM={'categories':['protection','nature','adaptation','repli','reorganisation','expert'],'objectifs':['securite','environnement','activites','justice','faisabilite'],'ressources':['ressource_disponible','cout_mesure','budget_restant','ressources_consommees']}
def icon(n,mode,col=None):
    a,f=(CAT.get(n) or {'securite':CAT['protection'],'environnement':CAT['nature'],'activites':CAT['repli'],'justice':CAT['reorganisation'],'faisabilite':CAT['adaptation']}.get(n) or ('#E0A62E','#FFC857'))
    if n in('expert',): a,f=INK,'#FFC857'
    if n.startswith(('ressource','cout','budget')): a,f=INK,'#FFC857'
    sw={'small':5,'color':3,'mono':3}[mode]; out=''
    for k,d in ICON[n]:
        if k=='d' and mode=='small': continue
        fill=(f if mode=='color' else 'none') if k=='p' else 'none'; stroke=(a if mode=='color' else '#000') if True else a
        if mode=='small' and k=='p': fill=(f if True else 'none')
        out+=f'<path d="{d}" fill="{fill}" stroke="{INK if mode=="color" else "#000"}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="{24 if mode=="small" else 48}" height="{24 if mode=="small" else 48}" role="img" aria-label="{n}">{out}</svg>'
def badge(n,label):
    a,f=CAT[n]; tc={'nature':'#0E3B2B','adaptation':'#06383A','repli':'#3E1D03','expert':'#FFC857'}.get(n,'#fff')
    ic=icon(n,'mono').replace('width="48" height="48"','width="20" height="20" x="10" y="6"').replace('stroke="#000"',f'stroke="{tc}"').replace('<svg xmlns="http://www.w3.org/2000/svg"','<svg')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 190 32" width="190" height="32" role="img" aria-label="Badge {label}"><rect width="190" height="32" rx="16" fill="{a}"/>{ic}<text x="36" y="21" font-family="Nunito,Poppins,sans-serif" font-weight="900" font-size="13" fill="{tc}" letter-spacing=".5">{label.upper()}</text></svg>'
# ---------- transitions (600×300)
SUN=lambda x,y,r=26:f'<circle cx="{x}" cy="{y}" r="{r}" fill="#FFC857"/>'
def grass(x,y): return f'<path d="M{x} {y}l-6-18M{x+5} {y}l2-22M{x+10} {y}l8-16" stroke="#35A875" stroke-width="4" stroke-linecap="round"/>'
TOWN='<g fill="#174B83"><rect x="380" y="112" width="26" height="62"/><rect x="410" y="128" width="32" height="46"/><rect x="446" y="104" width="22" height="70"/></g><path d="M500 174V90h54M514 90l-14 34M546 90v26" stroke="#F28C45" stroke-width="6" fill="none"/>'
TR={
'01-entrer-dans-le-scenario':('#DCEEFF',SUN(520,56)+WAVE(170,'#2878D0')+TOWN+'<path d="M0 300V236Q120 172 250 236T420 250T600 232V300Z" fill="#F6D58E"/><path d="M0 300V272Q150 244 300 278T600 264V300Z" fill="#EDBE6A"/>'+grass(150,246)+grass(330,262)+M('curieuse',60,128,1.15)+'<path d="M180 196l60-26" stroke="#174B83" stroke-width="3" stroke-dasharray="2 8" stroke-linecap="round"/>'),
'02-les-deux-visions':('#F1F7FF','<rect width="300" height="300" fill="#DCEEFF"/><rect x="300" width="300" height="300" fill="#E1F5E9"/><path d="M300 0v300" stroke="#174B83" stroke-width="3" stroke-dasharray="6 8"/><g fill="#174B83"><rect x="40" y="130" width="34" height="90"/><rect x="80" y="156" width="40" height="64"/></g><path d="M170 220V120h60M184 120l-14 40" stroke="#F28C45" stroke-width="6" fill="none"/>'+person(130,260,'#2878D0',1.6)+person(190,264,'#174B83',1.4)+'<path d="M390 220q20-60 50 0z" fill="#35A875"/><path d="M470 220q20-80 50 0z" fill="#5BC590"/><path d="M0 262h600" stroke="#B9CBE0" stroke-width="3"/>'+person(400,262,'#35A875',1.6)+person(460,266,'#1E7A52',1.4)+'<g fill="#fff" stroke="#174B83" stroke-width="3"><rect x="196" y="60" width="86" height="40" rx="14"/><rect x="322" y="46" width="86" height="40" rx="14"/></g><path d="M214 100l-6 12 18-12M386 86l6 12-18-12" fill="#fff" stroke="#174B83" stroke-width="3"/>'),
'03-les-solutions':('#F1F7FF',M('concentree',250,92,1.25)+'<g transform="translate(40 190)"><path d="M0 60l10-30h60l10 30z" fill="#9AA9BA" stroke="#174B83" stroke-width="3"/><path d="M-6 74q10-8 20 0t20 0t20 0t20 0" stroke="#2878D0" stroke-width="5" fill="none"/></g><g transform="translate(160 40)"><path d="M0 70q30-50 60 0z" fill="#F6D58E" stroke="#B3541A" stroke-width="3"/><path d="M30 40l-4-14M36 40l3-16" stroke="#35A875" stroke-width="4" stroke-linecap="round"/></g><g transform="translate(410 44)"><path d="M0 30l30-24 30 24z" fill="#1FB5B0" stroke="#0F7F7B" stroke-width="3"/><rect x="6" y="30" width="48" height="24" fill="#fff" stroke="#0F7F7B" stroke-width="3"/><path d="M12 54v22M48 54v22" stroke="#0F7F7B" stroke-width="4"/></g><g transform="translate(430 190)"><ellipse cx="50" cy="60" rx="60" ry="16" fill="#5BB8E8"/><path d="M20 62V28M34 62V18M48 62V32" stroke="#1E7A52" stroke-width="5" stroke-linecap="round"/></g><path d="M200 200l30-20M390 180l-30 20M200 120l36 10M400 110l-36 20" stroke="#B9CBE0" stroke-width="3" stroke-dasharray="3 8" stroke-linecap="round"/>'),
'04-l-evenement-imprevu':('#2C4A6B','<g fill="#8CA3BD"><ellipse cx="120" cy="60" rx="90" ry="34"/><ellipse cx="330" cy="46" rx="110" ry="40"/><ellipse cx="500" cy="76" rx="84" ry="30"/></g><path d="M470 62l-22 40h26l-20 42" stroke="#FFC857" stroke-width="8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'+WAVE(190,'#F28C45')+WAVE(230,'#2878D0')+WAVE(268,'#174B83')+M('surprise',240,92,1.2)),
'05-l-expert-intervient':('#F1F7FF','<rect width="600" height="300" fill="#F1F7FF"/><rect x="0" y="262" width="600" height="38" fill="#DCEEFF"/>'+M('curieuse',80,140,1.1)+'<rect x="300" y="60" width="240" height="150" rx="10" fill="#fff" stroke="#174B83" stroke-width="4"/><path d="M316 100h208M316 150h208M376 76v120M456 76v120" stroke="#DCEEFF" stroke-width="3"/><path d="M330 188l50-46 40 20 60-54 40 30" stroke="#2878D0" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/><g fill="#F28C45" stroke="#B3541A" stroke-width="2"><path d="M380 112c-9 0-9 14 0 22 9-8 9-22 0-22z"/><path d="M500 92c-9 0-9 14 0 22 9-8 9-22 0-22z"/></g>'+person(260,262,'#174B83',2.1)+'<path d="M280 230l36-34" stroke="#174B83" stroke-width="5" stroke-linecap="round"/><circle cx="250" cy="206" r="9" fill="#FFC857"/><path d="M240 196a10 7 0 0 1 20 0z" fill="#FFC857" stroke="#E0A62E" stroke-width="2"/>'),
'06-construire-un-compromis':('#FFF7E1','<rect y="262" width="600" height="38" fill="#F6D58E"/><rect x="190" y="170" width="220" height="14" rx="6" fill="#B3541A"/><path d="M210 184v78M390 184v78" stroke="#B3541A" stroke-width="8"/><rect x="214" y="148" width="172" height="26" rx="4" fill="#fff" stroke="#174B83" stroke-width="3"/><path d="M226 166l30-12 28 8 40-14 40 10" stroke="#2878D0" stroke-width="3" fill="none"/>'+person(100,262,'#2878D0',2)+person(160,264,'#174B83',1.8)+person(440,264,'#35A875',1.8)+person(500,262,'#1E7A52',2)+M('victorieuse',250,20,1.0)+'<path d="M300 180V150" stroke="#174B83" stroke-width="3"/><path d="M300 150h28l-6 8 6 8h-28z" fill="#35A875"/><g fill="#FFC857"><circle cx="160" cy="70" r="5"/><circle cx="440" cy="60" r="5"/><circle cx="110" cy="130" r="4"/><circle cx="500" cy="120" r="4"/></g>')}
def W(p,t): os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w').write(t)
files={}
for m in FACE: files[f'brand/mascotte/mascotte-{m}.svg']=svg('-20 -10 140 140',M(m),160,'Mascotte '+m)
for k,(bg,inner) in ROLES.items(): files[f'roles/role-{k}.svg']=svg('0 0 300 120',f'<rect width="300" height="120" fill="{bg}"/>'+inner,600,'Rôle '+k)
for k,(bg,inner) in TR.items():
    full=svg('0 0 600 300',f'<rect width="600" height="300" fill="{bg}"/>'+inner,1200,k); files[f'transitions/{k}.svg']=full
    files[f'transitions/{k}-compact.svg']=svg('150 20 300 260',f'<rect x="-100" width="900" height="300" fill="{bg}"/>'+inner,300,k+' (compact)')
for fam,names in FAM.items():
    for n in names:
        for mode,suf in(('color',''),('mono','-mono'),('small','-small')): files[f'icons/{fam}/{n}{suf}.svg']=icon(n,mode)
LAB={'protection':'Protection','nature':'Nature','adaptation':'Adaptation','repli':'Repli','reorganisation':'Réorganisation','expert':'Expert'}
for n in FAM['categories']: files[f'icons/categories/{n}-badge.svg']=badge(n,LAB[n])
for p,t in files.items(): W(f'{A}/{p}',t)
# frontend : illustrations de rôle réutilisables par l'application
open(ROOT+'/frontend/illus-roles.js','w').write("'use strict';\n// Illustrations des 8 rôles (générées par tools/build_assets.py)\nconst IR="+json.dumps({k:svg('0 0 300 120',f'<rect width="300" height="120" fill="{bg}"/>'+inner,None,'Rôle '+k).replace(' width="300" height="120"','') for k,(bg,inner) in ROLES.items()},ensure_ascii=False)+";\n")
# ---------- PNG + planches PDF
def sheet(title,items,cols,cw,ch):
    cells=''.join(f'<figure style="margin:0;text-align:center;font:600 11px Nunito,sans-serif;color:#435466"><div style="width:{cw}px;height:{ch}px;display:flex;align-items:center;justify-content:center;background:#fff;border:2px solid #DCEEFF;border-radius:14px;overflow:hidden">{s}</div>{n}</figure>' for n,s in items)
    return f'<section style="page-break-after:always;padding:18px"><h2 style="font:900 20px Nunito,sans-serif;color:#174B83;margin:0 0 10px">{title}</h2><div style="display:grid;grid-template-columns:repeat({cols},{cw}px);gap:12px">{cells}</div></section>'
def read(p): return open(f'{A}/{p}').read()
sh=[sheet('Mascotte – 8 expressions (corps, casque et couleurs identiques)',[(m,read(f'brand/mascotte/mascotte-{m}.svg')) for m in FACE],4,220,200),
 sheet('Illustrations des 8 rôles',[(k,re.sub(r'width="\d+" height="\d+"','width="260" height="104"',read(f'roles/role-{k}.svg'),1)) for k in ROLES],3,280,116),
 sheet('Illustrations de transition (6) – version large',[(k,re.sub(r'width="\d+" height="\d+"','width="440" height="220"',read(f'transitions/{k}.svg'),1)) for k in TR],2,460,224),
 sheet('Pictogrammes – couleur / monochrome / petite taille (24 px)',[(f'{n}{s}',read(f'icons/{f}/{n}{s}.svg')) for f,ns in FAM.items() for n in ns for s in('','-mono','-small')],9,96,64)+sheet('Badges de catégories',[(n,read(f'icons/categories/{n}-badge.svg')) for n in FAM['categories']],3,220,50)]
html='<html><body style="margin:0;background:#F1F7FF">'+''.join(sh)+'</body></html>'
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1100,'height':800}); pg.set_content(html); pg.pdf(path=A+'/planches-graphiques.pdf',width='1100px',height='1000px',print_background=True)
    pg2=b.new_page(device_scale_factor=2)
    for f in [x for x in files if x.endswith('.svg') and not x.startswith(('icons/categories',))]+[x for x in files if x.startswith('icons/categories')]:
        s=files[f]; m=re.search(r'viewBox="[^"]*"\s+width="(\d+)"\s+height="(\d+)"',s); w,h=(int(m[1]),int(m[2])) if m else (200,200)
        if 'icons/' in f and '-small' not in f and 'badge' not in f: w=h=96
        pg2.set_viewport_size({'width':max(w,1),'height':max(h,1)}); pg2.set_content(f'<body style="margin:0;background:transparent">{re.sub(r"width=.\d+. height=.\d+.",f"width={chr(34)}{w}{chr(34)} height={chr(34)}{h}{chr(34)}",s,1)}</body>'); pg2.screenshot(path=f'{A}/{f[:-4]}.png',omit_background=True,clip={'x':0,'y':0,'width':w,'height':h})
    pg.set_viewport_size({'width':1100,'height':1000})
    for i,sec in enumerate(sh): pg.set_content('<body style="margin:0;background:#F1F7FF">'+sec+'</body>'); pg.screenshot(path=f'{A}/planche-{i+1}.png',full_page=True)
    b.close()
print(len(files),'SVG générés')
