/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eefafa',
          100: '#d4f2f2',
          200: '#ace4e4',
          300: '#74d0d0',
          400: '#35b4b4',
          500: '#0ea5a4',
          600: '#0d8285',
          700: '#10676b',
          800: '#135256',
          900: '#144448',
          950: '#07272b',
        },
        navy: {
          800: '#142d4c',
          900: '#0f233c',
          950: '#091627',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
