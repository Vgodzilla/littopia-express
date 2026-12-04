# Mise en ligne : GitHub + Supabase (aucun serveur à gérer)

**Architecture.** Les pages (HTML/JS) sont publiées gratuitement par **GitHub Pages**. Toute la logique et les données du jeu sont dans **Supabase** : base PostgreSQL (schéma privé `lx`, inaccessible depuis l'extérieur) et une fonction `api` qui ne fait que relayer les requêtes. Rien ne tourne sur votre ordinateur. Supabase **ne peut pas** servir les pages HTML elles-mêmes (il les renvoie en texte brut) : c'est pourquoi GitHub Pages est nécessaire.

## Ce qui est migré
- **Structure** : les 4 fichiers de `supabase/migrations/` créent les tables, les règles du jeu (tirage sans doublon, budgets, chronomètre, événement unique, fiche, QCM mélangé) et la sécurité (aucun accès public aux tables).
- **Données de référence** : 8 rôles, 6 mesures et leurs coûts, 5 questions du QCM (`004_seed.sql`).
- **Aucune donnée de participants à migrer** : il n'existe aucune partie réelle dans l'ancienne base SQLite (uniquement des essais automatisés).
- **PIN** : jamais dans le code ni dans GitHub ; ils sont créés dans Supabase et stockés sous forme hachée.

## Mise en ligne
Le dépôt public [Vgodzilla/littopia-express](https://github.com/Vgodzilla/littopia-express) et GitHub Pages sont déjà configurés. Le site est accessible à l'adresse **https://vgodzilla.github.io/littopia-express/** ; la publication se met à jour à chaque changement envoyé sur `main`.

## À faire pour activer Supabase
1. **Supabase > Account > Access Tokens > Generate new token** (nom conseillé : `github-littopia`) : copier le jeton. Ne le coller ni dans le dépôt, ni dans un message ou une conversation.
2. **GitHub > Settings > Secrets and variables > Actions > New repository secret** :
   - `SUPABASE_ACCESS_TOKEN` = le jeton de l'étape 1 ;
   - `SUPABASE_DB_PASSWORD` = le mot de passe de la base choisi à la création du projet (sinon : **Supabase > Project Settings > Database > Reset database password**).
3. **GitHub > Actions > « Déployer la base et la fonction (Supabase) » > Run workflow.** Il applique les migrations et déploie la fonction `api`. (Il se relance seul à chaque changement du dossier `supabase/`.)
4. **Supabase > SQL Editor** : exécuter `select lx.init_pins();` → les deux PIN (organisateur et expert) s'affichent **une seule fois** : les noter. Pour changer un PIN plus tard : `select lx.set_pin('admin','nouveau-pin-de-8-caractères-ou-plus');`.
5. **Vérification (recommandée)** : dans le SQL Editor, exécuter le contenu de `supabase/tests/001_scenario.sql` : le résultat attendu est un message *« TESTS RÉUSSIS : … contrôles »* (le test annule toutes ses données).
6. Après le déploiement, vérifier que `https://zbnogopvqiwvkjszwhsz.supabase.co/functions/v1/api/healthz` répond. L'organisateur ouvre `…/admin.html`, saisit son PIN, crée une session et donne le code aux étudiants ; l'expert utilise le bouton « ESPACE EXPERT ».

Ne partagez jamais les deux secrets dans une conversation. Les PIN ne sont générés qu'après les migrations, par `select lx.init_pins();` dans le SQL Editor, et ne doivent pas être publiés.

## Limites à connaître avant la JPE (4 décembre)
- **Offre gratuite de Supabase** : le projet est **mis en pause après 7 jours d'inactivité** (réveil manuel depuis le tableau de bord) et **ne comprend pas de sauvegardes automatiques**. Pour la JPE : ouvrir le site la veille, ou passer le projet à l'offre Pro (sauvegardes quotidiennes, pas de pause).
- **Sauvegarde** : le bouton « Télécharger les résultats (JSON) » de l'espace organisateur exporte la partie ; il n'y a pas de téléchargement de la base entière dans ce mode.
- **Test** : le site publié n'a pas pu être testé depuis l'environnement de développement (réseau fermé). Les étapes 7 et un essai à plusieurs téléphones restent à faire.
