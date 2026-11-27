const theme = document.querySelector('#theme');
const locale = document.querySelector('#locale');
const savedTheme = document.cookie.split('; ').find(value => value.startsWith('devhub_theme='))?.split('=')[1];
if (['light', 'dark', 'system'].includes(savedTheme)) document.documentElement.dataset.theme = savedTheme;
if (theme) {
  theme.value = ['light', 'dark', 'system'].includes(document.documentElement.dataset.theme) ? document.documentElement.dataset.theme : 'system';
  theme.addEventListener('change', () => { location.assign('/theme/' + encodeURIComponent(theme.value)); });
}
if (locale) locale.addEventListener('change', () => { location.assign('/locale/' + encodeURIComponent(locale.value)); });
