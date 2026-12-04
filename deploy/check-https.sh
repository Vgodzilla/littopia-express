#!/bin/sh
# Vérifie qu'un déploiement HTTPS fonctionne réellement. Usage : sh check-https.sh https://adresse [ca.crt]
# NO_REDIRECT=1 : ignorer le test de redirection HTTP→HTTPS (mode HTTPS direct sans Caddy).
BASE="$1"; CA="$2"; [ -n "$BASE" ] || { echo "Usage : sh $0 https://adresse [ca.crt]"; exit 2; }
C="curl -sS -m 10"; [ -n "$CA" ] && C="$C --cacert $CA"
HOSTPART=$(echo "$BASE" | sed 's#^https://##; s#/.*$##'); HOSTONLY=$(echo "$HOSTPART" | sed 's#:[0-9]*$##')
ok=0; ko=0
res(){ if [ "$2" = "OK" ]; then echo "RÉUSSI  $1"; ok=$((ok+1)); else echo "ÉCHEC   $1 ($2)"; ko=$((ko+1)); fi; }
code(){ $C -o /dev/null -w '%{http_code}' "$@" 2>/dev/null; }
c=$(code "$BASE/"); [ "$c" = 200 ] && res "page d'accueil en HTTPS, certificat accepté" OK || res "page d'accueil en HTTPS, certificat accepté" "code $c (certificat non approuvé ? ajouter le chemin de ca.crt)"
c=$(code "$BASE/api/me"); [ "$c" = 401 ] && res "API joignable sur la même adresse (réponse attendue 401)" OK || res "API joignable sur la même adresse" "code $c"
for f in littopia.db data/littopia.db backend/server.js .env; do c=$(code "$BASE/$f"); if [ "$c" = 000 ]; then res "fichier sensible non servi : /$f" "NON VÉRIFIÉ, connexion impossible"; elif [ "$c" != 200 ]; then res "fichier sensible non servi : /$f" OK; else res "fichier sensible non servi : /$f" "SERVI !"; fi; done
H=$($C -D - -o /dev/null "$BASE/" 2>/dev/null | tr 'A-Z' 'a-z')
echo "$H" | grep -q "x-content-type-options: nosniff" && res "en-tête X-Content-Type-Options" OK || res "en-tête X-Content-Type-Options" "absent"
echo "$H" | grep -q "content-security-policy:" && res "en-tête Content-Security-Policy" OK || res "en-tête Content-Security-Policy" "absent"
echo "$H" | grep -q "strict-transport-security:" && res "en-tête HSTS (attendu en production avec Caddyfile.prod)" OK || echo "INFO    pas de HSTS (normal en test local)"
if [ "$NO_REDIRECT" = 1 ]; then echo "INFO    redirection HTTP→HTTPS ignorée (NO_REDIRECT=1)"; else
 c=$(curl -sS -m 10 -o /dev/null -w '%{http_code}' "http://$HOSTONLY/" 2>/dev/null); case "$c" in 301|302|307|308) res "redirection HTTP→HTTPS" OK;; *) res "redirection HTTP→HTTPS" "code $c";; esac; fi
c=$(curl -sS -m 4 -o /dev/null -w '%{http_code}' "http://$HOSTONLY:3000/" 2>/dev/null); [ "$c" = 000 ] && res "port interne 3000 non accessible depuis cette machine cliente" OK || res "port interne 3000 non accessible" "répond (code $c) : Node est exposé"
echo "---"; echo "$ok réussi(s), $ko échec(s)"; [ "$ko" = 0 ]
