/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '"Segoe UI"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', '"Cascadia Code"', 'ui-monospace', 'monospace'],
      },
      colors: {
        brand: {
          50: '#eef5fb',
          100: '#d8e8f5',
          500: '#1d4e78',
          600: '#183b56',
          700: '#112c42',
          900: '#0a1926',
        },
      },
    },
  },
  plugins: [],
}
