import { appendFileSync } from 'node:fs';

const env = process.env;
const required = [
  'VITE_AUTH_MODE', 'VITE_FIREBASE_PROJECT_ID', 'VITE_FIREBASE_API_KEY',
  'VITE_FIREBASE_AUTH_DOMAIN', 'VITE_API_BASE_URL',
];

function apiUrl(address) {
  const url = new URL(address);
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) {
    throw new Error('VITE_API_BASE_URL deve ser uma URL HTTPS da API.');
  }
  return url.href.replace(/\/$/, '');
}

const target = env.HOSTING_TARGET;
if (!['ci', 'preview', 'production'].includes(target)) {
  throw new Error('HOSTING_TARGET inválido.');
}

if (target !== 'ci') {
  for (const name of required) {
    if (!env[name]?.trim() || env[name] !== env[name].trim()) {
      throw new Error(`Configure ${name} para publicação.`);
    }
  }
  if (env.VITE_AUTH_MODE !== 'firebase' || env.VITE_FIREBASE_PROJECT_ID.startsWith('demo-')) {
    throw new Error('A publicação requer Firebase Auth em um projeto real.');
  }

  const api = apiUrl(env.VITE_API_BASE_URL);
  if (target === 'preview') {
    if (env.PREVIEW_SHARED_INFRASTRUCTURE !== 'true') {
      throw new Error('O preview compartilhado requer configuração explícita; veja o ADR-011.');
    }
    if (
      env.VITE_FIREBASE_PROJECT_ID !== env.HOSTING_PROJECT ||
      env.VITE_FIREBASE_PROJECT_ID !== env.PRODUCTION_PROJECT_ID ||
      env.VITE_FIREBASE_API_KEY !== env.PRODUCTION_API_KEY ||
      env.VITE_FIREBASE_AUTH_DOMAIN !== env.PRODUCTION_AUTH_DOMAIN ||
      api !== apiUrl(env.PRODUCTION_API_URL) ||
      api !== apiUrl(env.RENDER_API_URL)
    ) {
      throw new Error('O preview deve usar o projeto Firebase e a API definidos para produção.');
    }
    console.log('Preview compartilhado: utilizar somente conta e empresa dedicadas aos testes.');
  }
}
appendFileSync(env.GITHUB_OUTPUT, 'directory=dist\n');
