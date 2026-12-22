import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        surface: {
          canvas: "#F4F6FA",
          card: "#FFFFFF",
          border: "#E2E8F0",
        },
        brand: {
          50: "#EEF2FF",
          100: "#E0E7FF",
          500: "#6366F1",
          600: "#4F46E5",
          700: "#4338CA",
        },
        accent: {
          50: "#F0FDFA",
          100: "#CCFBF1",
          500: "#14B8A6",
          600: "#0D9488",
          700: "#0F766E",
        },
        navy: {
          800: "#1E2F4D",
          900: "#17243B",
          950: "#0B1120",
        },
      },
      borderRadius: {
        card: "14px",
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(23, 36, 59, 0.04), 0 1px 3px -1px rgba(23, 36, 59, 0.03)",
        elevated: "0 8px 24px -6px rgba(23, 36, 59, 0.08), 0 2px 6px -2px rgba(23, 36, 59, 0.04)",
      },
    },
  },
  plugins: [],
};

export default config;
