/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // NEXORA brand colors
        neon: {
          cyan:   "#00d4ff",
          purple: "#7b5ea7",
          green:  "#00ff88",
          orange: "#ff6b35",
          gold:   "#ffd700",
        },
        bg: {
          base:    "#020408",
          surface: "#070d14",
          elevated:"#0a1520",
          card:    "#0c1826",
        },
      },
      fontFamily: {
        sans:  ["var(--font-inter)", "system-ui", "sans-serif"],
        mono:  ["var(--font-mono)", "Consolas", "monospace"],
      },
      boxShadow: {
        "neon-cyan":   "0 0 20px rgba(0, 212, 255, 0.3)",
        "neon-purple": "0 0 20px rgba(123, 94, 167, 0.3)",
        "neon-green":  "0 0 20px rgba(0, 255, 136, 0.3)",
        "neon-orange": "0 0 20px rgba(255, 107, 53, 0.3)",
      },
      borderColor: {
        DEFAULT: "rgba(0, 212, 255, 0.15)",
      },
      animation: {
        "fade-in":     "fadeIn 0.3s ease forwards",
        "fade-in-up":  "fadeInUp 0.4s ease forwards",
        "pulse-glow":  "pulseGlow 2s ease-in-out infinite",
        "scan":        "scan 3s linear infinite",
      },
      keyframes: {
        fadeIn: {
          "0%":   { opacity: 0 },
          "100%": { opacity: 1 },
        },
        fadeInUp: {
          "0%":   { opacity: 0, transform: "translateY(16px)" },
          "100%": { opacity: 1, transform: "translateY(0)" },
        },
        pulseGlow: {
          "0%, 100%": { boxShadow: "0 0 8px rgba(0, 212, 255, 0.4)" },
          "50%":      { boxShadow: "0 0 20px rgba(0, 212, 255, 0.8)" },
        },
        scan: {
          "0%":   { transform: "translateY(-100%)" },
          "100%": { transform: "translateY(100vh)" },
        },
      },
    },
  },
  plugins: [
    require("@tailwindcss/typography"),
    require("tailwindcss-animate"),
  ],
};
