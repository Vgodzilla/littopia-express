# Correspondance avec l'arborescence demandée (LITTOPIA_EXPRESS/)
| Demandé | Dans ce projet |
|---|---|
| 01_BRAND_IDENTITY | `assets/brand/mascotte/` (8 expressions), `docs/LITTOPIA_EXPRESS_Design_System.pdf` section 1 |
| 02_MOCKUPS | `demo/LITTOPIA_EXPRESS_demo.html` (application testable), `demo/captures/` |
| 03_CARDS | Rendu par l'application ; illustrations : `frontend/illus.js`, `assets/roles/` |
| 04_TRANSITIONS | `assets/transitions/` (SVG + PNG, versions large et compacte) |
| 05_ICONS | `assets/icons/{categories,objectifs,ressources}/` (couleur, monochrome, petite taille, badges) |
| 06_COMPONENTS | `frontend/app.css` + section 8 du document de référence |
| 07_DESIGN_SYSTEM | `frontend/variables.css`, `frontend/tokens.json` |
| 08_REFERENCE_DOCUMENT | `docs/LITTOPIA_EXPRESS_Design_System.pdf` / `.html` |
| Planches de présentation | `assets/planches-graphiques.pdf`, `assets/planche-*.png` |
Régénération : `python3 tools/build_assets.py && python3 tools/build_demo.py && python3 tools/build_doc.py`.
