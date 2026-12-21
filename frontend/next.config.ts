import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // testes e prints rodam com NEXT_DIST_DIR=.next-testes na 3001, ao lado do next da 3000 (o Next trava a pasta de build)
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  // o service worker não pode ficar em cache, senão a versão nova demora a chegar
  async headers() {
    return [
      {
        source: "/sw.js",
        headers: [
          { key: "Content-Type", value: "application/javascript; charset=utf-8" },
          { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
          { key: "Service-Worker-Allowed", value: "/" },
        ],
      },
    ];
  },
};

export default nextConfig;
