import { defineConfig } from 'vite';

const apiPort = Number(process.env.TASKBOARD_API_PORT || 8766);
if (!Number.isInteger(apiPort) || apiPort < 1 || apiPort > 65535) {
  throw new Error('TASKBOARD_API_PORT must be a valid port.');
}

const target = 'http://127.0.0.1:' + apiPort;
const proxy = {
  '/api': {
    target,
    changeOrigin: true,
    configure(server) {
      // Preserve the API's local-only policy. Rewrite a same-origin request
      // from the local Vite UI, but do not grant cross-origin access.
      server.on('proxyReq', (proxyReq, req) => {
        const host = req.headers.host || '';
        if (/^(localhost|127\.0\.0\.1):(?:5173|4173)$/.test(host) &&
            req.headers.origin === 'http://' + host) {
          proxyReq.setHeader('Origin', target);
        }
      });
    }
  }
};

export default defineConfig({
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy }
});
