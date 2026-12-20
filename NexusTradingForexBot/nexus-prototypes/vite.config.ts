import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const yahooProxy = {
  target: 'https://query1.finance.yahoo.com',
  changeOrigin: true,
  rewrite: (p: string) => p.replace(/^\/yahoo-api/, ''),
};

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/yahoo-api': yahooProxy } },
  preview: { proxy: { '/yahoo-api': yahooProxy } },
});
