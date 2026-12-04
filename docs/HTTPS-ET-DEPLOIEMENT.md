# LITTOPIA EXPRESS – HTTPS, test local et déploiement (version consolidée)

## 1. Décision d'architecture
**Solution principale : Caddy en reverse proxy devant Node.js.** Caddy écoute sur 80/443 ; Node écoute **uniquement sur 127.0.0.1:3000** et sert à la fois l'application et l'API (même adresse HTTPS). SQLite (`data/littopia.db`) est hors du dossier public et n'est jamais servie.
**Solution de secours (une seule, documentée à la fin) : HTTPS direct par Node.js** (`TLS_KEY` / `TLS_CERT`). On n'utilise **jamais les deux en même temps** : en secours, Caddy est arrêté et Node écoute sur un autre port.

| Critère | Caddy + Node (principal) | HTTPS direct Node (secours) |
|---|---|---|
| Installation | 1 binaire à installer en plus de Node | rien de plus que Node + openssl |
| Certificat sur Internet (domaine) | obtenu **et renouvelé automatiquement** (Let's Encrypt), reconnu partout sans manipulation | possible seulement avec un certificat externe (certbot) à renouveler et recharger à la main |
| Certificat en test local | autorité locale de Caddy : **à installer et approuver sur chaque appareil** | autorité générée par `deploy/make-local-cert.sh` : **même obligation** |
| iPhone / Android / ordinateur | identique dans les deux cas (voir §3, étape 5) ; sans installation : avertissement | idem |
| Sécurité | Node non exposé, redirection HTTP→HTTPS, en-têtes, ports 80/443 gérés par un programme spécialisé | Node doit écouter sur le réseau (`HOST=0.0.0.0`) : surface plus large |
| Risques de panne | 2 programmes à lancer | 1 seul programme |
| Ports | 80/443 (droits administrateur) | port libre (ex. 8443) : l'adresse contient `:8443` |
| SQLite | aucune différence | aucune différence |
| Accès des participants | `https://adresse` | `https://adresse:8443` |
**Justification.** Caddy est retenu car il apporte, sur un serveur public, un certificat reconnu et renouvelé sans action humaine, et garde Node invisible. Le HTTPS direct est conservé uniquement parce qu'il réduit le jour J le nombre de composants à installer en test local si Caddy pose problème.
> **Statut : NON TESTÉ pour Caddy.** Caddy n'est pas installable dans l'environnement de développement (pas de réseau). Les deux Caddyfile n'ont pas été validés par `caddy validate`. Le HTTPS direct, lui, est testé automatiquement (chaîne de certificats vérifiée), pas sur de vrais téléphones.

## 2. Variables d'environnement (communes)
`deploy/env.example` : `NODE_ENV=production`, `HOST=127.0.0.1`, `PORT=3000`, `TRUST_PROXY=1` (**obligatoire derrière Caddy**, sinon tous les visiteurs apparaissent avec l'adresse 127.0.0.1 et partagent le même compteur d'essais), `ADMIN_PIN`, `EXPERT_PIN` (8 caractères minimum, distincts, jamais de PIN de démonstration : sinon le serveur refuse de démarrer). `CLOCK_SPEED` ne doit pas exister en production (refus de démarrer).

## 3. Scénario 1 – test local sur place (ordinateur + téléphones)
1. **Installer** Node.js 22 et Caddy sur l'ordinateur qui héberge.
2. **Trouver l'adresse IP locale** : Windows `ipconfig` (ligne « Adresse IPv4 ») ; macOS `ipconfig getifaddr en0` (Wi-Fi) ; Linux `hostname -I`. Exemple : `192.168.1.50`.
3. **Réseau** : l'ordinateur et tous les téléphones sur le même Wi-Fi. *Si le Wi-Fi de l'université isole les appareils entre eux* (symptôme : le téléphone n'atteint pas l'ordinateur alors que les deux ont Internet), utiliser un **partage de connexion mobile** : un téléphone crée le point d'accès, l'ordinateur et les autres téléphones s'y connectent ; relever l'adresse IP de l'ordinateur sur ce réseau (étape 2).
4. **Lancer Node** (terminal 1) : `cd backend && NODE_ENV=production HOST=127.0.0.1 PORT=3000 TRUST_PROXY=1 ADMIN_PIN=<8+ caractères> EXPERT_PIN=<8+ autres> node server.js`.
5. **Lancer Caddy** (terminal 2, avec les droits administrateur pour les ports 80/443) : `LX_HOST=192.168.1.50 caddy run --config deploy/Caddyfile.local`. Avant : `caddy validate --config deploy/Caddyfile.local`.
6. **Certificats – à ne pas présenter comme automatique.** Caddy crée sa propre autorité privée ; **un téléphone ne la reconnaît pas tant qu'on ne l'a pas installée et approuvée**. Récupérer `root.crt` (Linux `~/.local/share/caddy/pki/authorities/local/`, macOS `~/Library/Application Support/Caddy/pki/authorities/local/`, Windows `%AppData%\Caddy\pki\authorities\local\`), l'envoyer aux appareils (AirDrop, e-mail, clé USB), puis :
   - **iPhone/iPad** : ouvrir le fichier → Réglages → « Profil téléchargé » → Installer ; puis Réglages → Général → Informations → Réglages des certificats de confiance → activer la confiance totale.
   - **Android** : Réglages → Sécurité → Chiffrement et identifiants → Installer un certificat → Certificat d'autorité. (Chrome l'accepte ; certains autres navigateurs Android ignorent les autorités ajoutées par l'utilisateur.)
   - **Windows / macOS** : double-clic → ajouter aux autorités de certification racines de confiance.
   Sans cette étape, le navigateur affiche un avertissement : on peut passer outre pour un essai, **pas pour la JPE**.
7. **Accès des participants** : ouvrir `https://192.168.1.50` ; organisateur `https://192.168.1.50/admin.html`.
8. **Vérifier que le HTTPS fonctionne réellement** : `sh deploy/check-https.sh https://192.168.1.50 chemin/vers/root.crt` (voir §6). Sur un téléphone : cadenas fermé sans avertissement.

## 4. Scénario 2 – déploiement accessible par Internet (domaine valide)
> **NON VALIDÉ** : rien de ce scénario n'a été exécuté sur un serveur réellement accessible.
1. **DNS** : enregistrement `A` (et `AAAA`) de `jeu.exemple.fr` vers l'adresse IP publique du serveur ; attendre la propagation.
2. **Ports** : ouvrir 80 et 443 (TCP) ; 22 pour l'administration ; **ne pas ouvrir 3000** (Node n'écoute que sur 127.0.0.1).
3. **Installer** Node.js 22 et Caddy (paquets officiels) ; copier le projet dans `/opt/littopia` ; `useradd -r littopia` ; `data/` et `backups/` en 700, propriétaire `littopia`.
4. **Variables** : `/etc/littopia/env` (modèle `deploy/env.example`, `chmod 600`).
5. **Lancement automatique de Node** : `cp deploy/littopia.service /etc/systemd/system/ && systemctl enable --now littopia`.
6. **Caddy** : `/etc/caddy/Caddyfile` ← `deploy/Caddyfile.prod` ; `LX_DOMAIN` et `LX_EMAIL` dans l'environnement de Caddy ; `caddy validate --config /etc/caddy/Caddyfile` ; `systemctl reload caddy`.
7. **Certificat et renouvellement** : obtenu au premier accès et **renouvelé automatiquement** par Caddy environ 30 jours avant l'échéance, à condition que Caddy tourne et que 80/443 restent joignables. Contrôle : `journalctl -u caddy`.
8. **Sauvegardes** : cron `0 * * * * cd /opt/littopia/backend && node backup.js auto` pendant l'événement ; copier `backups/` hors du serveur.
9. **Vérification** : `sh deploy/check-https.sh https://jeu.exemple.fr` depuis un autre ordinateur.

## 5. Démarrage, arrêt, redémarrage
`systemctl start|stop|restart littopia` ; `systemctl reload caddy`. Manuel : Ctrl+C dans chaque terminal. **Un arrêt (propre ou brutal) met la partie en pause** à l'heure du dernier battement (5 s) : le temps d'arrêt n'est pas compté ; l'expert ou l'organisateur doit cliquer sur « Reprendre ». L'événement déjà révélé ne peut pas être rejoué.
**Blocage d'essais.** 10 PIN erronés en 5 minutes depuis la même adresse bloquent les PIN (organisateur et expert) pour 5 minutes — **y compris le bon PIN** ; 60 codes de session erronés bloquent les inscriptions. Le compteur est en mémoire : il est remis à zéro par un redémarrage du serveur (acceptable : un attaquant n'a pas la main sur les redémarrages, et un PIN de 8 caractères reste hors de portée de 10 essais).

