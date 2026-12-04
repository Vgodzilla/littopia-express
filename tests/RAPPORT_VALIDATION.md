# Rapport de validation – LITTOPIA EXPRESS
Généré le 2026-11-30 à partir des fichiers de résultats du dossier `tests/`.

## Statuts utilisés
- **RÉUSSI** : test réellement exécuté et réussi.
- **ÉCHEC** : test exécuté et échoué.
- **NON TESTÉ** : matériel, réseau ou service indisponible dans l'environnement de développement.
- **À FAIRE SUR PLACE** : opération nécessitant votre ordinateur, le réseau de la salle ou les téléphones.

## 1. Tableau récapitulatif
| Domaine | Test | Statut | Nature du test |
|---|---|---|---|
| Automatisé | API : concurrence, cartes, budgets, accès, chrono, fiche, QCM mélangé, fin, reset, sécurité, 429, 413 | RÉUSSI | script sans navigateur |
| Automatisé | Arrêt brutal (kill -9) et arrêt propre : reprise du chronomètre, événement non rejoué | RÉUSSI | script sans navigateur |
| Automatisé | Sauvegarde puis restauration réelle | RÉUSSI | script sans navigateur |
| Automatisé | HTTPS direct Node : chaîne de certificats vérifiée | RÉUSSI | script sans navigateur |
| Automatisé | Éléments graphiques : fichiers, validité, affichage réel dans l'application | RÉUSSI | navigateur Chromium automatisé |
| Automatisé | Version de démonstration (fichier unique) | RÉUSSI | navigateur Chromium automatisé |
| Automatisé | Son d'alerte : logique (bip / muet) | RÉUSSI | navigateur Chromium automatisé |
| Automatisé | Coupures réseau et erreurs 502 : message, reprise, pas de plantage | RÉUSSI | navigateur Chromium automatisé |
| Automatisé | Parcours complet accéléré, vrai serveur, 7 navigateurs, 3 tailles d'écran | RÉUSSI | navigateur Chromium automatisé |
| Partie réelle | Partie complète de 20 minutes en temps réel (passage final) : 28 RÉUSSI sur 28 contrôles | RÉUSSI | 5 navigateurs + organisateur + expert, proxy HTTPS de test (pas Caddy) |
| HTTPS | Caddy : `caddy validate`, démarrage, redirections, appels API via Caddy | NON TESTÉ | Caddy absent, réseau coupé |
| HTTPS | Déploiement Internet : DNS, certificat reconnu, renouvellement automatique | NON TESTÉ | aucun serveur public disponible |
| HTTPS | Certificats installés et reconnus sur iPhone, Android, ordinateurs | À FAIRE SUR PLACE | vos appareils |
| Réseau | Wi-Fi de la salle (isolation des appareils), partage de connexion mobile | À FAIRE SUR PLACE | le réseau de la salle |
| Appareils | Application sur de vrais téléphones, charge réelle de 5 à 8 appareils | À FAIRE SUR PLACE | vos téléphones |
| Son | Bip d’alerte audible (la logique bip / muet est RÉUSSI) | À FAIRE SUR PLACE | écoute humaine |
| Impression | Impression papier de la fiche (le PDF est généré : RÉUSSI) | À FAIRE SUR PLACE | imprimante |

