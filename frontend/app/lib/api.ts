const won = (n: number | null | undefined) =>
  n == null ? "확인 필요" : n.toLocaleString("ko-KR") + "원";

export type CaseSummary = {
  id: number;
  case_number: string;
  court_name: string | null;
  property_type: string | null;
  sido: string | null;
  sigungu: string | null;
  appraisal_price: number | null;
  minimum_bid_price: number | null;
  discount_rate: number | null;
  bid_date: string | null;
  failed_bid_count: number;
  status: string | null;
  verification_status: string;
  investment_score: number | null;
};

// 서버 컴포넌트에서는 절대 URL 필요(상대경로 fetch 불가). 클라이언트에서는 프록시 상대경로 사용.
function apiBase(): string {
  if (typeof window !== "undefined") return "";                 // 브라우저: /api → next rewrite
  const raw = process.env.API_BASE || "http://localhost:8000";  // 서버: 백엔드 직접 호출
  return raw.startsWith("http") ? raw : `https://${raw}`;        // Render host 프로토콜 보정
}

async function api<T>(path: string): Promise<T> {
  const res = await fetch(`${apiBase()}/api${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export const searchAuctions = (qs = "") => api<CaseSummary[]>(`/auctions${qs}`);
export const getCase = (id: number) => api<any>(`/auctions/${id}`);
export const getMapPoints = () => api<any>(`/auctions/map`);
export const getTransactions = (id: number) => api<any>(`/auctions/${id}/transactions`);
export const getPriceComparison = (id: number) => api<any>(`/auctions/${id}/price-comparison`);

async function authApi<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { ...(init?.headers || {}), Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export const login = async (email: string, password: string): Promise<string> => {
  const body = new URLSearchParams({ username: email, password });
  const res = await fetch(`/api/auth/login`, { method: "POST", body });
  if (!res.ok) throw new Error("로그인 실패");
  return (await res.json()).access_token as string;
};

export const getDailyReport = (token: string) => authApi<any>(`/reports/daily`, token);
export const refreshDailyReport = (token: string) =>
  authApi<any>(`/reports/daily/refresh`, token, { method: "POST" });
export { won };
