/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './performance_analyzer/analyzer_app/templates/**/*.html',
    './performance_analyzer/analyzer_app/**/*.py',
  ],
  safelist: [
    'rotate-180',
  ],
  theme: {
    extend: {
      colors: {
        slatebrand: {
          50: '#f6f8fb',
          100: '#e9eef5',
          200: '#d6e0eb',
          300: '#c1d0e0',
          500: '#3d5f8a',
          700: '#2f4765',
          900: '#1d2a3a',
        },
      },
      fontFamily: {
        sans: ['Segoe UI', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 10px 24px rgba(26, 46, 66, 0.12)',
      },
    },
  },
  plugins: [require('@tailwindcss/typography')],
};
