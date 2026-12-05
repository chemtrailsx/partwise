/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#FFFFFF", 900: "#FFFFFF", 850: "#F4F8F8", 800: "#E9F2F2", 700: "#D5E3E3", 600: "#BDD0D0" },
        mint: { 200: "#004E45", 300: "#007468", 400: "#00665B", 500: "#00C3B4", 600: "#007468", 700: "#005E54" },
        malibu: { 400: "#7C9FFE", 600: "#4B6FE0", 700: "#3A5BC7" },
      },
      fontFamily: { sans: ["Inter", "system-ui", "Segoe UI", "sans-serif"] },
    },
  },
  plugins: [],
};
