import type { NextConfig } from "next";

/**
 * Two deployment modes:
 *
 * 1. Vercel (default): Next.js server + FastAPI serverless function at api/index.py.
 *    /api/py/* is rewritten to the local uvicorn server in dev and to the Python
 *    function in production.
 *
 * 2. GitHub Pages (STATIC_EXPORT=true): a fully static export in ./out. There is no
 *    Python runtime, so the front end falls back to in-browser retrieval and a
 *    mailto: contact link unless NEXT_PUBLIC_API_BASE points at a hosted API.
 */
const isStatic = process.env.STATIC_EXPORT === "true";
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

const staticConfig: NextConfig = {
  output: "export",
  basePath,
  trailingSlash: true,
  images: { unoptimized: true },
};

// Where /api/py/* goes:
//   - API_PROXY_URL if set (self-hosting, Docker, or `next start` against local uvicorn)
//   - local uvicorn in `next dev`
//   - the Vercel Python function (api/index.py) in production on Vercel
const apiProxy =
  process.env.API_PROXY_URL?.replace(/\/$/, "") ||
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : null);

const serverConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/py/:path*",
        destination: apiProxy ? `${apiProxy}/api/py/:path*` : "/api/",
      },
    ];
  },
};

export default isStatic ? staticConfig : serverConfig;
