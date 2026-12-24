/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Dark theme optimized for charts
        chart: {
          bg: '#0a0e17',
          surface: '#131722',
          border: '#2a2e39',
          hover: '#1e222d',
          text: '#d1d4dc',
          'text-secondary': '#787b86',
          'grid': '#1e222d',
          'up': '#26a69a',
          'down': '#ef5350',
          'up-light': 'rgba(38, 166, 154, 0.1)',
          'down-light': 'rgba(239, 83, 80, 0.1)',
        }
      }
    },
  },
  plugins: [],
}
