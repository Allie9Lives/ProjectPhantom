(() => {
  // The department app (TeacherEndUI). Local copies run on port 5000. A hosted copy is set in phantom-config.js.
  const configured = String(window.PHANTOM_DEPARTMENT_ORIGIN || '').trim().replace(/\/+$/, '');
  const reviewOrigin = configured || (['localhost', '127.0.0.1'].includes(location.hostname)
    ? location.protocol + '//' + location.hostname + ':5000'
    : '');
  window.phantomDepartmentOrigin = reviewOrigin;
  const heading = document.getElementById('mail-heading');
  const creditDots = document.querySelectorAll('[data-credit-unread]');
  const messageDots = document.querySelectorAll('[data-message-unread]');
  if (!heading && !creditDots.length) return;

  const seenKey = 'phantom.student-dashboard-seen';
  let seen = new Set();
  let applications = [], received = [], sent = [];
  let requestState = 'loading', inboxState = 'loading', currentFolder = '';
  let notesRequest, pending = false, lastView = '', conversationVersion = 0;
  let account = { email: null, csrf: '' };

  function loadSeen() {
    try {
      const saved = JSON.parse(localStorage.getItem(seenKey));
      if (Array.isArray(saved)) seen = new Set(saved);
    } catch {
      // Keep read state in memory when storage is unavailable.
    }
  }

  const decisionKey = item => 'decision:' + [item.id, item.status, item.reviewed_at].join(':');
  const messageKey = note => 'note:' + [note.note_id, note.id, note.created].join(':');

  function render() {
    const decisions = applications.filter(item => item.status === 'accepted' || item.status === 'declined');
    const opened = currentFolder === 'updates' ? decisions.map(decisionKey) : currentFolder === 'inbox' ? received.map(messageKey) : [];
    if (opened.some(key => !seen.has(key))) {
      for (const key of opened) seen.add(key);
      try { localStorage.setItem(seenKey, JSON.stringify([...seen])); } catch { /* In-memory read state still applies. */ }
    }
    for (const dot of creditDots) {
      dot.hidden = !decisions.some(item => !seen.has(decisionKey(item))) &&
        (!dot.hasAttribute('data-dashboard-unread') || !received.some(item => !seen.has(messageKey(item))));
    }
    for (const dot of messageDots) dot.hidden = !received.some(item => !seen.has(messageKey(item)));
    if (!heading) return;

    const isUpdates = currentFolder === 'updates';
    const items = isUpdates ? applications : currentFolder === 'sent' ? sent : received;
    const state = isUpdates ? requestState : inboxState;
    renderAccount();
    const signature = JSON.stringify([currentFolder, state, items]);
    if (signature === lastView) return;
    lastView = signature;
    const list = document.getElementById('dashboard-items');
    list.hidden = !items.length;
    heading.textContent = { inbox: 'Inbox', sent: 'Sent', updates: 'Sent applications' }[currentFolder];
    const empty = document.getElementById('mail-status').parentElement;
    empty.hidden = items.length > 0;

    if (items.length) {
      list.replaceChildren(...items.map(item => isUpdates ? requestCard(item) : messageCard(item)));
      return;
    }
    list.replaceChildren();
    if (isUpdates && state === 'signin') {
      empty.hidden = true;
      list.hidden = false;
      list.replaceChildren(signInForm());
      return;
    }
    const headingText = { inbox: 'Your inbox is empty', sent: 'No sent messages', updates: 'No requests yet' };
    const detailText = {
      inbox: 'Replies from your department will appear here.',
      sent: 'Messages you send to the department will appear here.',
      updates: 'Requests you send to the department from this browser will appear here.'
    };
    document.getElementById('mail-status').textContent = {
      loading: 'Loading…', error: 'Could not load this folder'
    }[state] || headingText[currentFolder];
    document.getElementById('mail-description').textContent = {
      loading: '',
      error: reviewOrigin
        ? 'Check that the department review service is running.'
        : 'This site is not connected to the department review app yet. Use the local version of Phantom to check updates.'
    }[state] ?? detailText[currentFolder];
  }

  function element(tag, text, className) {
    const content = document.createElement(tag);
    content.textContent = text;
    if (className) content.className = className;
    return content;
  }

  async function accountAction(path, form) {
    const body = new FormData(form || undefined);
    body.set('csrf', account.csrf);
    const response = await fetch(reviewOrigin + path, { method: 'POST', credentials: 'include', body });
    const result = await response.json().catch(() => ({}));
    if (result.csrf) account.csrf = result.csrf;
    if (response.status === 403) throw new Error('This form expired. Reload the page and try again.');
    if (!response.ok) throw new Error(result.error || 'Could not complete that. Try again.');
    return result;
  }

  function renderAccount() {
    const line = document.getElementById('student-account');
    if (!line || line.dataset.email === (account.email || '')) return;
    line.dataset.email = account.email || '';
    line.replaceChildren();
    line.hidden = !account.email;
    if (!account.email) return;
    const out = element('button', 'Sign out', 'student-thread-link');
    out.type = 'button';
    out.addEventListener('click', async () => {
      try { await accountAction('/student/logout'); } catch { /* Refresh shows the real state. */ }
      account.email = null;
      lastView = '';
      refresh();
    });
    line.append(element('span', 'Signed in as ' + account.email), out);
  }

  function signInForm() {
    const form = element('form', '', 'student-signin');
    form.innerHTML = '<h3>Sign in to see your credit updates</h3>'
      + '<p>We email a 6-digit code to your @spartans.ut.edu address. No password needed.</p>'
      + '<label>Student email <input type="email" name="email" autocomplete="email" required maxlength="100" placeholder="name@spartans.ut.edu"></label>'
      + '<label hidden>Code from your email <input name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="123456"></label>'
      + '<div class="student-update-actions"><button class="action-link red-button" type="submit" value="code">Email me a code</button>'
      + '<button class="action-link red-button" type="submit" value="verify" hidden>Sign in</button></div>'
      + '<p role="status" aria-live="polite"></p>';
    const note = form.querySelector('[role=status]');
    const codeLabel = form.querySelector('label[hidden]');
    const [sendButton, verifyButton] = form.querySelectorAll('button');
    form.elements.code.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); verifyButton.click(); }
    });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const verifying = event.submitter?.value === 'verify';
      sendButton.disabled = verifyButton.disabled = true;
      note.textContent = verifying ? 'Checking your code…' : 'Sending your code…';
      try {
        if (!account.csrf) await refreshAccount();
        if (verifying) {
          const result = await accountAction('/student/verify', form);
          account.email = result.email;
          requestState = 'loading';
          lastView = '';
          await refresh();
          return;
        }
        const result = await accountAction('/student/code', form);
        codeLabel.hidden = verifyButton.hidden = false;
        sendButton.textContent = 'Send a new code';
        note.textContent = 'Code sent to ' + result.email + '. It expires in 10 minutes. Check your junk folder if it does not arrive.';
        form.elements.code.value = '';
        form.elements.code.focus();
      } catch (error) {
        note.textContent = error.message;
      } finally {
        sendButton.disabled = verifyButton.disabled = false;
      }
    });
    return form;
  }

  async function refreshAccount() {
    try {
      const response = await fetch(reviewOrigin + '/api/student-account', { credentials: 'include' });
      if (response.ok) account = await response.json();
    } catch { /* The folders show the connection error. */ }
  }

  function requestCard(item) {
    const card = element('article', '', 'student-update-card');
    const label = { accepted: 'Approved', declined: 'Declined', pending: 'Pending department review' }[item.status];
    card.append(element('h3', item.transfer_institution),
      element('p', item.equivalent_course),
      element('p', label, 'student-update-status ' + item.status));
    if (item.request_date) card.append(element('p', 'Sent ' + item.request_date));
    if (item.comments) card.append(element('p', 'Department notes: ' + item.comments));
    if (item.status === 'accepted' && item.download_ready) {
      const actions = element('div', '', 'student-update-actions');
      const path = reviewOrigin + '/student-applications/' + item.id + '/download';
      const preview = element('a', 'Preview PDF');
      preview.href = path + '?preview=1';
      preview.target = '_blank';
      preview.rel = 'noopener';
      const download = element('a', 'Download approved PDF', 'action-link red-button');
      download.href = path;
      const email = element('a', 'Open Registrar email draft');
      email.href = 'mailto:registrar@ut.edu?subject=Approved%20transient%20credit%20request';
      actions.append(preview, download, email);
      card.append(element('p', 'Download the approved PDF and add your student signature if needed. From your university email, attach the signed form and send it to registrar@ut.edu.'), actions);
    }
    return card;
  }

  function messageCard(note) {
    const card = element('article', '', 'student-update-card');
    const conversation = element('button', 'Open conversation', 'student-thread-link');
    conversation.type = 'button';
    conversation.addEventListener('click', () => openConversation(note.note_id || note.id));
    card.append(element('h3', note.subject), element('p', note.recipient_name), element('p', note.body, 'student-note-body'), conversation);
    return card;
  }

  async function openConversation(id) {
    const dialog = document.getElementById('conversation-dialog');
    const back = document.getElementById('back-to-messages');
    const form = document.getElementById('reply-form');
    const submit = form.querySelector('button[type="submit"]');
    const version = ++conversationVersion;
    const status = document.getElementById('conversation-status');
    const messages = document.getElementById('conversation-messages');
    const title = document.getElementById('conversation-title');
    const url = reviewOrigin + '/contact/' + id;
    const options = { credentials: 'include', headers: { Accept: 'application/json' } };
    let conversation;
    form.reset();
    submit.disabled = false;
    form.hidden = true;
    form.onsubmit = null;
    title.textContent = 'Conversation';
    messages.replaceChildren();
    status.textContent = '';
    back.textContent = currentFolder === 'sent' ? '← Back to sent' : '← Back to inbox';
    dialog.showModal();

    function showConversation(result) {
      conversation = result;
      title.textContent = result.subject;
      messages.replaceChildren(...result.messages.map(message => {
        const card = element('article', '', 'student-update-card');
        card.append(element('h3', message.sender === 'student' ? 'You' : result.department),
          element('p', message.body, 'student-note-body'));
        return card;
      }));
    }

    status.textContent = 'Loading conversation…';
    try {
      const response = await fetch(url, options);
      if (!response.ok) throw new Error('Could not open this conversation.');
      const result = await response.json();
      if (!dialog.open || version !== conversationVersion) return;
      showConversation(result);
      form.hidden = false;
      status.textContent = '';
    } catch (error) {
      if (version === conversationVersion) status.textContent = error.message || 'Could not open this conversation.';
      return;
    }

    form.onsubmit = async event => {
      event.preventDefault();
      submit.disabled = true;
      status.textContent = 'Sending reply…';
      try {
        const body = new FormData(form);
        body.set('csrf', conversation.csrf);
        body.set('nonce', conversation.nonce);
        const response = await fetch(url, { ...options, method: 'POST', body });
        if (response.status === 403) throw new Error('Your session expired. Reopen the conversation to try again.');
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not send your reply.');
        if (dialog.open && version === conversationVersion) {
          showConversation(result);
          form.reset();
          status.textContent = 'Reply sent.';
        }
        await refreshNotes();
      } catch (error) {
        if (version === conversationVersion) status.textContent = error.message || 'Could not send your reply.';
      } finally {
        if (version === conversationVersion) submit.disabled = false;
      }
    };
  }

  async function refreshNotes() {
    if (!notesRequest) {
      notesRequest = (async () => {
        try {
          const response = await fetch(reviewOrigin + '/api/student-notes', { credentials: 'include' });
          if (!response.ok) throw new Error();
          ({ received, sent } = await response.json());
          inboxState = 'ready';
        } catch {
          inboxState = 'error';
          received = [];
          sent = [];
        } finally {
          notesRequest = null;
          render();
        }
      })();
    }
    return notesRequest;
  }

  async function refresh() {
    if (pending || !reviewOrigin) return;
    pending = true;
    try {
      await Promise.all([refreshNotes(), refreshAccount(), (async () => {
        try {
          const response = await fetch(reviewOrigin + '/api/student-applications', { credentials: 'include' });
          if (response.status === 401) {
            requestState = 'signin';
            applications = [];
            return;
          }
          if (!response.ok) throw new Error();
          ({ applications } = await response.json());
          requestState = 'ready';
        } catch {
          requestState = 'error';
          applications = [];
        }
      })()]);
    } finally {
      pending = false;
      render();
    }
  }

  loadSeen();
  if (heading) {
    const buttons = document.querySelectorAll('[data-folder]');
    function showFolder(folder) {
      currentFolder = folder;
      for (const button of buttons) {
        button.setAttribute('aria-pressed', String(button.dataset.folder === folder));
      }
      render();
    }
    for (const button of buttons) button.addEventListener('click', () => showFolder(button.dataset.folder));
    if (!reviewOrigin) requestState = inboxState = 'error';
    showFolder({ '#credit-updates': 'updates', '#sent': 'sent' }[location.hash] || 'inbox');
    document.getElementById('back-to-messages').addEventListener('click', () => {
      document.getElementById('conversation-dialog').close();
    });

    const dialog = document.getElementById('message-dialog');
    const form = document.getElementById('message-form');
    const submit = form.querySelector('button[type="submit"]');
    const feedback = document.getElementById('compose-status');
    let csrf, nonce;
    document.getElementById('compose-message').addEventListener('click', async () => {
      const emailField = form.elements.student_email;
      if (account.email) emailField.value = account.email;
      emailField.readOnly = Boolean(account.email);
      dialog.showModal();
      if (csrf) return;
      feedback.textContent = 'Loading department contacts…';
      try {
        await notesRequest;
        if (!reviewOrigin) throw new Error();
        const response = await fetch(reviewOrigin + '/contact', {
          credentials: 'include', headers: { Accept: 'application/json' }
        });
        if (!response.ok) throw new Error();
        const result = await response.json();
        csrf = result.csrf;
        nonce = result.nonce;
        form.elements.teacher.replaceChildren(...result.teachers.map(teacher => new Option(teacher.name, teacher.username)));
        submit.disabled = !result.teachers.length;
        feedback.textContent = result.teachers.length ? '' : 'No department contacts are available.';
      } catch {
        feedback.textContent = 'Could not load department contacts. Close this window and try again.';
      }
    });
    document.getElementById('close-message').addEventListener('click', () => dialog.close());
    form.addEventListener('submit', async event => {
      event.preventDefault();
      submit.disabled = true;
      feedback.textContent = 'Sending…';
      try {
        const body = new FormData(form);
        body.set('csrf', csrf);
        body.set('nonce', nonce);
        const response = await fetch(reviewOrigin + '/contact', {
          method: 'POST', credentials: 'include', headers: { Accept: 'application/json' }, body
        });
        if (response.status === 403) {
          csrf = null;
          throw new Error('Your session expired. Close and reopen this window to try again.');
        }
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not send the message.');
        nonce = result.nonce;
        form.elements.subject.value = '';
        if (!account.email) form.elements.student_email.value = form.elements.student_email.value.trim();
        form.elements.note.value = '';
        feedback.textContent = '';
        dialog.close();
        showFolder('sent');
        document.getElementById('dashboard-feedback').textContent = 'Message sent to the department inbox.';
        await refreshNotes();
      } catch (error) {
        feedback.textContent = error.message || 'Could not send your message.';
      } finally {
        submit.disabled = !csrf;
      }
    });
  }

  window.addEventListener('storage', event => {
    if (event.key === seenKey) {
      loadSeen();
      render();
    }
  });
  window.addEventListener('pageshow', refresh);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  refresh();
  if (reviewOrigin) setInterval(() => { if (!document.hidden) refresh(); }, 15000);
})();
