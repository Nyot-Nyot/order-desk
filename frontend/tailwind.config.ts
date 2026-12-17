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
      colors: {
        // Netral dasar (60%)
        background: "#FAFAFA",
        foreground: "#333333",
        content1: {
          DEFAULT: "#FFFFFF",
          foreground: "#333333",
        },
        content2: {
          DEFAULT: "#F8FAFC",
          foreground: "#4A4A4A",
        },
        divider: {
          DEFAULT: "#E5E5E5",
        },
        // Aksen utama (10%) — Hijau Toko
        primary: {
          50: "#E8F5E9",
          100: "#C8E6C9",
          200: "#A5D6A7",
          300: "#81C784",
          400: "#66BB6A",
          500: "#4CAF50",
          600: "#43A047",
          700: "#388E3C",
          800: "#2E7D32",
          900: "#1B5E20",
          DEFAULT: "#2E7D32",
          foreground: "#FFFFFF",
        },
        // Semantik
        success: {
          50: "#E8F5E9",
          100: "#C8E6C9",
          500: "#4CAF50",
          DEFAULT: "#4CAF50",
          foreground: "#FFFFFF",
        },
        warning: {
          50: "#FFF3E0",
          100: "#FFE0B2",
          500: "#F57C00",
          DEFAULT: "#F57C00",
          foreground: "#FFFFFF",
        },
        danger: {
          50: "#FFEBEE",
          100: "#FFCDD2",
          500: "#D32F2F",
          DEFAULT: "#D32F2F",
          foreground: "#FFFFFF",
        },
        focus: "#2E7D32",
      },
      borderRadius: {
        sm: "var(--radius-sm)",
        md: "var(--radius-md)",
        lg: "var(--radius-lg)",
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
            background: "#FAFAFA",
            foreground: "#333333",
            content1: {
              DEFAULT: "#FFFFFF",
              foreground: "#333333",
            },
            content2: {
              DEFAULT: "#F8FAFC",
              foreground: "#4A4A4A",
            },
            divider: {
              DEFAULT: "#E5E5E5",
            },
            focus: "#2E7D32",
            primary: {
              50: "#E8F5E9",
              100: "#C8E6C9",
              200: "#A5D6A7",
              300: "#81C784",
              400: "#66BB6A",
              500: "#4CAF50",
              600: "#43A047",
              700: "#388E3C",
              800: "#2E7D32",
              900: "#1B5E20",
              DEFAULT: "#2E7D32",
              foreground: "#FFFFFF",
            },
            success: {
              50: "#E8F5E9",
              100: "#C8E6C9",
              500: "#4CAF50",
              DEFAULT: "#4CAF50",
              foreground: "#FFFFFF",
            },
            warning: {
              50: "#FFF3E0",
              100: "#FFE0B2",
              500: "#F57C00",
              DEFAULT: "#F57C00",
              foreground: "#FFFFFF",
            },
            danger: {
              50: "#FFEBEE",
              100: "#FFCDD2",
              500: "#D32F2F",
              DEFAULT: "#D32F2F",
              foreground: "#FFFFFF",
            },
          },
        },
      },
    }) as unknown as NonNullable<Config["plugins"]>[number],
  ],
};

export default config;
