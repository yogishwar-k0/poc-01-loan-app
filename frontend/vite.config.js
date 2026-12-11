import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // Read the shared repo-root .env; accept the REACT_APP_ prefix used in .env.example.
  envDir: '..',
  envPrefix: ['VITE_', 'REACT_APP_'],
  server: { port: 3000, strictPort: true },
  preview: { port: 3000, strictPort: true },
});
