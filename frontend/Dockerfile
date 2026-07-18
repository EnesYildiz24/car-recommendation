FROM node:20-alpine

WORKDIR /srv
COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run build

EXPOSE 3000
CMD ["npm", "run", "start"]
