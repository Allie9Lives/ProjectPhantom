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
  function render(folder, notes) {
    const panel = document.getElementById(folder + 'Messages');
    panel.classList.add('message-list');
    panel.replaceChildren();
    if (!notes.length) {
      const empty = document.createElement('div');
      empty.className = 'empty';
      const title = document.createElement('h3');
      title.textContent = folder === 'sent' ? 'No sent messages yet' : 'No received messages yet';
      empty.append(title); panel.append(empty); return;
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
      link.textContent = 'Open conversation / Reply';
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
      text.textContent = 'Send a transient application from Transfer Explorer. Use the same browser to see its status here.';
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
        instructions.textContent = 'Download the PDF with your teacher’s signature. Review your details, add your student signature if it is still blank, and send the form to the Office of the Registrar at registrar@ut.edu. The Registrar completes the final approval section.';
        const actions = document.createElement('div');
        actions.className = 'request-actions';
        const download = document.createElement('a');
        download.href = '/student-applications/' + application.id + '/download';
        download.textContent = 'Download PDF';
        const send = document.createElement('button');
        send.type = 'button';
        send.textContent = 'Send';
        const delivery = document.createElement('p');
        delivery.setAttribute('role', 'status');
        send.onclick = () => {
          delivery.textContent = 'Email sending is not connected yet. Download the PDF and email it to registrar@ut.edu yourself for now. Nothing was sent.';
        };
        actions.append(download, send);
        item.append(instructions, actions, delivery);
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
  async function refresh() {
    if (busy) return;
    busy = true;
    try {
      const [response, applicationsResponse] = await Promise.all([
        fetch('/api/student-notes', {cache:'no-store'}),
        fetch('/api/student-applications', {cache:'no-store'})
      ]);
      if (!response.ok || !applicationsResponse.ok) throw new Error();
      const data = await response.json();
      const requests = await applicationsResponse.json();
      renderRequests(requests.applications);
      render('sent', data.sent); render('received', data.received);
      status.textContent = params.get('sent') ? 'Your note was sent to the teacher’s inbox.' : 'Requests and messages refresh automatically while this page is open.';
    } catch { status.textContent = 'Could not load messages. Check that the teacher app is running and refresh.'; }
    finally { busy = false; }
  }
  document.addEventListener('phantom-message-sent', refresh);
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 15000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();