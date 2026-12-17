// Use same-origin /api requests by default. Vite proxies them during local
// development, and the production Nginx server proxies them to FastAPI.
export const API_BASE_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
