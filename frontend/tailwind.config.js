/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#0EA5E9",
          dark: "#0284C7",
          pale: "#E0F2FE"
        }
      },
      fontFamily: {
        sans: ["Inter", "sans-serif"]
      },
      keyframes: {
        "fade-rise": {
          "0%": {
            opacity: "0",
            transform: "translateY(10px)"
          },
          "100%": {
            opacity: "1",
            transform: "translateY(0)"
          }
        }
      },
      animation: {
        "fade-rise": "fade-rise 0.45s ease-out"
      },
      boxShadow: {
        panel: "0 20px 60px rgba(14, 165, 233, 0.12)"
      }
    }
  },
  plugins: []
}
