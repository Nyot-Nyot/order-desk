import type { Config } from "tailwindcss";
import { heroui } from "@heroui/react";

const config: Config = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
    "./node_modules/@heroui/theme/dist/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "JetBrains Mono", "monospace"],
      },
    },
  },
  darkMode: "class",
  plugins: [
    heroui({
      themes: {
        light: {
          colors: {
            background: "#F8FAFC",
            foreground: "#0F172A",
            primary: {
              DEFAULT: "#0F4C81",
              foreground: "#FFFFFF",
            },
            secondary: {
              DEFAULT: "#475569",
              foreground: "#FFFFFF",
            },
            success: {
              DEFAULT: "#15803D",
              foreground: "#FFFFFF",
            },
            warning: {
              DEFAULT: "#B45309",
              foreground: "#FFFFFF",
            },
            danger: {
              DEFAULT: "#B91C1C",
              foreground: "#FFFFFF",
            },
          },
        },
      },
    }) as unknown as NonNullable<Config["plugins"]>[number],
  ],
};

export default config;
