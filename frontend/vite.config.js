import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const host = "127.0.0.1";
const port = 5173;

const canonicalLocalOrigin = {
  name: "canonical-local-origin",
  configureServer(server) {
    server.middlewares.use((request, response, next) => {
      if (request.headers.host?.toLowerCase() === `localhost:${port}` &&
          (request.method === "GET" || request.method === "HEAD") &&
          request.headers["sec-fetch-mode"] === "navigate") {
        response.writeHead(307, { Location: `http://${host}:${port}${request.url}` });
        response.end();
        return;
      }
      next();
    });
  }
};

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    canonicalLocalOrigin
  ],

  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.js",
    globals: true
  },

  server: {
    host,
    port,

    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true
      },

      "/health": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true
      }
    }
  }
});