// Applies the saved/OS theme before first paint (kept external for the CSP: script-src 'self').
try {
  var t = localStorage.getItem('aic.theme');
  if (t === 'dark' || (!t && matchMedia('(prefers-color-scheme: dark)').matches)) {
    document.documentElement.classList.add('dark');
  }
} catch (e) {}
