import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  experimental: {
    serverActions: {
      bodySizeLimit: "25mb",
    },
  },
  // The theses are the home page and the nodes are on the graph; these two
  // addresses had lists of their own before.
  async redirects() {
    return [
      { source: "/theses", destination: "/", permanent: false },
      { source: "/nodes", destination: "/graph", permanent: false },
    ];
  },
};

export default nextConfig;
