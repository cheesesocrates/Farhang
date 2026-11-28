import { defineConfig } from "astro/config";

// Static output: Vercel serves dist/ with no server code.
export default defineConfig({
  output: "static",
  devToolbar: { enabled: false },
});
