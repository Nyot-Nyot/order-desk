import type { Config } from "tailwindcss";
import { heroui } from "@heroui/react";

const config: Config = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
    "./node_modules/@heroui/theme/dist/**/*.{js,ts,jsx,tsx}",
    "./node_modules/@heroui/**/theme/dist/**/*.{js,ts,jsx,tsx}",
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
      layout: {
        radius: {
          small: "8px",
          medium: "12px",
          large: "16px",
        },
        borderWidth: {
          small: "1px",
          medium: "1px",
          large: "2px",
        },
      },
      themes: {
        light: {
          colors: {
            background: "#F4F6F9",
            foreground: "#0F172A",
            content1: {
              DEFAULT: "#FFFFFF",
              foreground: "#0F172A",
            },
            content2: {
              DEFAULT: "#F8FAFC",
              foreground: "#1E293B",
            },
            divider: {
              DEFAULT: "#E2E8F0",
            },
            focus: "#0F4C81",
            primary: {
              50: "#EEF5FC",
              100: "#D7E8F7",
              200: "#B1D1EF",
              300: "#7CB1E3",
              400: "#408AD1",
              500: "#0F4C81",
              600: "#0D4270",
              700: "#0B365C",
              800: "#092B49",
              900: "#072139",
              DEFAULT: "#0F4C81",
              foreground: "#FFFFFF",
            },
            success: {
              50: "#ECFDF5",
              100: "#D1FAE5",
              500: "#15803D",
              DEFAULT: "#15803D",
              foreground: "#FFFFFF",
            },
            warning: {
              50: "#FFFBEB",
              100: "#FEF3C7",
              500: "#B45309",
              DEFAULT: "#B45309",
              foreground: "#FFFFFF",
            },
            danger: {
              50: "#FEF2F2",
              100: "#FEE2E2",
              500: "#B91C1C",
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
