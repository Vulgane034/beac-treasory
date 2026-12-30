import plugin from "tailwindcss/plugin";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      // Valeurs définies dans src/index.css, en clair et en sombre.
      colors: {
        canvas: "var(--canvas)",
        surface: "var(--surface)",
        ink: "var(--ink)",
        muted: "var(--muted)",
        line: "var(--line)",
        side: "var(--side)",
        "side-active": "var(--side-active)",
        brand: "var(--brand)",
        "on-brand": "var(--on-brand)",
        tint: "var(--tint)",
        "tint-strong": "var(--tint-strong)",
        gold: "#e6b53c",
        reference: "var(--reference)",
        invested: "var(--invested)",
        good: "var(--good)",
        bad: "var(--bad)",
        // Créances : à jour, impayées, douteuses.
        "loan-0": "var(--loan-0)",
        "loan-1": "var(--loan-1)",
        "loan-2": "var(--loan-2)",
      },
      fontFamily: {
        sans: ["Albert Sans Variable", "system-ui", "sans-serif"],
        display: ["Bricolage Grotesque Variable", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [
    // Écran d'ordinateur peu haut (portable) : le menu se resserre pour tenir sans défiler.
    plugin(({ addVariant }) =>
      addVariant("short", "@media (min-width: 768px) and (max-height: 859px)"),
    ),
  ],
};
