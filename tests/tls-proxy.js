'use strict';
// Proxy HTTPS de TEST (remplace Caddy uniquement pour les tests automatisés). Usage : node tls-proxy.js clé.pem cert.pem portHTTPS portNode
const https=require('https'),http=require('http'),fs=require('fs');const [,,key,cert,listen,target]=process.argv;
https.createServer({key:fs.readFileSync(key),cert:fs.readFileSync(cert)},(q,s)=>{const r=http.request({host:'127.0.0.1',port:+target,path:q.url,method:q.method,headers:{...q.headers,'x-forwarded-for':q.socket.remoteAddress,'x-forwarded-proto':'https'}},p=>{s.writeHead(p.statusCode,p.headers);p.pipe(s);});r.on('error',()=>{s.writeHead(502);s.end();});q.pipe(r);}).listen(+listen,'127.0.0.1');
