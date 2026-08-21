/** @type {import('next').NextConfig} */
const API = process.env.API_BASE || "http://localhost:8000";

const nextConfig = {
  async rewrites() {
    // 프론트의 /api/* 요청을 백엔드(FastAPI)로 프록시
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
