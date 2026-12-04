#!/bin/sh
# Certificat HTTPS local SANS Caddy. Usage : ./make-local-cert.sh 192.168.1.50 [dossier]
# Produit ca.crt (À INSTALLER sur chaque téléphone), server.pem + server.key (pour le serveur). Garder ca.key secret.
set -e; IP="$1"; OUT="${2:-./certs}"; [ -n "$IP" ] || { echo "Usage : $0 <adresse IP locale> [dossier]"; exit 2; }
mkdir -p "$OUT"; cd "$OUT"
openssl genrsa -out ca.key 2048 2>/dev/null
openssl req -x509 -new -nodes -key ca.key -sha256 -days 30 -subj "/CN=LITTOPIA EXPRESS CA locale" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" -out ca.crt
openssl genrsa -out server.key 2048 2>/dev/null
openssl req -new -key server.key -subj "/CN=$IP" -out server.csr
printf "subjectAltName=IP:%s,DNS:localhost\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n" "$IP" > ext.cnf
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.pem -days 30 -sha256 -extfile ext.cnf 2>/dev/null
chmod 600 ca.key server.key; echo "OK : $OUT/ca.crt (à installer sur les appareils), $OUT/server.pem, $OUT/server.key"
