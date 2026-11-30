const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').trim();

export const API_BASE_URL = rawBaseUrl.length > 1 ? rawBaseUrl.replace(/\/+$/, '') : rawBaseUrl;
