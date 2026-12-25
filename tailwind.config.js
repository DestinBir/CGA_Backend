/** Build-time only. Output: static/dist/app.css and static/dist/public.css */
module.exports = {
  darkMode: 'class',
  content: ['./templates/**/*.html', './static/js/**/*.js', './**/templatetags/*.py', './**/forms.py',
    './apps/**/*.py', '!./node_modules/**', '!./env/**', '!./staticfiles/**'],
  
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans Variable"', 'system-ui', 'sans-serif'],
        display: ['"Outfit Variable"', 'system-ui', 'sans-serif'],
      },
      colors: {
        cga: { gold: '#D4A017', 'gold-light': '#F5E6BB', 'gold-dark': '#B8860B', dark: '#0F172A', darker: '#0B1120' },
      },
      boxShadow: {
        panel: '0 20px 45px -24px rgba(15, 23, 42, 0.25)',
        'panel-lg': '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
        gold: '0 4px 14px -2px rgba(212, 160, 23, 0.3)',
      },
    },
  },
};
