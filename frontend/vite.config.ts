import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// O .env fica na raiz do repositório.
export default defineConfig({
  plugins: [react()],
  envDir: "..",
  server: { port: 5173, strictPort: true },
});
