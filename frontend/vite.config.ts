import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_');
  if (command === 'build' && !env.VITE_API_BASE_URL?.trim()) {
    throw new Error(
      'VITE_API_BASE_URL is not set. A production build must know the backend address, '
      + 'for example: VITE_API_BASE_URL=https://your-backend.onrender.com npm run build '
      + '(on Render, add it under Environment before building).',
    );
  }
  return {
    plugins: [react()],
    server: { fs: { allow: ['.', '../data/profile-options.json'] }, host: '127.0.0.1', port: 5173, strictPort: true },
  };
});
