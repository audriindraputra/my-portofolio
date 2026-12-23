// Apply a saved theme before first paint so the page never flashes the wrong colours.
// Loaded as a blocking <script> in <head> (not inline) so the Content-Security-Policy
// can forbid inline scripts entirely.
try {
  const theme = localStorage.getItem("theme");
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
} catch (_) {
  // Storage can be blocked (private mode); the OS theme applies instead.
}
