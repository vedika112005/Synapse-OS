import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./pages/**/*.{ts,tsx}",
    "./src/**/*.{ts,tsx}"
  ],
  theme: {
    extend: {
      colors: {
        background: "#ffffff",
        foreground: "#020617",
        primary: {
          DEFAULT: "#10b981", // emerald-500
          foreground: "#f9fafb"
        }
      }
    }
  },
  plugins: [require("tailwindcss-animate")]
};

export default config;

