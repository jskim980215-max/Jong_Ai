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

async function api<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export const searchAuctions = (qs = "") => api<CaseSummary[]>(`/auctions${qs}`);
export const getCase = (id: number) => api<any>(`/auctions/${id}`);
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
