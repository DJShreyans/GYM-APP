/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      colors: {
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        'surface-2': 'var(--surface-2)',
        accent: 'var(--accent)',
        'on-accent': 'var(--on-accent)',
        text: 'var(--text)',
        muted: 'var(--muted)',
        success: 'var(--success)',
        warning: 'var(--warning)',
        'warning-amber': 'var(--warning-amber)',
        danger: 'var(--danger)',
        info: 'var(--info)',
      },
      borderRadius: {
        card: '14px',
      },
    },
  },
  plugins: [],
};
