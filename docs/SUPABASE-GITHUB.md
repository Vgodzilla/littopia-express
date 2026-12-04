# Mise en ligne : GitHub + Supabase (aucun serveur à gérer)

**Architecture.** Les pages (HTML/JS) sont publiées gratuitement par **GitHub Pages**. Toute la logique et les données du jeu sont dans **Supabase** : base PostgreSQL (schéma privé `lx`, inaccessible depuis l'extérieur) et une fonction `api` qui ne fait que relayer les requêtes. Rien ne tourne sur votre ordinateur. Supabase **ne peut pas** servir les pages HTML elles-mêmes (il les renvoie en texte brut) : c'est pourquoi GitHub Pages est nécessaire.

## Ce qui est migré
- **Structure** : les 4 fichiers de `supabase/migrations/` créent les tables, les règles du jeu (tirage sans doublon, budgets, chronomètre, événement unique, fiche, QCM mélangé) et la sécurité (aucun accès public aux tables).
- **Données de référence** : 8 rôles, 6 mesures et leurs coûts, 5 questions du QCM (`004_seed.sql`).
- **Aucune donnée de participants à migrer** : il n'existe aucune partie réelle dans l'ancienne base SQLite (uniquement des essais automatisés).
- **PIN** : jamais dans le code ni dans GitHub ; ils sont créés dans Supabase et stockés sous forme hachée.

## À faire par vous (une seule fois, uniquement des clics)
1. **GitHub** : créer un dépôt (public recommandé : GitHub Pages est gratuit ; un dépôt privé exige un abonnement payant) puis *Add file > Upload files* et glisser **le contenu** du dossier `littopia-express` (pas le ZIP).
2. **GitHub > Settings > Pages > Source : GitHub Actions.**
3. **Supabase > Account > Access Tokens > Generate new token** (nom : `github-littopia`) : copier le jeton.
4. **GitHub > Settings > Secrets and variables > Actions > New repository secret** :
   - `SUPABASE_ACCESS_TOKEN` = le jeton de l'étape 3 ;
   - `SUPABASE_DB_PASSWORD` = le mot de passe de la base choisi à la création du projet (sinon : Supabase > Project Settings > Database > Reset database password).
5. **GitHub > Actions > « Déployer la base et la fonction (Supabase) » > Run workflow.** Il applique les migrations et déploie la fonction `api`. (Il se relance seul à chaque changement du dossier `supabase/`.)
6. **Supabase > SQL Editor** : exécuter `select lx.init_pins();` → les deux PIN (organisateur et expert) s'affichent **une seule fois** : les noter. Pour changer un PIN plus tard : `select lx.set_pin('admin','nouveau-pin-de-8-caractères-ou-plus');`.
7. **Vérification (recommandée)** : dans le SQL Editor, exécuter le contenu de `supabase/tests/001_scenario.sql` : le résultat attendu est un message *« TESTS RÉUSSIS : … contrôles »* (le test annule toutes ses données).
8. **GitHub > Actions > « Publier le site (GitHub Pages) » > Run workflow** : l'adresse `https://<compte>.github.io/<dépôt>/` apparaît. L'organisateur ouvre `…/admin.html`, saisit son PIN, crée une session et donne le code aux étudiants ; l'expert utilise le bouton « ESPACE EXPERT ».
Ensuite, chaque modification envoyée sur la branche principale met à jour le site et/ou la base automatiquement.

## Limites à connaître avant la JPE (4 décembre)
- **Offre gratuite de Supabase** : le projet est **mis en pause après 7 jours d'inactivité** (réveil manuel depuis le tableau de bord) et **ne comprend pas de sauvegardes automatiques**. Pour la JPE : ouvrir le site la veille, ou passer le projet à l'offre Pro (sauvegardes quotidiennes, pas de pause).
- **Sauvegarde** : le bouton « Télécharger les résultats (JSON) » de l'espace organisateur exporte la partie ; il n'y a pas de téléchargement de la base entière dans ce mode.
- **Test** : le site publié n'a pas pu être testé depuis l'environnement de développement (réseau fermé). Les étapes 7 et un essai à plusieurs téléphones restent à faire.
