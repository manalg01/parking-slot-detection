// Backend address. Override with VITE_API_URL=http://<host>:8000 in frontend/.env
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
export const WS_URL = API_URL.replace(/^http/, "ws") + "/ws/slots";
