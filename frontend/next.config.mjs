/** @type {import('next').NextConfig} */
const raw = process.env.API_BASE || "http://localhost:8000";
// Render fromService 는 프로토콜 없는 host 를 줄 수 있어 https 보정
const API = raw.startsWith("http") ? raw : `https://${raw}`;

const nextConfig = {
  async rewrites() {
    // 프론트의 /api/* 요청을 백엔드(FastAPI)로 프록시
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
