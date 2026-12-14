(() => {
  const status = document.getElementById('messageStatus');
  if (!status) return;
  const serviceOrigin = 'http://127.0.0.1:5000';
  if (![serviceOrigin, 'http://localhost:5000'].includes(location.origin)) {
    const link = document.createElement('a');
    link.href = serviceOrigin + '/student-dashboard';
    link.textContent = 'Open the connected dashboard to view sent notes and teacher replies.';
    status.append(link);
    return;
  }
  document.querySelectorAll('.contactTeacherBtn, .dropdown a').forEach(link => {
    if (link.href === serviceOrigin + '/contact') link.href = '/contact';
  });
  const params = new URLSearchParams(location.search);
  if (params.get('folder') === 'sent') document.getElementById('sentBtn').click();
  let busy = false;
  function render(folder, notes, declines = []) {
    const panel = document.getElementById(folder + 'Messages');
    panel.classList.add('message-list');
    panel.replaceChildren();
    if (!notes.length && !declines.length) {
      const empty = document.createElement('div');
      empty.className = 'empty';
      const title = document.createElement('h3');
      title.textContent = folder === 'sent' ? 'No sent messages yet' : 'No received messages yet';
      empty.append(title); panel.append(empty); return;
    }
    for (const application of declines) {
      const article = document.createElement('article');
      article.className = 'student-note';
      const title = document.createElement('h3');
      title.textContent = 'Transfer request declined';
      const details = document.createElement('p');
      details.textContent = application.transfer_institution + ' · ' + application.equivalent_course;
      article.append(title, details);
      if (application.comments) {
        const comments = document.createElement('p');
        comments.textContent = 'Teacher’s notes: ' + application.comments;
        article.append(comments);
      }
      panel.append(article);
    }
    for (const note of notes) {
      const article = document.createElement('article'); article.className = 'student-note';
      const title = document.createElement('h3'); title.textContent = note.subject;
      const meta = document.createElement('small');
      meta.textContent = (folder === 'sent' ? 'To ' : 'From ') + note.recipient_name + ' · ' + new Date(note.created * 1000).toLocaleString();
      const body = document.createElement('p'); body.textContent = note.body;
      article.append(title, meta, body);
      if (folder === 'sent') { const state = document.createElement('small'); state.textContent = note.read_at ? 'Opened by teacher' : 'Sent to teacher inbox'; article.append(state); }
      const link = document.createElement('a');
      link.href = '/contact/' + (note.note_id || note.id);
      link.className = 'conversation-link';
      link.textContent = 'Open conversation';
      article.append(link);
      panel.append(article);
    }
  }
  function renderRequests(applications) {
    const panel = document.getElementById('requestsMessages');
    if (!panel) return;
    panel.replaceChildren();
    if (!applications.length) {
      const empty = document.createElement('div');
      empty.className = 'empty';
      const title = document.createElement('h3');
      title.textContent = 'No submitted requests yet';
      const text = document.createElement('p');
      text.textContent = 'Send a transient application from Transfer Explorer. Requests sent from this browser before you signed in are added to your account.';
      empty.append(title, text);
      panel.append(empty);
      return;
    }
    for (const application of applications) {
      const item = document.createElement('article');
      item.className = 'request-item';
      const title = document.createElement('h3');
      title.textContent = 'Transfer request';
      const badge = document.createElement('span');
      badge.className = 'request-badge request-' + application.status;
      badge.textContent = application.status === 'accepted' ? 'Approved' : application.status === 'declined' ? 'Declined' : 'Submitted · Pending';
      const details = document.createElement('p');
      details.textContent = application.transfer_institution + ' · ' + application.equivalent_course;
      const date = document.createElement('p');
      date.textContent = 'Submitted ' + application.request_date;
      item.append(title, badge, details, date);
      if (application.comments) {
        const comments = document.createElement('p');
        comments.textContent = 'Teacher’s notes: ' + application.comments;
        item.append(comments);
      }
      if (application.status === 'accepted' && application.download_ready) {
        const instructions = document.createElement('p');
        instructions.textContent = 'Preview the signed form, then download it and add your signature if it is missing. Attach the signed PDF to your email to the Registrar.';
        const actions = document.createElement('div');
        actions.className = 'request-actions';
        const download = document.createElement('a');
        download.href = '/student-applications/' + application.id + '/download';
        download.textContent = 'Download PDF';
        const preview = document.createElement('a');
        preview.href = download.href + '?preview=1';
        preview.target = '_blank';
        preview.rel = 'noopener';
        preview.textContent = 'Preview PDF';
        preview.setAttribute('aria-label', 'Preview PDF in a new tab');
        const email = document.createElement('a');
        email.href = 'mailto:registrar@ut.edu?subject=Transient%20credit%20request';
        email.textContent = 'Email Registrar';
        actions.append(preview, download, email);
        item.append(instructions, actions);
      } else {
        const next = document.createElement('p');
        next.textContent = application.status === 'accepted'
          ? 'Your teacher needs to add their signature before the PDF is available.'
          : application.status === 'declined'
          ? 'Read your teacher’s notes or contact them before submitting a new request.'
          : 'Your request is waiting for teacher review. The signed PDF will be available after approval.';
        item.append(next);
      }
      panel.append(item);
    }
  }
  let csrf = '';
  const account = document.createElement('p');
  account.className = 'student-account';
  status.before(account);
  async function accountAction(path, form) {
    const body = new FormData(form || undefined);
    body.append('csrf', csrf);
    const response = await fetch(path, {method: 'POST', body});
    const result = await response.json().catch(() => ({}));
    if (result.csrf) csrf = result.csrf;
    if (!response.ok) throw new Error(result.error || 'Could not complete that. Try again.');
    return result;
  }
  function renderAccount(email) {
    // Rebuild only on change so the 15-second refresh never steals keyboard focus.
    if (account.dataset.email === (email || '')) return;
    account.dataset.email = email || '';
    account.replaceChildren();
    account.hidden = !email;
    if (!email) return;
    account.append('Signed in as ' + email + ' ');
    const out = document.createElement('button');
    out.type = 'button';
    out.textContent = 'Sign out';
    out.onclick = async () => { try { await accountAction('/student/logout'); } finally { refresh(); } };
    account.append(out);
  }
  function renderSignIn() {
    const panel = document.getElementById('requestsMessages');
    if (!panel || panel.querySelector('.student-signin')) return;
    const form = document.createElement('form');
    form.className = 'compose-form student-signin';
    form.innerHTML = '<h3>Sign in to track your requests</h3>'
      + '<p>We email a 6-digit code to your @spartans.ut.edu address. No password needed.</p>'
      + '<label>Student email <input type="email" name="email" autocomplete="email" required maxlength="100" placeholder="name@spartans.ut.edu"></label>'
      + '<label hidden>Code from your email <input name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="123456"></label>'
      + '<div class="request-actions"><button type="submit" value="code">Email me a code</button><button type="submit" value="verify" hidden>Sign in</button></div>'
      + '<p class="compose-status" role="status" aria-live="polite"></p>';
    const note = form.querySelector('[role=status]');
    const codeLabel = form.querySelector('label[hidden]');
    const [sendButton, verifyButton] = form.querySelectorAll('button');
    // Enter in the code box should sign in, not send another code.
    form.elements.code.onkeydown = event => { if (event.key === 'Enter') { event.preventDefault(); verifyButton.click(); } };
    form.onsubmit = async event => {
      event.preventDefault();
      const verifying = event.submitter?.value === 'verify';
      sendButton.disabled = verifyButton.disabled = true;
      note.textContent = verifying ? 'Checking your code…' : 'Sending your code…';
      try {
        if (verifying) { await accountAction('/student/verify', form); form.remove(); refresh(); return; }
        const result = await accountAction('/student/code', form);
        codeLabel.hidden = verifyButton.hidden = false;
        sendButton.textContent = 'Send a new code';
        note.textContent = 'Code sent to ' + result.email + '. It expires in 10 minutes. Check your junk folder if it does not arrive.';
        form.elements.code.value = '';
        form.elements.code.focus();
      } catch (error) { note.textContent = error.message; }
      finally { sendButton.disabled = verifyButton.disabled = false; }
    };
    panel.replaceChildren(form);
  }
  async function refresh() {
    if (busy) return;
    busy = true;
    try {
      const [response, applicationsResponse, accountResponse] = await Promise.all([
        fetch('/api/student-notes', {cache:'no-store'}),
        fetch('/api/student-applications', {cache:'no-store'}),
        fetch('/api/student-account', {cache:'no-store'})
      ]);
      if (!response.ok || !accountResponse.ok || (!applicationsResponse.ok && applicationsResponse.status !== 401)) throw new Error();
      const data = await response.json();
      const me = await accountResponse.json();
      csrf = me.csrf;
      renderAccount(me.email);
      const applications = applicationsResponse.ok ? (await applicationsResponse.json()).applications : [];
      if (applicationsResponse.status === 401) renderSignIn();
      else renderRequests(applications);
      render('sent', data.sent);
      render('received', data.received, applications.filter(application => application.status === 'declined'));
      status.textContent = params.get('sent') ? 'Your note was sent to the teacher’s inbox.' : 'Requests and messages refresh automatically while this page is open.';
    } catch { status.textContent = 'Could not load messages. Check that the teacher app is running and refresh.'; }
    finally { busy = false; }
  }
  document.addEventListener('phantom-message-sent', refresh);
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 15000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();