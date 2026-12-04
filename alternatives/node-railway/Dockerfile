# LITTOPIA EXPRESS – image de production (Node.js 22, aucune dépendance npm)
FROM node:22-slim
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000 TRUST_PROXY=1 DB_FILE=/data/littopia.db BACKUP_DIR=/data/backups
WORKDIR /app
COPY package.json ./
COPY backend ./backend
COPY frontend ./frontend
# /data doit être un VOLUME PERSISTANT (Railway : Volume monté sur /data). Le serveur refuse de démarrer sinon.
EXPOSE 3000
CMD ["node", "backend/server.js"]
