/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'Inter',
          'ui-sans-serif',
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'sans-serif',
        ],
        mono: [
          'SFMono-Regular',
          'Menlo',
          'Monaco',
          'Consolas',
          'Liberation Mono',
          'monospace',
        ],
      },
      colors: {
        paper: '#fafaf7',
        ink: '#080808',
        mutedInk: '#4a4a46',
        chalk: '#f5f5ef',
      },
      boxShadow: {
        card: '0 24px 80px rgba(0, 0, 0, 0.12)',
        hard: '10px 10px 0 rgba(8, 8, 8, 0.12)',
      },
    },
  },
  plugins: [],
}
