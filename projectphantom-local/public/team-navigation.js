(() => {
  const root = document.getElementById('phantom-transfer').shadowRoot;
  const theme = document.createElement('link');
  theme.rel = 'stylesheet'; theme.href = '/phantom-theme.css'; root.append(theme);
  const nav = document.createElement('nav');
  nav.className = 'workspace-nav';
  nav.setAttribute('aria-label', 'Main navigation');
  nav.style.cssText = 'display:flex;gap:18px;flex-wrap:wrap;padding:12px 32px;background:white;border-bottom:1px solid #dce2e8;font-size:14px';
  for (const [label, href] of [['Home', '/'], ['Syllabus review', '/syllabus-review.html'], ['Student dashboard', '/student-dashboard.html'], ['Staff review', '/staff-login.html'], ['Support', '/support.html']]) {
    const link = document.createElement('a'); link.textContent = label; link.href = href;
    link.style.color = '#a02435'; nav.append(link);
  }
  root.querySelector('header').after(nav);
  if (location.hash === '#application') root.getElementById('tab-transient').click();
  if (location.hash === '#review' && !window.phantomDepartmentOrigin) {
    root.querySelector('.account-ear').open = true;
    root.getElementById('account-message').textContent = 'Sign in to open the application review workspace.';
  }
})();
