// Where the department review app (TeacherEndUI) lives.
// Locally both stay empty, so pages use http://<this host>:5000.
// On the hosted site, student pages reach the department app through this site's
// /department address (a rewrite in vercel.json), so its sign-in cookie belongs to this
// site and works in every browser. Staff go to the department app directly.
(() => {
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  const hosted = 'https://projectphantom-production-8fe3c354.up.railway.app';
  window.PHANTOM_DEPARTMENT_ORIGIN = window.PHANTOM_DEPARTMENT_ORIGIN || (local ? '' : location.origin + '/department');
  window.PHANTOM_STAFF_ORIGIN = window.PHANTOM_STAFF_ORIGIN || (local ? '' : hosted);
})();
