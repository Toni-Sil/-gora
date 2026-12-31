import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

// base: './' garante funcionamento local via file:// no Electron e via http://127.0.0.1:8000
export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
      '@layout': path.resolve(__dirname, 'src/layout'),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    chunkSizeWarningLimit: 1200,
  },
});
