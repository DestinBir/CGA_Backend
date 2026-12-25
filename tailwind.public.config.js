/** Public site palette. Build-time only. */
const base = require('./tailwind.config.js');
module.exports = {
  ...base,
  darkMode: 'class',
  safelist: ['errorlist', 'lg:grid-cols-4', 'lg:grid-cols-5'],
  content: ['./templates/website/**/*.html', './templates/accounts/**/*.html', './templates/components/**/*.html',
    './templates/internships/public/**/*.html', './templates/public/**/*.html', './templates/error_base.html', './templates/4*.html', './templates/5*.html',
    './static/js/**/*.js', './apps/website/**/*.py', './apps/accounts/**/*.py', './apps/internships/**/*.py', '!./**/migrations/**'],
  theme: { extend: {
    fontFamily: base.theme.extend.fontFamily,
    colors: { 'cga-gold': '#D4A017', 'cga-gold-dark': '#B98A12', 'cga-dark': '#3A3A3A', 'cga-text': '#1A1A1A', 'cga-light': '#F8F8F8',
      ink: 'rgb(var(--ink) / <alpha-value>)', soft: 'rgb(var(--soft) / <alpha-value>)', faint: 'rgb(var(--faint) / <alpha-value>)',
      line: 'rgb(var(--line) / <alpha-value>)', surface: 'rgb(var(--surface) / <alpha-value>)', mist: 'rgb(var(--mist) / <alpha-value>)',
      raise: 'rgb(var(--raise) / <alpha-value>)', night: 'rgb(var(--night) / <alpha-value>)', gold: 'rgb(var(--gold) / <alpha-value>)', 'gold-text': 'rgb(var(--gold-text) / <alpha-value>)' },
  } },
};
