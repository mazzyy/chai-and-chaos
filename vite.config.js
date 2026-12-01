import { defineConfig } from 'vite';

// assets/game is served as the public root, so the world lives at /world/manifest.json
export default defineConfig({
  publicDir: 'assets/game',
  server: { port: 5173 },
});
