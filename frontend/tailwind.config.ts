import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "Segoe UI",
          "Microsoft YaHei",
          "sans-serif"
        ]
      },
      boxShadow: {
        panel: "0 1px 0 rgba(15, 23, 42, 0.06)"
      }
    }
  },
  plugins: []
} satisfies Config;
