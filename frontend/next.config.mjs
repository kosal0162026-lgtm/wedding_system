// The browser only ever talks to this Next.js server. Requests to /api/v1/*
// are forwarded to the FastAPI backend, so the admin session cookie is
// first-party and no CORS setup is needed (plan, Section 17.2, option B).
const apiUrl = (process.env.API_URL || "http://localhost:8000").replace(/\/$/, "");

/** @type {import('next').NextConfig} */
const nextConfig = {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${apiUrl}/api/v1/:path*` }];
  },
};

export default nextConfig;
