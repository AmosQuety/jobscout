import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: 'standalone',
};

if (!process.env.NEXT_PUBLIC_API_URL && process.env.NODE_ENV === 'production') {
  throw new Error('NEXT_PUBLIC_API_URL must be set in production. See .env.example');
}

export default nextConfig;
