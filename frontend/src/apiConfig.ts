const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').trim();

export const API_READ_TIMEOUT = 65_000;
export const API_WRITE_TIMEOUT = 15_000;

export const API_BASE_URL = rawBaseUrl.length > 1 ? rawBaseUrl.replace(/\/+$/, '') : rawBaseUrl;
