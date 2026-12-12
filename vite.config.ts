// The shared Vite configuration registers TanStack Start, React, Tailwind, and Nitro.
import { defineConfig } from "@lovable.dev/vite-tanstack-config";

export default defineConfig({
  ...(process.env["VERCEL"] === "1" ? { nitro: { preset: "vercel" } } : {}),
  tanstackStart: {
    // Use the application server entry for SSR and the same-origin API proxy.
    server: { entry: "server" },
  },
});
