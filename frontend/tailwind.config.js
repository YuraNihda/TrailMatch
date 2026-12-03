/** TrailMatch design tokens (from the Figma mockups: light layout, navy + olive accents). */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { DEFAULT: "#092B4E", 600: "#0E3A66", 50: "#E8EEF5" },
        olive: { DEFAULT: "#5F6620", 600: "#4E5419", 100: "#EEF0DC" },
        mist: "#F1F4F9",
        track: "#E4E7EE",
        star: "#F2B33D",
        ink: "#16181D",
        // legacy aliases still used by a few helpers
        panel: "#F1F4F9",
        accent: "#092B4E",
      },
      fontFamily: {
        sans: ["Open Sans", "Noto Sans", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        display: ["Open Sans", "Noto Sans", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        card: "0 4px 18px rgba(9, 43, 78, 0.14)",
        soft: "0 2px 10px rgba(9, 43, 78, 0.08)",
      },
    },
  },
  plugins: [],
};
