'use strict';
/* YOULO Frontend – Teil 6: Router, Formulare, Ereignisse, Start */

function safeDecode(value) { try { return decodeURIComponent(value); } catch { return value; } }
function parseRoute() {
  const raw = (location.hash || '#/feed').replace(/^#\/?/, '');
  const [pathPart, qs = ''] = raw.split('?');
  const parts = pathPart.split('/').filter(Boolean).map(safeDecode);
  const name = parts[0] || 'feed';
  const param = parts[1] || null;
  const query = Object.fromEntries(new URLSearchParams(qs));
  if (name === 'login') return { name: 'login', param: null, query };
  if (name === 'feed') return { name: 'feed', param: null, query: {} };
  if (name === 'video') return { name: 'video', param, query: {} };
  if (name === 'live') return { name: param ? 'live' : 'liveLobby', param: param || null, query: {} };
  if (name === 'communities') return { name: param ? 'community' : 'communities', param: param || null, query: {} };
  if (name === 'messages') return { name: 'messages', param: param || null, query: {} };
  if (name === 'profile') return { name: 'profile', param: param || null, query: {} };
  if (name === 'staff') return { name: 'staff', param: null, query: {} };
  return { name: 'notfound', param: null, query: {} };
}

async function loadMeta() {
  try {
    const res = await fetch('/api/meta');
    if (res.ok) state.meta = await res.json();
  } catch { /* Fallback unten */ }
  if (!state.meta) {
    state.meta = {
      badge_tooltip: 'Bestätigt die geprüfte Identität – nicht käuflich, keine Garantie für ehrliches Verhalten',
      verification_document_types: { id_card: 'Personalausweis', passport: 'Reisepass', residence_permit: 'Aufenthaltstitel' },
      report_reasons: [
        { value: 'scam', label: 'Betrug / Love-Scamming / Zahlungsaufforderung' }, { value: 'fake_profile', label: 'Fake-Profil / Identitätstäuschung' },
        { value: 'harassment', label: 'Belästigung / Drohung' }, { value: 'hate', label: 'Hassrede / Diskriminierung' },
        { value: 'sexual', label: 'Sexuelle oder unangemessene Inhalte' }, { value: 'violence', label: 'Gewalt / Gefährliche Inhalte' },
        { value: 'spam', label: 'Spam / Werbung' }, { value: 'other', label: 'Sonstiger Verstoß' }
      ]
    };
  }
}

function renderFatal(error) {
  const msg = (error && error.message) || 'Unbekannter Fehler.';
  renderShell(`<div class="page narrow">${emptyState('warning', 'Das hat nicht geklappt', msg, '<a class="btn btn-primary" href="#/feed">Zur Startseite</a>')}</div>`, 'feed');
}

async function router() {
  clearTimers();
  const route = parseRoute();
  state.route = route;
  if (!state.meta) await loadMeta();

  if (!state.me) {
    if (route.name !== 'login' && location.hash !== '#/login') {
      history.replaceState(null, '', '#/login');
      state.route = parseRoute();
    }
    await renderAuth();
    return;
  }
  if (route.name === 'login') {
    history.replaceState(null, '', '#/feed');
    return router();
  }

  let active = 'feed';
  let page = '';
  let mount = null;
  try {
    switch (route.name) {
      case 'feed':
        page = await renderFeed(null); active = 'feed'; break;
      case 'video':
        page = await renderFeed(route.param); active = 'feed'; break;
      case 'liveLobby':
        page = await renderLiveLobby(); active = 'live'; break;
      case 'live':
        page = await renderLiveRoom(route.param); active = 'live';
        mount = () => { if (state.liveMount) mountLiveRoom(state.liveMount.room, state.liveMount.items); };
        break;
      case 'communities':
        page = await renderCommunities(); active = 'communities'; break;
      case 'community':
        page = await renderCommunity(route.param); active = 'communities'; break;
      case 'messages':
        if (route.param) { page = await renderChat(route.param); active = 'messages'; mount = () => mountChat(Number(route.param)); }
        else { page = await renderMessages(); active = 'messages'; }
        break;
      case 'profile': {
        const own = !route.param || Number(route.param) === state.me.id;
        if (route.param && !Number.isFinite(Number(route.param))) throw new Error('Profil nicht gefunden.');
        page = await renderProfile(own ? null : Number(route.param));
        active = own ? 'profile' : '';
        break;
      }
      case 'staff':
        page = await renderStaff(); active = 'staff'; break;
      default:
        page = `<div class="page narrow">${emptyState('search', 'Seite nicht gefunden', 'Diese Adresse existiert nicht. Nutze die Navigation, um zurückzukehren.', '<a class="btn btn-primary" href="#/feed">Zum Feed</a>')}</div>`;
        active = '';
    }
    renderShell(page, active);
    if (mount) mount();
    if (state.scrollTarget) {
      const target = document.getElementById(state.scrollTarget);
      state.scrollTarget = null;
      if (target) { requestAnimationFrame(() => target.scrollIntoView({ behavior: 'smooth', block: 'start' })); return; }
    }
    window.scrollTo(0, 0);
  } catch (error) {
    if (error && error.code === 'ACCOUNT_BLOCKED') return;
    if (error && error.status === 401) {
      state.me = null;
      history.replaceState(null, '', '#/login');
      await renderAuth();
      return;
    }
    renderFatal(error);
  }
}

/* ---------- Bild-Upload im Chat ---------- */
async function uploadDmImage(input) {
  const file = input.files && input.files[0];
  if (!file) return;
  const convId = input.dataset.conversation;
  const fd = new FormData();
  fd.append('file', file);
  input.disabled = true;
  try {
    await api(`/conversations/${convId}/images`, { method: 'POST', body: fd });
    toast('Bild gesendet.', 'success');
    await router();
  } catch (error) {
    input.value = '';
    input.disabled = false;
    if (error.code === 'ACCOUNT_BLOCKED') return;
    const slot = document.querySelector('.chat-compose .form-error');
    if (slot) { slot.textContent = error.message; slot.hidden = false; } else { toast(error.message, 'error'); }
  }
}

/* ---------- Formulare ---------- */
async function handleForm(kind, form) {
  const fd = new FormData(form);
  const val = (name) => String(fd.get(name) ?? '').trim();
  const me = state.me;

  switch (kind) {
    case 'login': {
      const r = await api('/auth/login', { method: 'POST', json: { email: val('email'), password: String(fd.get('password') ?? '') } });
      state.me = r.user; state.blocked = null; state.appealToken = null;
      toast(`Willkommen zurück, ${state.me.display_name}!`, 'success');
      navigate('#/feed');
      return;
    }
    case 'register': {
      if (!form.elements.age_confirmed.checked) throw new Error('Bitte bestätige, dass du mindestens 18 Jahre alt bist.');
      if (!form.elements.accept_terms.checked) throw new Error('Bitte akzeptiere die Nutzungsbedingungen und die Datenschutzhinweise.');
      const r = await api('/auth/register', { method: 'POST', json: {
        email: val('email'), password: String(fd.get('password') ?? ''), display_name: val('display_name'),
        legal_name: val('legal_name'), birth_date: val('birth_date'), age_confirmed: true, accept_terms: true
      } });
      state.me = r.user; state.blocked = null; state.appealToken = null;
      toast(`Willkommen bei YOULO, ${state.me.display_name}! Dein Konto startet mit Basisschutz.`, 'success');
      navigate('#/feed');
      return;
    }
    case 'appeal': {
      if (!state.appealToken) throw new Error('Bitte melde dich erneut an, um Einspruch einzulegen.');
      const r = await api('/appeals', { method: 'POST', json: { reason: val('reason') }, authToken: state.appealToken });
      toast(r.message, 'success');
      await renderAuth();
      return;
    }
    case 'avatar': {
      const fileInput = form.querySelector('input[name="file"]');
      if (!fileInput || !fileInput.files || !fileInput.files[0]) throw new Error('Bitte wähle ein Profilbild aus.');
      const r = await api('/auth/avatar', { method: 'POST', body: fd });
      state.me = r.user;
      toast('Profilbild aktualisiert.', 'success');
      await router();
      return;
    }
    case 'profile-settings': {
      const r = await api('/auth/me', { method: 'PATCH', json: { display_name: val('display_name') } });
      state.me = r.user;
      toast('Anzeigename gespeichert.', 'success');
      await router();
      return;
    }
    case 'verification': {
      const r = await api('/verification/requests', { method: 'POST', body: fd });
      toast(r.message, 'success');
      await router();
      return;
    }
    case 'upload-video': {
      const fileInput = form.querySelector('input[name="file"]');
      if (!fileInput || !fileInput.files || !fileInput.files[0]) throw new Error('Bitte wähle eine Videodatei aus.');
      await api('/videos', { method: 'POST', body: fd });
      closeModal();
      toast('Dein Video ist online.', 'success');
      if (parseRoute().name === 'feed' && !parseRoute().param) { state.feedTab = 'chronological'; state.feedLimit = 20; }
      navigate('#/feed');
      return;
    }
    case 'comment': {
      const videoId = val('video_id');
      const r = await api(`/videos/${videoId}/comments`, { method: 'POST', json: { body: val('body') } });
      toast('Kommentar veröffentlicht.', 'success');
      await openComments(Number(videoId), r.safety_warning || null);
      return;
    }
    case 'contact-request': {
      const r = await api('/contacts/requests', { method: 'POST', json: { receiver_id: Number(val('receiver_id')), note: val('note') } });
      const name = String(fd.get('receiver_id'));
      closeModal();
      toast('Kontaktanfrage gesendet. Sie wird erst nach Annahme zu einem Chat.', 'success');
      await router();
      return;
    }
    case 'dm': {
      const convId = Number(val('conversation_id'));
      const r = await api(`/conversations/${convId}/messages`, { method: 'POST', json: { body: val('body') } });
      state.chatWarnings[convId] = r.safety_warning || null;
      await router();
      return;
    }
    case 'live-create': {
      let scheduled = null;
      const raw = val('scheduled_at');
      if (raw) {
        const d = new Date(raw);
        if (isNaN(d.getTime())) throw new Error('Bitte gib einen gültigen Zeitpunkt für die Planung an.');
        scheduled = d.toISOString();
      }
      const roomType = val('room_type');
      const cohost = val('cohost_id');
      const r = await api('/live', { method: 'POST', json: {
        title: val('title'), description: val('description'), room_type: roomType,
        cohost_id: roomType === 'cohost' && cohost ? Number(cohost) : null, scheduled_at: scheduled
      } });
      closeModal();
      toast(r.room.status === 'live' ? 'Dein Livestream ist live.' : 'Raum geplant. Du kannst ihn später als Host starten.', 'success');
      navigate(`#/live/${r.room.id}`);
      return;
    }
    case 'live-chat': {
      const roomId = Number(val('room_id'));
      const r = await api(`/live/${roomId}/messages`, { method: 'POST', json: { body: val('body') } });
      state.liveWarnings[roomId] = r.safety_warning || null;
      await router();
      return;
    }
    case 'live-ban': {
      const roomId = Number(val('room_id'));
      await api(`/live/${roomId}/ban`, { method: 'POST', json: { user_id: Number(val('user_id')), reason: val('reason') } });
      closeModal();
      toast('Mitglied wurde aus dem Live-Chat verwiesen.', 'success');
      await router();
      return;
    }
    case 'report': {
      const r = await api('/reports', { method: 'POST', body: fd });
      closeModal();
      toast(r.message, 'success');
      return;
    }
    case 'community-create': {
      const r = await api('/communities', { method: 'POST', json: { name: val('name'), description: val('description'), topic: val('topic') } });
      closeModal();
      toast('Community gegründet.', 'success');
      navigate(`#/communities/${r.community.id}`);
      return;
    }
    case 'community-post': {
      const cid = Number(val('community_id'));
      const r = await api(`/communities/${cid}/posts`, { method: 'POST', json: { body: val('body') } });
      state.communityWarnings[cid] = r.safety_warning || null;
      toast('Beitrag veröffentlicht.', 'success');
      await router();
      return;
    }
    case 'song-create': {
      await api('/music/songs', { method: 'POST', json: { title: val('title'), artist: val('artist'), description: val('description') } });
      closeModal();
      toast('Song wurde auf der Songbühne präsentiert.', 'success');
      await router();
      return;
    }
    case 'radio-create': {
      let scheduled = null;
      const raw = val('scheduled_at');
      if (raw) scheduled = new Date(raw).toISOString();
      await api('/music/radio', { method: 'POST', json: { title: val('title'), description: val('description'), scheduled_at: scheduled } });
      closeModal();
      toast('Radiosendung wurde angekündigt.', 'success');
      await router();
      return;
    }
    case 'report-resolve': {
      const action = val('action') || 'none';
      const payload = {
        status: val('status'), action, resolution: val('resolution'),
        duration_days: action === 'suspend_user' ? Number(val('duration_days') || 7) : null
      };
      await api(`/moderation/reports/${Number(val('report_id'))}/resolve`, { method: 'POST', json: payload });
      closeModal();
      toast('Entscheidung gespeichert und protokolliert.', 'success');
      await router();
      return;
    }
    case 'verify-review': {
      const r = await api(`/moderation/verification-requests/${Number(val('request_id'))}/review`, { method: 'POST', json: { approve: val('approve') === '1', note: val('note') } });
      closeModal();
      toast(r.message, 'success');
      await router();
      return;
    }
    case 'appeal-decide': {
      const r = await api(`/moderation/appeals/${Number(val('appeal_id'))}/decide`, { method: 'POST', json: { accept: val('accept') === '1', note: val('note') } });
      closeModal();
      toast(r.message, 'success');
      await router();
      return;
    }
    case 'role-update': {
      await api(`/admin/users/${Number(val('user_id'))}/role`, { method: 'PATCH', json: { role: val('role'), reason: val('reason') } });
      closeModal();
      toast('Rolle geändert und protokolliert.', 'success');
      await router();
      return;
    }
    case 'admin-search': {
      state.adminQuery = val('query');
      state.staffTab = 'users';
      await router();
      return;
    }
    default:
      throw new Error('Unbekannte Aktion.');
  }
}

/* ---------- Klick-Aktionen ---------- */
document.addEventListener('click', async (event) => {
  const el = event.target.closest('[data-action]');
  if (!el) return;
  const action = el.dataset.action;
  if (el.tagName === 'A' || el.tagName === 'BUTTON') event.preventDefault();
  try {
    switch (action) {
      case 'close-modal': closeModal(); break;
      case 'logout': await logout(); break;
      case 'scroll-verification':
        state.scrollTarget = 'verification-section';
        if (location.hash === '#/profile') await router(); else location.hash = '#/profile';
        break;
      case 'auth-tab': state.authMode = el.dataset.tab === 'register' ? 'register' : 'login'; await renderAuth(); break;
      case 'demo-fill': {
        state.authMode = 'login';
        await renderAuth();
        const email = document.getElementById('login-email');
        const pw = document.getElementById('login-password');
        if (email) { email.value = el.dataset.email || ''; email.focus(); }
        if (pw) pw.value = el.dataset.password || '';
        break;
      }
      case 'clear-blocked': state.blocked = null; state.appealToken = null; state.authMode = 'login'; await renderAuth(); break;
      case 'feed-tab': {
        state.feedTab = el.dataset.tab === 'chronological' ? 'chronological' : 'foryou';
        state.feedLimit = 20;
        if (parseRoute().name !== 'feed' || parseRoute().param) navigate('#/feed'); else await router();
        break;
      }
      case 'feed-more': state.feedLimit = Math.min(50, state.feedLimit + 20); await router(); break;
      case 'like': {
        const id = el.dataset.id;
        const r = await api(`/videos/${id}/like`, { method: 'POST' });
        document.querySelectorAll(`[data-action="like"][data-id="${id}"]`).forEach((btn) => {
          btn.classList.toggle('liked', r.liked);
          btn.setAttribute('aria-pressed', r.liked ? 'true' : 'false');
          const count = btn.querySelector('[data-like-count]');
          if (count) count.textContent = String(r.like_count);
        });
        break;
      }
      case 'share': {
        const id = el.dataset.id;
        const r = await api(`/videos/${id}/share`, { method: 'POST' });
        document.querySelectorAll(`[data-action="share"][data-id="${id}"] [data-share-count]`).forEach((c) => { c.textContent = String(r.share_count); });
        try {
          await navigator.clipboard.writeText(r.share_url);
          toast('Teilen-Link kopiert.', 'success');
        } catch {
          toast(`Teilen-Link: ${r.share_url}`, 'info');
        }
        break;
      }
      case 'open-comments': await openComments(Number(el.dataset.id)); break;
      case 'comment-delete': {
        if (!window.confirm('Diesen Kommentar wirklich löschen?')) break;
        await api(`/videos/${Number(el.dataset.video)}/comments/${Number(el.dataset.id)}`, { method: 'DELETE' });
        toast('Kommentar gelöscht.', 'success');
        await openComments(Number(el.dataset.video));
        break;
      }
      case 'upload-video': openUploadModal(); break;
      case 'report': openReportModal(el.dataset.type, el.dataset.id, el.dataset.label || 'Inhalt'); break;
      case 'contact-request': openContactModal(el.dataset.id, el.dataset.name || 'Mitglied'); break;
      case 'contact-respond': {
        const accept = el.dataset.accept === '1';
        const r = await api(`/contacts/requests/${Number(el.dataset.id)}/respond`, { method: 'POST', json: { accept } });
        toast(accept ? 'Kontaktanfrage angenommen. Der Chat ist jetzt offen.' : 'Kontaktanfrage abgelehnt.', accept ? 'success' : 'info');
        if (accept && r.conversation_id) navigate(`#/messages/${r.conversation_id}`); else await router();
        break;
      }
      case 'live-create': await openLiveCreateModal(); break;
      case 'live-start': {
        await api(`/live/${Number(el.dataset.id)}/start`, { method: 'POST' });
        toast('Livestream gestartet. Der Raum ist jetzt live.', 'success');
        await router();
        break;
      }
      case 'live-end': {
        if (!window.confirm('Diesen Livestream-Raum wirklich beenden?')) break;
        await api(`/live/${Number(el.dataset.id)}/end`, { method: 'POST' });
        toast('Live-Raum beendet.', 'success');
        await router();
        break;
      }
      case 'live-ban': openBanModal(Number(el.dataset.room), Number(el.dataset.user), el.dataset.name || 'Mitglied'); break;
      case 'live-msg-delete': {
        await api(`/live/${Number(el.dataset.room)}/messages/${Number(el.dataset.id)}`, { method: 'DELETE' });
        toast('Nachricht gelöscht.', 'success');
        await router();
        break;
      }
      case 'community-join': {
        await api(`/communities/${Number(el.dataset.id)}/join`, { method: 'POST' });
        toast('Du bist der Community beigetreten.', 'success');
        await router();
        break;
      }
      case 'community-leave': {
        await api(`/communities/${Number(el.dataset.id)}/join`, { method: 'DELETE' });
        toast('Community verlassen.', 'info');
        await router();
        break;
      }
      case 'community-create': openCommunityCreateModal(); break;
      case 'post-delete': {
        if (!window.confirm('Diesen Beitrag wirklich löschen?')) break;
        await api(`/communities/${Number(el.dataset.community)}/posts/${Number(el.dataset.id)}`, { method: 'DELETE' });
        toast('Beitrag gelöscht.', 'success');
        await router();
        break;
      }
      case 'song-create': openSongModal(); break;
      case 'radio-create': openRadioModal(); break;
      case 'staff-tab': state.staffTab = el.dataset.tab || 'reports'; await router(); break;
      case 'report-filter': state.reportFilter = el.dataset.filter || 'open'; await router(); break;
      case 'report-detail': await openReportDetailModal(Number(el.dataset.id)); break;
      case 'verify-review': openVerifyReviewModal(Number(el.dataset.id), el.dataset.approve === '1', el.dataset.name || 'Mitglied'); break;
      case 'appeal-decide': openAppealDecideModal(Number(el.dataset.id), el.dataset.accept === '1', el.dataset.name || 'Konto'); break;
      case 'admin-role': openRoleModal(Number(el.dataset.id), el.dataset.name || 'Konto', el.dataset.role || 'unverified'); break;
      case 'admin-clear': state.adminQuery = ''; state.staffTab = 'users'; await router(); break;
      default: break;
    }
  } catch (error) {
    if (error && error.code !== 'ACCOUNT_BLOCKED') toast((error && error.message) || 'Aktion fehlgeschlagen.', 'error');
  }
});

/* ---------- Formular-Absendung ---------- */
document.addEventListener('submit', async (event) => {
  const form = event.target.closest('form[data-form]');
  if (!form) return;
  event.preventDefault();
  const kind = form.dataset.form;
  const slot = form.querySelector('.form-error');
  if (slot) { slot.hidden = true; slot.textContent = ''; }
  const submitBtn = form.querySelector('button[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  try {
    await handleForm(kind, form);
  } catch (error) {
    if (error && error.code === 'ACCOUNT_BLOCKED') return;
    const msg = (error && error.message) || 'Etwas ist schiefgelaufen.';
    if (slot) {
      slot.textContent = msg;
      slot.hidden = false;
      if (slot.scrollIntoView) slot.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    } else {
      toast(msg, 'error');
    }
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
});

/* ---------- Umschalter & Dateiauswahl ---------- */
document.addEventListener('change', async (event) => {
  const target = event.target.closest('[data-role]');
  if (!target) return;
  if (target.dataset.role === 'extended-safety-toggle') {
    const desired = target.checked;
    try {
      const r = await api('/auth/me', { method: 'PATCH', json: { extended_safety: desired } });
      state.me = r.user;
      toast(desired ? 'Erweiterter Sicherheitsmodus ist aktiv.' : 'Erweiterter Sicherheitsmodus ist aus.', 'success');
      await router();
    } catch (error) {
      target.checked = !desired;
      if (error.code !== 'ACCOUNT_BLOCKED') toast(error.message, 'error');
    }
  } else if (target.dataset.role === 'dm-image-input') {
    await uploadDmImage(target);
  }
});

/* ---------- Modal & Tastatur ---------- */
modalRoot.addEventListener('click', (event) => {
  if (event.target && event.target.classList && event.target.classList.contains('modal-backdrop')) closeModal();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && modalRoot.innerHTML) closeModal();
});
window.addEventListener('hashchange', () => { router(); });

/* ---------- Start ---------- */
async function boot() {
  await loadMeta();
  try {
    const res = await api('/auth/me');
    state.me = res.user;
  } catch (error) {
    if (!error || error.code !== 'ACCOUNT_BLOCKED') state.me = null;
  }
  if (state.me && (!location.hash || location.hash === '#/' || location.hash === '#/login')) {
    history.replaceState(null, '', '#/feed');
  }
  await router();
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => { /* PWA optional */ });
  }
}
boot();
