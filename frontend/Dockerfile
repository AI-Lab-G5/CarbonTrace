# Estágio 1: Ambiente de desenvolvimento com Vite HMR (target: dev)
FROM node:22-alpine AS dev

WORKDIR /app

# Instalação com cache de camadas
COPY package.json package-lock.json ./
RUN npm ci

# Copia o código-fonte (em dev via compose, montado por volume ./frontend:/app)
COPY . .

EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]

# Estágio 2: Build de produção da aplicação React + TypeScript + Vite
FROM dev AS builder
RUN npm run build

# Estágio 2: Nginx servindo os estáticos e atuando como proxy reverso para o backend
FROM nginx:1.27-alpine

# Destino do proxy reverso (configurável pelo compose/ambiente)
ENV BACKEND_URL=http://backend:8000

# Copia os artefatos compilados do estágio anterior
COPY --from=builder /app/dist /usr/share/nginx/html

# Copia a configuração estática e o template com suporte a envsubst
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 80 3000

# Healthcheck do container: verifica se a porta 3000 ou 80 está respondendo
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:3000/ || wget -q --spider http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