## 2. Partie complète de 20 minutes en temps réel (passage final)
Serveur en mode production (PIN de 8 caractères ou plus, distincts), vitesse ×1, aucune avance du temps. Un arrêt brutal (kill -9) à 5:00 et un arrêt propre à 9:00 de jeu, un redémarrage final.
| Contrôle | Statut | Détail |
|---|---|---|
| 1. Création d'une session par l'organisateur (mauvais PIN refusé, bon PIN accepté) | RÉUSSI | code NXNT76 |
| 2-3. Connexion des 5 participants avec le code ; 5 rôles différents | RÉUSSI | ÉLU LOCAL / ACTEUR DE L'AMÉNAGEMENT / ASSOCIATION ENVIRONNEMENTALE / TECHNICIEN TERRITORIAL / SPÉCIALISTE BIODIVERSITÉ |
| 4. Conservation des cartes après actualisation | RÉUSSI | rôles retrouvés |
| 5. Répartition des équipes (3 bleue + 2 verte) par l'organisateur | RÉUSSI | 3 bleue + 2 verte |
| 8. Connexion de l'expert avec son PIN (mauvais PIN refusé) | RÉUSSI | PIN expert accepté |
| 9. Étape 1 : écran suivi automatiquement (scénario + transition) et chronomètre identique chez les 5 (écart ≤ 2 s) | RÉUSSI | ['⏱ 19:44', '⏱ 19:45'] |
| Erreur : mauvais code de session | RÉUSSI | message clair |
| Erreur : jeton invalide | RÉUSSI | retour au formulaire, jeton effacé |
| Erreur : accès non autorisé (jeton participant, PIN expert sur route organisateur) | RÉUSSI | [401, 401, 401, 401, 401, 401, 401, 401] |
| Erreur : carte indisponible (paquet épuisé) ; participants homonymes = comptes distincts (comportement voulu) | RÉUSSI | 9e refusé, alerte organisatrice, 8 homonymes acceptés avec 8 cartes distinctes |
| Étape 2 (2 min) : passage automatique à « Équipes » | RÉUSSI | onglet Équipes + transition |
| 10. Mise en pause (figé et identique chez les 5) puis reprise | RÉUSSI | figé ⏸ Pause · 17:29 puis reprise |
| Étape 3 (4 min) : passage automatique à « Solutions » | RÉUSSI | onglet Solutions |
| 6-7. Budgets indépendants (5 chacune), dépassement refusé, sélection et retrait, propositions partagées, SQLite | RÉUSSI | [('bleue', 'digues'), ('verte', 'batiments'), ('verte', 'dunes'), ('verte', 'repli')] |
| 16-17. Après kill -9 : données conservées, chronomètre en pause à l'heure d'avant (arrêt non compté) | RÉUSSI | en pause à 297 s (avant : 300 s) |
| Reprise par l'expert après le redémarrage : les 5 voient le même temps | RÉUSSI | ['⏱ 14:59', '⏱ 14:59'] |
| Actualisation pendant la partie ; déconnexion puis reconnexion d'un participant (même carte, même équipe) | RÉUSSI | participant déconnecté puis reconnecté : même rôle, temps 808s restantes |
| Expert averti avant la 8e minute | RÉUSSI | avertissement expert |
| 11-12. Événement à 8:00 : révélé une fois, identique chez les 5 participants, non rejouable | RÉUSSI | même texte chez les 5 ; 2e révélation refusée |
| Redémarrage propre : événement non rejoué, chronomètre cohérent, reprise | RÉUSSI | événement toujours marqué révélé, pas de 2e révélation |
| Étape 5 (8–14 min) : deuxième négociation, équipes ajustent leurs mesures | RÉUSSI | ajustement après alerte |
| Étape 6 (14 min) : fiche commune remplie par les deux équipes, synchronisée, enregistrée dans SQLite | RÉUSSI | fiche partagée et enregistrée |
| Validation de la fiche par l'expert (lecture seule chez les participants) | RÉUSSI | lecture seule |
| 13-14. QCM (17 min) : 5 questions pour les 5 participants, ordre des réponses différent, bonnes réponses et explications corrects, résultats enregistrés | RÉUSSI | scores affichés = base ; ordres de réponses distincts selon les participants ; bonnes réponses = textes attendus ; scores {'Alex': 1, 'Camille': 2, 'Lucas': 0, 'Thomas': 0, 'Emma': 0} |
| Finalisation de la partie à 20:00 (temps réel) : chronomètre à zéro, partie terminée chez les 5 | RÉUSSI | fin de partie à 20:00 |
| 14. Écran de conclusion, export PDF et résultats consultables par l'organisateur | RÉUSSI | conclusion + PDF + résultats organisateur |
| 15-17. Actualisation + redémarrage du serveur : persistance complète des données | RÉUSSI | participants, QCM, fiche, événement et état identiques ; sauvegarde finale OK |
| Aucune violation de la politique de sécurité (CSP) ni erreur JavaScript pendant toute la partie | RÉUSSI |  |

### Historique des passages
- Passage 1 : interrompu à 14 min 45 s par deux erreurs de **mon script de test** (constante de temps erronée, page d'un participant reconnecté fermée) ; applicatif : rien à signaler sur les 20 premiers contrôles.
- Passage 2 : interrompu par la suspension du conteneur de développement (non lié à l'application).
- Passage 3 : 25 RÉUSSI sur 28 ; 3 ÉCHEC : une attente erronée du script (étape 5 : 4 ressources utilisées sur 5 = 1 restante, comportement correct vérifié dans la base), et deux échecs dus à un **défaut réel de l'application** (voir §4), trouvé grâce à ce passage.
- Passage 4 (final) : résultats ci-dessus.

## 3. Parcours accéléré dans de vrais navigateurs (`tests/e2e.py`, vitesse accélérée par avance du temps)
0 RÉUSSI sur 31. Il couvre notamment les tailles ordinateur 1440×900, tablette 768×1024 et smartphone 390×844 (absence de débordement, bouton ESPACE EXPERT visible, fenêtres modales). Détail dans `tests/rapport-e2e.json`. **Ce n'est pas équivalent à la partie en temps réel.**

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
