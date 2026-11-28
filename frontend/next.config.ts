import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  eslint: {
    ignoreDuringBuilds: true,
  },
  // Only use standalone output for Docker containers, not on Vercel
  output: process.env.DOCKER_BUILD === "true" ? "standalone" : undefined,
  // Treat pdfjs-dist as server external so it is never bundled on the server
  serverExternalPackages: ["pdfjs-dist"],
  webpack: (config, { isServer }) => {
    config.resolve.alias = {
      ...config.resolve.alias,
      canvas: false,
    };
    if (!isServer) {
      config.resolve.fallback = {
        ...config.resolve.fallback,
        canvas: false,
        fs: false,
        path: false,
      };
    }
    return config;
  },
};

export default nextConfig;
