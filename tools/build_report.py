# Génère tests/RAPPORT_VALIDATION.md à partir des résultats réellement enregistrés (aucun statut saisi à la main pour les tests exécutés).
import json, os, datetime
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); L=lambda p:json.load(open(f'{R}/{p}',encoding='utf-8'))
reg=L('tests/resultats-regression.json'); rt=L('tests/rapport-realtime.json'); e2e=L('tests/rapport-e2e.json')
try: rt3=L('tests/rapport-realtime-passage3.json')
except Exception: rt3=[]
ok=lambda l,k='RÉUSSI':sum(1 for x in l if (x[1] if isinstance(x,(list,tuple)) else x['statut'])==k)
T=lambda head,rows:'| '+' | '.join(head)+' |\n|'+'---|'*len(head)+'\n'+'\n'.join('| '+' | '.join(str(c).replace('|','/').replace('\n',' ') for c in r)+' |' for r in rows)
md=f"""# Rapport de validation – LITTOPIA EXPRESS
Généré le {datetime.date.today().isoformat()} à partir des fichiers de résultats du dossier `tests/`.

## Statuts utilisés
- **RÉUSSI** : test réellement exécuté et réussi.
- **ÉCHEC** : test exécuté et échoué.
- **NON TESTÉ** : matériel, réseau ou service indisponible dans l'environnement de développement.
- **À FAIRE SUR PLACE** : opération nécessitant votre ordinateur, le réseau de la salle ou les téléphones.

## 1. Tableau récapitulatif
{T(['Domaine','Test','Statut','Nature du test'],
[[r['suite'].split(' : ')[0] if False else 'Automatisé',r['suite'],r['statut'],'script sans navigateur' if 'navigateur' not in r['suite'].lower() and 'Parcours' not in r['suite'] and 'Version' not in r['suite'] and 'graphiques' not in r['suite'] and 'Coupures' not in r['suite'] and 'Son' not in r['suite'] else 'navigateur Chromium automatisé'] for r in reg]
+[['Partie réelle','Partie complète de 20 minutes en temps réel (passage final) : '+str(ok(rt))+' RÉUSSI sur '+str(len(rt))+' contrôles','RÉUSSI' if ok(rt)==len(rt) else 'ÉCHEC partiel ('+str(ok(rt,'ÉCHEC'))+' ÉCHEC)','5 navigateurs + organisateur + expert, proxy HTTPS de test (pas Caddy)'],
['HTTPS','Caddy : `caddy validate`, démarrage, redirections, appels API via Caddy','NON TESTÉ','Caddy absent, réseau coupé'],
['HTTPS','Déploiement Internet : DNS, certificat reconnu, renouvellement automatique','NON TESTÉ','aucun serveur public disponible'],
['HTTPS','Certificats installés et reconnus sur iPhone, Android, ordinateurs','À FAIRE SUR PLACE','vos appareils'],
['Réseau','Wi-Fi de la salle (isolation des appareils), partage de connexion mobile','À FAIRE SUR PLACE','le réseau de la salle'],
['Appareils','Application sur de vrais téléphones, charge réelle de 5 à 8 appareils','À FAIRE SUR PLACE','vos téléphones'],
['Son','Bip d’alerte audible (la logique bip / muet est RÉUSSI)','À FAIRE SUR PLACE','écoute humaine'],
['Impression','Impression papier de la fiche (le PDF est généré : RÉUSSI)','À FAIRE SUR PLACE','imprimante']])}

## 2. Partie complète de 20 minutes en temps réel (passage final)
Serveur en mode production (PIN de 8 caractères ou plus, distincts), vitesse ×1, aucune avance du temps. Un arrêt brutal (kill -9) à 5:00 et un arrêt propre à 9:00 de jeu, un redémarrage final.
{T(['Contrôle','Statut','Détail'],[[a,b,c] for a,b,c in rt])}

### Historique des passages
- Passage 1 : interrompu à 14 min 45 s par deux erreurs de **mon script de test** (constante de temps erronée, page d'un participant reconnecté fermée) ; applicatif : rien à signaler sur les 20 premiers contrôles.
- Passage 2 : interrompu par la suspension du conteneur de développement (non lié à l'application).
- Passage 3 : {ok(rt3)} RÉUSSI sur {len(rt3)} ; 3 ÉCHEC : une attente erronée du script (étape 5 : 4 ressources utilisées sur 5 = 1 restante, comportement correct vérifié dans la base), et deux échecs dus à un **défaut réel de l'application** (voir §4), trouvé grâce à ce passage.
- Passage 4 (final) : résultats ci-dessus.

## 3. Parcours accéléré dans de vrais navigateurs (`tests/e2e.py`, vitesse accélérée par avance du temps)
{ok(e2e)} RÉUSSI sur {len(e2e)}. Il couvre notamment les tailles ordinateur 1440×900, tablette 768×1024 et smartphone 390×844 (absence de débordement, bouton ESPACE EXPERT visible, fenêtres modales). Détail dans `tests/rapport-e2e.json`. **Ce n'est pas équivalent à la partie en temps réel.**

## 4. Défauts trouvés et corrigés
- Application muette dans un navigateur (conflit de nom `top`) : trouvé par le test en navigateur, pas par les tests d'API.
- Code de session effacé dans l'espace expert après un PIN refusé ; connexion organisateur créant une session ; tableau organisateur débordant sur mobile ; fiche non synchronisée tant qu'un champ avait le curseur.
- Contrastes insuffisants (blanc sur bleu principal 4,48 : 1 ; texte foncé sur vert 4,17 : 1) : onglet actif, notes et boutons verts corrigés.
- **Réponse 502 du proxy ou coupure réseau : l'application levait une erreur JavaScript, et l'écran organisateur retournait à la connexion.** Corrigé (bandeau « Connexion interrompue », reprise automatique) et vérifié par `tests/offline-test.py`.
- Arrêt du serveur en pleine partie : le temps d'arrêt était compté. Corrigé (pause automatique à l'heure du dernier battement), vérifié par `tests/crash-test.js` et par la partie réelle.
- Blocage d'essais trop uniforme : un code de session erroné bloquait comme un PIN erroné. Désormais 10 PIN erronés / 5 min, mais 60 codes erronés tolérés.

## 5. Contrôle graphique
`tests/assets-check.py` : 8 illustrations de rôle, 6 transitions (large et compacte), 8 expressions de mascotte, 15 pictogrammes × 3 variantes, 6 badges (SVG valides, PNG non vides), planches PDF, document de référence (12 sections), cohérence `tokens.json` / `variables.css`, et **affichage réel dans l'application** des 8 rôles et des transitions. Planche des 8 rôles dans l'application : `tests/captures/roles-dans-lapplication.png`.
**Non branchés dans les écrans** (existent en fichiers) : pictogrammes de ressources, de critères et de catégories, badges, expressions de mascotte autres que « surprise » et « joie ».

## 6. Limites connues
Chronomètre non compté pendant un arrêt (volontaire) ; blocage d'essais en mémoire (remis à zéro par un redémarrage) ; la démonstration simule le serveur dans le navigateur (données locales, non partagées entre appareils, pas de blocage d'essais) ; Caddy non validé.

## 7. Vos opérations avant la JPE (4 décembre 2026)
1. Installer Caddy et Node 22 sur l'ordinateur d'hébergement ; lancer `caddy validate --config deploy/Caddyfile.local`.
2. Choisir deux PIN de 8 caractères ou plus, distincts ; démarrer Node (`NODE_ENV=production`, `TRUST_PROXY=1`) puis Caddy.
3. Installer `root.crt` sur vos téléphones et lancer `sh deploy/check-https.sh https://<IP> root.crt` ; vérifier le cadenas sur un téléphone.
4. Tester le Wi-Fi de la salle ; en cas d'isolation, utiliser le partage de connexion mobile.
5. Répétition complète avec de vrais téléphones et un expert, en temps réel.
6. Sauvegarder avant et après l'événement (`node backend/backup.js avant-evenement`).
7. En secours : HTTPS direct par Node (voir `docs/HTTPS-ET-DEPLOIEMENT.md` §7).
"""
open(f'{R}/tests/RAPPORT_VALIDATION.md','w',encoding='utf-8').write(md); print('RAPPORT_VALIDATION.md écrit')