## 6. Vérification automatique du HTTPS
`sh deploy/check-https.sh <https://adresse> [ca.crt]` contrôle : page d'accueil en HTTPS avec certificat valide, API en JSON sur la même adresse, base et dossier `data/` inaccessibles, en-têtes de sécurité, redirection HTTP→HTTPS (sauf `NO_REDIRECT=1` en secours), port 3000 non exposé. Sorties : RÉUSSI / ÉCHEC.

## 7. Solution de secours : HTTPS direct par Node (sans Caddy)
Arrêter Caddy. 1) `./deploy/make-local-cert.sh 192.168.1.50 certs` (valable 30 jours ; garder `ca.key` secret). 2) `cd backend && NODE_ENV=production HOST=0.0.0.0 PORT=8443 TRUST_PROXY=0 TLS_KEY=../certs/server.key TLS_CERT=../certs/server.pem ADMIN_PIN=… EXPERT_PIN=… node server.js` puis `https://192.168.1.50:8443`. `HOST=0.0.0.0` ouvre le serveur au réseau local : réseau de confiance uniquement. 3) Installer `certs/ca.crt` sur chaque appareil (§3, étape 6). Vérification : `NO_REDIRECT=1 sh deploy/check-https.sh https://192.168.1.50:8443 certs/ca.crt`.

## 8. Sauvegarde et restauration (procédure testée)
`node backend/backup.js avant-evenement` / `apres-evenement` (instantané cohérent avec le mode WAL, droits 600). Restauration : arrêter le serveur, `node backend/restore.js backups/<fichier>.db` (la sauvegarde est vérifiée ; l'ancienne base est conservée dans `data/avant-restauration-…`), redémarrer.
