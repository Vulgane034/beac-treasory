# Image de production du Cockpit SENTINEL TREASURY & ALM (frontend React/Vite).
# Build : docker build -f frontend/Dockerfile -t sentinel-frontend:<version> frontend/

FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD wget -q -O- http://localhost:8080/ || exit 1
