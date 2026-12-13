(() => {
  const $ = id => document.getElementById(id);
  let user;
  async function request(path, data) {
    const response = await fetch(path, {method:data ? 'POST':'GET', credentials:'same-origin', headers:data ? {'Content-Type':'application/json','X-CSRF-Token':user?.csrf || ''}:{},body:data ? JSON.stringify(data):undefined});
    let result;
    try { result = await response.json(); } catch { throw new Error('Sign-in service is unavailable. Please try again.'); }
    if (!response.ok) throw new Error(result.error || 'Sign in failed. Please try again.');
    return result;
  }
  async function refresh() {
    user = (await request('/auth/me')).user;
    if (!user) return;
    if (!user.must_change) {
      if (window.phantomDepartmentOrigin) {
        location.replace(window.phantomDepartmentOrigin + '/');
      } else {
        $('login').hidden = true;
        $('status').textContent = 'Open the local Phantom site to review submitted applications.';
      }
      return;
    }
    $('login').hidden = true; $('setup').hidden = false;
    $('title').textContent = 'Set your password';
    $('intro').textContent = 'Choose your own password before opening staff applications.';
  }
  for (const id of ['login','setup']) $(id).onsubmit = async event => {
    event.preventDefault(); const button = event.submitter; button.disabled = true; $('status').textContent = '';
    try {
      if (id === 'login') {
        await request('/auth/login', {username:$('username').value.trim(),password:$('password').value});
        $('password').value = ''; await refresh();
      } else {
        await request('/auth/password', {current:$('current').value,password:$('new-password').value});
        user = null; $('setup').reset(); $('setup').hidden = true; $('login').hidden = false;
        $('title').textContent = 'Staff sign in'; $('intro').textContent = 'Your password has been updated.';
        $('status').textContent = 'Sign in with your new password.'; $('password').focus();
      }
    } catch(error) { $('status').textContent = error.message; }
    finally { button.disabled = false; }
  };
  refresh().catch(error => { $('status').textContent = error.message; });
})();
