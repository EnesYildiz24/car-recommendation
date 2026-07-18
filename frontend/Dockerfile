FROM node:20-alpine

WORKDIR /srv
COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY . .

# NEXT_PUBLIC_* wird beim Build ins Client-Bundle eingebacken —
# Laufzeit-Umgebungsvariablen ändern die Browser-Seite nicht mehr.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN npm run build

EXPOSE 3000
CMD ["npm", "run", "start"]
