# LITTOPIA EXPRESS – Dunkerque 2045
Jeu pédagogique de négociation territoriale (2 équipes, 1 expert, 20 minutes), jouable depuis un téléphone sans installation.

## Architecture en ligne (principale)
- **Pages** (`frontend/`) publiées par **GitHub Pages** (`tools/build_site.py`, workflow `pages.yml`).
- **Base et logique** dans **Supabase** (`supabase/migrations/`, fonction `supabase/functions/api`), déployées par le workflow `supabase.yml`.
- Mise en route pas à pas : **`docs/SUPABASE-GITHUB.md`**.

## Contenu du dépôt
`frontend/` pages · `supabase/` base, fonction, test SQL de bout en bout · `assets/` graphismes (SVG/PNG/PDF) · `docs/` documentation et design system · `tests/` tests · `tools/` générateurs · `backend/` serveur Node.js + SQLite (version autonome, **alternative**) · `alternatives/node-railway/` fichiers d'hébergement Node (non utilisés par défaut).

## Sécurité
Aucun PIN ni clé dans le dépôt. PIN stockés hachés dans Supabase, tables privées (schéma `lx`), accès uniquement par la fonction `api`. Blocage après 10 PIN erronés en 5 minutes par adresse.

## Version autonome Node.js + SQLite (alternative)
`ADMIN_PIN=… EXPERT_PIN=… node backend/server.js` puis http://localhost:3000. Tests : `npm test` (26+ tests, arrêt brutal, restauration, HTTPS direct, garde-fous de production). Voir `docs/HTTPS-ET-DEPLOIEMENT.md`.
