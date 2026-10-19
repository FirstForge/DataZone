import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
export default defineConfig({
  root: path.resolve("frontend"),
  base: "./",
  plugins: [
    react(),
    {
      name: "production-csp",
      apply: "build",
      transformIndexHtml() {
        return [
          {
            tag: "meta",
            attrs: {
              "http-equiv": "Content-Security-Policy",
              content:
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src http://127.0.0.1:18765; object-src 'none'; base-uri 'self'",
            },
            injectTo: "head",
          },
        ];
      },
    },
  ],
  server: {
    host: "127.0.0.1",
    port: 15173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:18765" },
  },
  build: {
    outDir: "dist",
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: "graph", test: /node_modules\/cytoscape/ },
            {
              name: "react",
              test: /node_modules\/(react|react-dom|scheduler)\//,
            },
          ],
        },
      },
    },
  },
});
