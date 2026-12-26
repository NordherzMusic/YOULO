'use strict';
/* YOULO Frontend – Teil 3: Nachrichten, Kontakte, Livestreams */

/* ---------- Nachrichten-Übersicht ---------- */
function requestCard(req, direction) {
  const u = req.user;
  if (!u) return '';
  const incoming = direction === 'in';
  let actions = '';
  if (req.status === 'pending' && incoming) {
    actions = `
      <div class="row row-wrap">
        <button class="btn btn-primary btn-sm" type="button" data-action="contact-respond" data-id="${req.id}" data-accept="1">${icon('check')} Annehmen</button>
        <button class="btn btn-secondary btn-sm" type="button" data-action="contact-respond" data-id="${req.id}" data-accept="0">Ablehnen</button>
      </div>`;
  } else if (req.status === 'accepted' && req.conversation_id) {
    actions = `<a class="btn btn-secondary btn-sm" href="#/messages/${req.conversation_id}">${icon('message')} Chat öffnen</a>`;
  }
  return `
    <div class="request-card">
      <div class="row">
        ${avatar(u, 'sm')}
        <div class="grow">
          <a class="strong small" href="#/profile/${u.id}">${esc(u.display_name)}</a> ${verifiedBadge(u)}
          <div class="tiny muted">${esc(timeAgo(req.created_at))}${req.note ? '' : ' · ohne Nachricht'}</div>
        </div>
        ${req.status !== 'pending' ? `<span class="chip ${req.status === 'accepted' ? 'chip-green' : 'chip-neutral'}">${req.status === 'accepted' ? 'Angenommen' : 'Abgelehnt'}</span>` : ''}
      </div>
      ${req.note ? `<div class="small muted">„${esc(req.note)}“</div>` : ''}
      ${actions}
    </div>`;
}

async function renderMessages() {
  const [reqData, convData, memberData] = await Promise.all([
    api('/contacts/requests'), api('/conversations'), api('/members?limit=8')
  ]);
  const convs = convData.items;
  const incoming = reqData.incoming;
  const outgoing = reqData.outgoing;
  const members = memberData.items;

  const conversationsCard = `
    <section class="card card-pad">
      <div class="section-head mb-2"><div><h2>${icon('message')} Unterhaltungen</h2><p>Private Chats entstehen erst, wenn eine Kontaktanfrage angenommen wurde.</p></div></div>
      ${convs.length ? `<div class="conv-list">${convs.map((c) => `
        <a class="conv-item" href="#/messages/${c.id}">
          ${avatar(c.other, 'md')}
          <div class="conv-info">
            <div class="conv-name">${esc(c.other.display_name)} ${verifiedBadge(c.other)}</div>
            <div class="conv-preview">${c.last_message_from_me ? 'Du: ' : ''}${esc(c.last_message_preview || 'Noch keine Nachrichten')}</div>
          </div>
          <span class="tiny muted nowrap">${c.last_message_at ? esc(timeAgo(c.last_message_at)) : ''}</span>
        </a>`).join('')}</div>`
        : emptyState('message', 'Noch keine Unterhaltungen', 'Nimm eine Kontaktanfrage an oder sende selbst eine Anfrage. Erst nach der Annahme öffnet sich ein geschützter Chat.')}
    </section>`;

  const requestsCard = `
    <section class="card card-pad">
      <div class="section-head mb-2"><div><h2>${icon('send')} Kontaktanfragen</h2><p>Kontrollierte Freischaltung: Neue, unverifizierte Konten dürfen nur wenige Anfragen senden.</p></div></div>
      <div class="grid grid-2">
        <div>
          <h3 class="mb-2">Erhalten <span class="muted small">(${incoming.filter((r) => r.status === 'pending').length} offen)</span></h3>
          <div class="stack-sm">${incoming.length ? incoming.map((r) => requestCard(r, 'in')).join('') : '<p class="muted small">Keine erhaltenen Anfragen.</p>'}</div>
        </div>
        <div>
          <h3 class="mb-2">Gesendet</h3>
          <div class="stack-sm">${outgoing.length ? outgoing.map((r) => requestCard(r, 'out')).join('') : '<p class="muted small">Keine gesendeten Anfragen.</p>'}</div>
        </div>
      </div>
    </section>`;

  const membersCard = `
    <section class="card card-pad">
      <div class="section-head mb-2"><div><h2>${icon('users')} Mitglieder entdecken</h2><p>Unverifiziert: höchstens 3 Kontaktanfragen pro 24 Stunden und 5 offene Anfragen. Verifiziert: 20 pro 24 Stunden. Der erweiterte Sicherheitsmodus eines Mitglieds erlaubt Anfragen nur von verifizierten Konten.</p></div></div>
      ${members.length ? members.map((u) => `
        <div class="member-row">
          ${avatar(u, 'sm')}
          <div class="grow">
            <a class="strong small" href="#/profile/${u.id}">${esc(u.display_name)}</a> ${verifiedBadge(u)} ${staffChip(u)}
            <div class="tiny muted">${esc(u.role_label)}</div>
          </div>
          <div class="row row-wrap">
            <a class="btn btn-secondary btn-sm" href="#/profile/${u.id}">Profil</a>
            <button class="btn btn-primary btn-sm" type="button" data-action="contact-request" data-id="${u.id}" data-name="${esc(u.display_name)}">${icon('send')} Anfragen</button>
          </div>
        </div>`).join('') : '<p class="muted small">Keine weiteren aktiven Mitglieder gefunden.</p>'}
    </section>`;

  return `
    <div class="page mid">
      <div class="page-head">
        <div class="page-head-text">
          <h1 class="page-title">Nachrichten</h1>
          <p class="page-sub">Sicherer Austausch ohne unaufgeforderte Bilder. In neuen Chats sind Bilder blockiert, bis dein Gegenüber dir geschrieben hat. Bei verdächtigen Zahlungsaufforderungen erscheint automatisch ein Sicherheitshinweis.</p>
        </div>
      </div>
      <div class="stack">${conversationsCard}${requestsCard}${membersCard}</div>
    </div>`;
}

/* ---------- Einzelner Chat ---------- */
function bubbleHtml(m, other) {
  const mine = m.is_mine;
  const meta = `<div class="bubble-meta"><span>${esc(fmtTime(m.created_at))}</span>${!mine && !m.is_removed ? `<button class="link-btn" type="button" data-action="report" data-type="message" data-id="${m.id}" data-label="Nachricht von ${esc(other.display_name)}">Melden</button>` : ''}</div>`;
  const bubble = m.kind === 'image' && m.image_url
    ? `<div class="bubble-img"><img src="${esc(m.image_url)}" alt="Gesendetes Bild" loading="lazy"></div>`
    : `<div class="bubble ${m.is_removed ? 'removed' : ''}">${esc(m.body)}</div>`;
  return `
    <div class="bubble-wrap ${mine ? 'mine' : 'theirs'}">
      ${bubble}
      ${m.safety_warning ? safetyBanner(m.safety_warning) : ''}
      ${meta}
    </div>`;
}
function chatSignature(items) {
  const last = items[items.length - 1];
  return `${items.length}:${last ? last.id : 0}:${last ? (last.body || '').length : 0}:${last ? last.is_removed : 0}`;
}
function scrollToBottom(id) {
  const box = document.getElementById(id);
  if (box) box.scrollTop = box.scrollHeight;
}
function mountChat(convId) {
  requestAnimationFrame(() => scrollToBottom('chat-messages'));
  addInterval(async () => {
    if (state.route.name !== 'messages' || Number(state.route.param) !== convId) return;
    const box = document.getElementById('chat-messages');
    if (!box) return;
    try {
      const data = await api(`/conversations/${convId}/messages`);
      const current = document.getElementById('chat-messages');
      if (!current) return;
      const sig = chatSignature(data.items);
      if (current.dataset.sig === sig) return;
      const nearBottom = current.scrollHeight - current.scrollTop - current.clientHeight < 120;
      current.dataset.sig = sig;
      current.innerHTML = data.items.length ? data.items.map((m) => bubbleHtml(m, data.conversation.other || {})).join('') : '<p class="muted small center">Noch keine Nachrichten. Schreib die erste.</p>';
      if (nearBottom) requestAnimationFrame(() => { current.scrollTop = current.scrollHeight; });
    } catch { /* stiller Fehler beim Hintergrund-Abgleich */ }
  }, 6000);
}

async function renderChat(convId) {
  const data = await api(`/conversations/${encodeURIComponent(convId)}/messages`);
  const other = data.conversation.other;
  if (!other) return `<div class="page narrow">${emptyState('message', 'Unterhaltung nicht verfügbar', 'Der andere Kontakt ist nicht mehr aktiv.')}</div>`;
  const items = data.items;
  const warning = state.chatWarnings[convId] || null;
  const imageAllowed = !!data.conversation.can_send_image;
  let imageHint;
  if (imageAllowed) imageHint = 'Bilder sind erlaubt, weil dein Gegenüber bereits geantwortet hat und der Sicherheitsmodus es zulässt.';
  else if (other.extended_safety && !isVerified(state.me)) imageHint = 'Der erweiterte Sicherheitsmodus deines Gegenübers erlaubt Bilder nur von verifizierten Mitgliedern.';
  else imageHint = 'Bilder in neuen Chats sind blockiert. Warte, bis dein Gegenüber dir geschrieben hat.';
  const bodyHtml = `
    <div class="msg-main">
      <div class="chat-header">
        ${avatar(other, 'md')}
        <div class="chat-header-info">
          <div class="chat-header-name"><a href="#/profile/${other.id}">${esc(other.display_name)}</a> ${verifiedBadge(other)} ${staffChip(other)}</div>
          <div class="chat-header-sub">Private Unterhaltung · Kontaktanfrage angenommen</div>
        </div>
        <button class="btn btn-secondary btn-sm" type="button" data-action="report" data-type="profile" data-id="${other.id}" data-label="Profil von ${esc(other.display_name)}">${icon('flag')} Melden</button>
      </div>
      <div class="chat-body" id="chat-messages" data-sig="${esc(chatSignature(items))}" aria-live="polite">
        ${items.length ? items.map((m) => bubbleHtml(m, other)).join('') : '<p class="muted small center">Noch keine Nachrichten. Schreib die erste.</p>'}
      </div>
      <div class="chat-compose">
        <div id="chat-warning-slot">${warning ? safetyBanner(warning) : ''}</div>
        <form data-form="dm" novalidate>
          <input type="hidden" name="conversation_id" value="${Number(convId)}">
          <div class="chat-compose-row">
            <textarea class="textarea" name="body" rows="1" maxlength="2000" required placeholder="Nachricht schreiben …" aria-label="Nachricht"></textarea>
            <button class="btn btn-primary" type="submit" aria-label="Nachricht senden">${icon('send')} Senden</button>
          </div>
          ${formErrorSlot()}
        </form>
        <div class="stack-sm">
          <label class="label" for="dm-image-input">Bild senden</label>
          <input class="file-input" id="dm-image-input" type="file" data-role="dm-image-input" data-conversation="${Number(convId)}" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" ${imageAllowed ? '' : 'disabled'}>
          <span class="hint">${esc(imageHint)}${imageAllowed ? ' JPG, PNG oder WebP, maximal 8 MB.' : ''}</span>
        </div>
      </div>
    </div>`;
  return `
    <div class="page mid">
      <a class="back-link" href="#/messages">${icon('back')} Alle Nachrichten</a>
      ${bodyHtml}
    </div>`;
}

/* ---------- Livestreams: Lobby ---------- */
function liveCard(r) {
  const host = r.host;
  const cohost = r.cohost;
  return `
    <a class="live-card ${r.status === 'live' ? 'live' : ''}" href="#/live/${r.id}">
      <div class="live-card-top">
        ${r.status === 'live'
          ? `<span class="chip chip-live"><span class="live-dot pulse"></span> JETZT LIVE</span>`
          : `<span class="chip chip-purple">${icon('clock')} ${esc(fmtDateTime(r.scheduled_at))}</span>`}
        <span class="chip chip-neutral">${r.room_type === 'cohost' ? 'Co-Host-Raum' : 'Einzel-Live'}</span>
      </div>
      <h3>${esc(r.title)}</h3>
      <p class="desc">${esc(r.description || 'Ohne Beschreibung')}</p>
      <div class="live-card-foot">
        <div class="row">
          ${avatar(host, 'sm')}
          <div><div class="small strong">${esc(host.display_name)}</div><div class="tiny muted">${cohost ? `mit ${esc(cohost.display_name)}` : 'Host'}</div></div>
        </div>
        <span class="link-btn">${r.status === 'live' ? 'Raum betreten →' : 'Raum öffnen →'}</span>
      </div>
    </a>`;
}

async function renderLiveLobby() {
  const data = await api('/live');
  const live = data.live;
  const scheduled = data.scheduled;
  const startAction = data.can_start_live
    ? `<button class="btn btn-primary" type="button" data-action="live-create">${icon('plus')} Livestream starten oder planen</button>`
    : `<a class="btn btn-secondary" href="#/profile">${icon('shieldCheck')} Kostenlos verifizieren</a>`;
  return `
    <div class="page">
      <div class="page-head">
        <div class="page-head-text">
          <h1 class="page-title">Livestreams</h1>
          <p class="page-sub">Lobby für Einzel-Lives und Co-Host-Räume. In Phase 1 sind Lobby, Raumstruktur, Live-Chat und Moderatoren-Werkzeuge aktiv. Die eigentliche Videoübertragung folgt in Phase 2.</p>
        </div>
        <div class="page-actions">${startAction}</div>
      </div>
      ${!data.can_start_live ? `<div class="mb-3">${alertBox('info', data.verification_required_hint + ' Unverifizierte Konten können Livestreams ansehen und im Chat schreiben.', 'shieldCheck')}</div>` : ''}
      <div class="stack-lg">
        <section>
          <div class="section-head"><div><h2>Jetzt live</h2><p>Aktive Räume – tritt ein und schreib direkt in den Live-Chat.</p></div></div>
          ${live.length ? `<div class="grid grid-3">${live.map(liveCard).join('')}</div>`
            : emptyState('live', 'Gerade ist niemand live', data.can_start_live ? 'Starte selbst einen Livestream oder plane einen Raum für später.' : 'Sobald verifizierte Mitglieder live gehen, erscheinen ihre Räume hier. Du kannst jederzeit im Chat mitschreiben.')}
        </section>
        <section>
          <div class="section-head"><div><h2>Geplant</h2><p>Räume mit Datum und Uhrzeit. Der Chat ist schon als Warteraum geöffnet.</p></div></div>
          ${scheduled.length ? `<div class="grid grid-3">${scheduled.map(liveCard).join('')}</div>`
            : emptyState('clock', 'Keine geplanten Livestreams', 'Geplante Einzel-Lives und Co-Host-Räume erscheinen hier, sobald verifizierte Mitglieder sie ankündigen.')}
        </section>
      </div>
    </div>`;
}

async function openLiveCreateModal() {
  const members = (await api('/members?verified_only=true&limit=50')).items;
  const cohostOptions = members.map((m) => `<option value="${m.id}">${esc(m.display_name)} (${esc(m.role_label)})</option>`).join('');
  const body = `
    <form class="stack" data-form="live-create" novalidate>
      ${alertBox('info', 'Livestreams sind verifizierten Mitgliedern vorbehalten. Die Verifizierung ist kostenlos. In Phase 1 werden Raumstruktur und Live-Chat bereitgestellt; die Videoübertragung folgt in Phase 2.')}
      <div class="field">
        <label class="label" for="live-title">Titel</label>
        <input class="input" id="live-title" name="title" type="text" minlength="3" maxlength="100" required placeholder="z. B. Unplugged am Freitag">
      </div>
      <div class="field">
        <label class="label" for="live-desc">Beschreibung</label>
        <textarea class="textarea" id="live-desc" name="description" maxlength="500" placeholder="Worum geht es in deinem Livestream?"></textarea>
      </div>
      <div class="form-grid">
        <div class="field">
          <label class="label" for="live-type">Raumtyp</label>
          <select class="select" id="live-type" name="room_type">
            <option value="solo">Einzel-Live</option>
            <option value="cohost">Co-Host-Raum</option>
          </select>
        </div>
        <div class="field">
          <label class="label" for="live-cohost">Co-Host (nur bei Co-Host-Raum)</label>
          <select class="select" id="live-cohost" name="cohost_id">
            <option value="">Bitte wählen …</option>
            ${cohostOptions}
          </select>
          <span class="hint">Co-Hosts müssen verifizierte, aktive Mitglieder sein.</span>
        </div>
      </div>
      <div class="field">
        <label class="label" for="live-schedule">Zeitpunkt (leer lassen, um sofort live zu gehen)</label>
        <input class="input" id="live-schedule" name="scheduled_at" type="datetime-local">
        <span class="hint">Nur zukünftige Zeitpunkte. Geplante Räume kannst du als Host später starten.</span>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('live')} Raum anlegen</button>
      </div>
    </form>`;
  openModal({ title: 'Livestream starten oder planen', sub: 'Einzel-Live oder Co-Host-Raum', body, size: 'wide' });
}

/* ---------- Livestreams: Raum ---------- */
function liveMessageHtml(m, room) {
  const a = m.author;
  const canMod = !!room.can_moderate;
  return `
    <div class="chat-msg">
      ${avatar(a, 'xs')}
      <div class="chat-msg-main">
        <div class="chat-msg-head">
          <a class="chat-msg-author" href="#/profile/${a.id}">${esc(a.display_name)}</a>${verifiedBadge(a)}${staffChip(a)}
          <span class="chat-msg-time">${esc(timeAgo(m.created_at))}</span>
          ${a.id === room.host.id ? '<span class="chip chip-neutral">Host</span>' : ''}
          ${room.cohost && a.id === room.cohost.id ? '<span class="chip chip-neutral">Co-Host</span>' : ''}
        </div>
        <div class="chat-msg-body">${esc(m.body)}</div>
        ${m.safety_warning ? `<div class="mt-1">${safetyBanner(m.safety_warning)}</div>` : ''}
        <div class="chat-msg-tools">
          ${canMod && !m.is_mine ? `<button class="link-btn" type="button" data-action="live-ban" data-room="${room.id}" data-user="${a.id}" data-name="${esc(a.display_name)}">Aus Raum verweisen</button>` : ''}
          ${m.can_delete ? `<button class="link-btn link-danger" type="button" data-action="live-msg-delete" data-room="${room.id}" data-id="${m.id}">Löschen</button>` : ''}
          ${!m.is_mine ? `<button class="link-btn" type="button" data-action="report" data-type="live_message" data-id="${m.id}" data-label="Live-Chat-Nachricht von ${esc(a.display_name)}">Melden</button>` : ''}
        </div>
      </div>
    </div>`;
}

function mountLiveRoom(room, items) {
  const roomId = room.id;
  requestAnimationFrame(() => scrollToBottom('live-messages'));
  addInterval(async () => {
    if (state.route.name !== 'live' || Number(state.route.param) !== roomId) return;
    const box = document.getElementById('live-messages');
    if (!box) return;
    try {
      const data = await api(`/live/${roomId}/messages`);
      const current = document.getElementById('live-messages');
      if (!current || !data.items) return;
      const oldSig = current.dataset.sig || '';
      const last = data.items[data.items.length - 1];
      const sig = `${data.items.length}:${last ? last.id : 0}`;
      if (sig === oldSig) return;
      const nearBottom = current.scrollHeight - current.scrollTop - current.clientHeight < 120;
      current.dataset.sig = sig;
      current.innerHTML = data.items.length ? data.items.map((m) => liveMessageHtml(m, room)).join('') : '<p class="muted small">Noch keine Nachrichten im Chat. Sei die erste Stimme – freundlich und respektvoll.</p>';
      if (nearBottom) requestAnimationFrame(() => { current.scrollTop = current.scrollHeight; });
    } catch { /* stiller Fehler beim Hintergrund-Abgleich */ }
  }, 6000);
}

async function renderLiveRoom(roomId) {
  const [roomData, msgData] = await Promise.all([api(`/live/${encodeURIComponent(roomId)}`), api(`/live/${encodeURIComponent(roomId)}/messages`)]);
  const room = roomData.room;
  const items = msgData.items;
  state.liveMount = { room, items };
  const last = items[items.length - 1];
  const sig = `${items.length}:${last ? last.id : 0}`;
  const warning = state.liveWarnings[room.id] || null;
  const host = room.host;
  const cohost = room.cohost;
  const people = `
    <a class="stage-person" href="#/profile/${host.id}">${avatar(host, 'sm')}<span>${esc(host.display_name)}<small>Host</small></span></a>
    ${cohost ? `<a class="stage-person" href="#/profile/${cohost.id}">${avatar(cohost, 'sm')}<span>${esc(cohost.display_name)}<small>Co-Host</small></span></a>` : ''}`;
  const stageCenter = room.status === 'live'
    ? `<div class="signal" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
       <h2>${esc(room.title)}</h2>
       <p>${esc(room.description || 'Der Livestream läuft. Schreib im Chat mit und bleib fair.')}</p>
       <p class="tiny" style="margin-top:10px;color:#9FC0CD">Live-Struktur aktiv · Die Videoübertragung folgt in Phase 2.</p>`
    : room.status === 'scheduled'
      ? `<h2>${esc(room.title)}</h2>
         <p>${esc(room.description || 'Dieser Raum ist geplant.')}</p>
         <p class="small" style="margin-top:10px;color:#C4D8E0">Geplant für ${esc(fmtDateTime(room.scheduled_at))}. Der Chat ist als Warteraum geöffnet.</p>`
      : `<h2>${esc(room.title)}</h2>
         <p>${esc(room.description || '')}</p>
         <p class="small" style="margin-top:10px;color:#C4D8E0">Dieser Raum ist beendet. Der Chat ist geschlossen.</p>`;
  const stage = `
    <div class="stage">
      <div class="stage-inner ${room.status === 'live' ? '' : 'stage-paused'}">
        <div class="stage-top">
          ${room.status === 'live'
            ? `<span class="chip chip-live"><span class="live-dot pulse"></span> LIVE</span>`
            : room.status === 'scheduled'
              ? `<span class="chip chip-purple">${icon('clock')} Geplant</span>`
              : `<span class="chip chip-neutral">Beendet</span>`}
          <div class="row row-wrap">
            ${room.can_moderate && room.status !== 'ended' ? `<button class="btn btn-sm btn-danger" type="button" data-action="live-end" data-id="${room.id}">${icon('close')} ${room.status === 'scheduled' ? 'Absagen' : 'Beenden'}</button>` : ''}
            <button class="overlay-btn" type="button" data-action="report" data-type="live" data-id="${room.id}" data-label="Live-Raum „${esc(room.title)}“" aria-label="Live-Raum melden" title="Raum melden">${icon('flag')}</button>
          </div>
        </div>
        <div class="stage-center">
          ${stageCenter}
          <div class="stage-people">${people}</div>
        </div>
        <div class="stage-foot">
          <span class="tiny" style="color:#A9C5D0">${room.room_type === 'cohost' ? 'Co-Host-Raum' : 'Einzel-Live'} · Raum Nr. ${room.id}</span>
          ${room.is_host && room.status === 'scheduled' ? `<button class="btn btn-primary" type="button" data-action="live-start" data-id="${room.id}">${icon('live')} Livestream jetzt starten</button>` : ''}
          ${room.is_host && room.status === 'live' ? '<span class="chip chip-green">Du bist Host</span>' : ''}
          ${room.is_cohost && room.status !== 'ended' ? '<span class="chip chip-purple">Du bist Co-Host</span>' : ''}
        </div>
      </div>
    </div>`;

  let compose;
  if (room.status === 'ended') {
    compose = '<div class="chat-note">Dieser Raum ist beendet. Der Chat ist geschlossen.</div>';
  } else if (room.is_banned) {
    compose = '<div class="chat-note"><span class="strong">Du wurdest aus diesem Live-Chat verwiesen.</span> Du kannst den Raum weiter ansehen, aber nicht mehr schreiben.</div>';
  } else {
    compose = `
      <form class="chat-form" data-form="live-chat" novalidate>
        <input type="hidden" name="room_id" value="${room.id}">
        ${warning ? safetyBanner(warning) : ''}
        <div class="chat-input-row">
          <input class="input" name="body" type="text" maxlength="500" required autocomplete="off" placeholder="${room.status === 'scheduled' ? 'Warteraum: Schreib eine Nachricht …' : 'Schreib in den Live-Chat …'}" aria-label="Live-Chat-Nachricht">
          <button class="btn btn-primary icon-btn" type="submit" aria-label="Nachricht senden" title="Senden">${icon('send')}</button>
        </div>
        ${formErrorSlot()}
        <span class="hint">Respektvoll bleiben. Bei Verdacht auf Betrug erscheint automatisch ein Sicherheitshinweis.</span>
      </form>`;
  }

  const chatPanel = `
    <aside class="chat-panel" aria-label="Live-Chat">
      <div class="chat-head">
        <h3>${room.status === 'ended' ? 'Live-Chat (geschlossen)' : 'Live-Chat'}</h3>
        <span class="chip chip-neutral">${items.length} ${items.length === 1 ? 'Nachricht' : 'Nachrichten'}</span>
      </div>
      <div class="chat-messages" id="live-messages" data-sig="${sig}" aria-live="polite">
        ${items.length ? items.map((m) => liveMessageHtml(m, room)).join('') : '<p class="muted small">Noch keine Nachrichten im Chat. Sei die erste Stimme – freundlich und respektvoll.</p>'}
      </div>
      ${compose}
      ${room.can_moderate && room.status !== 'ended' ? '<div class="chat-note">Moderationswerkzeuge: Nachrichten löschen, Nutzer aus dem Raum verweisen' + (room.can_moderate && isStaff(state.me) ? ', Raum beenden.' : '.') + '</div>' : ''}
    </aside>`;

  return `
    <div class="page">
      <a class="back-link" href="#/live">${icon('back')} Zur Livestream-Lobby</a>
      <div class="live-grid">${stage}${chatPanel}</div>
      ${room.can_moderate && room.status !== 'ended' ? `<div class="mt-3">${alertBox('info', 'Du kannst als Host, Co-Host oder Sicherheitsteam Nachrichten löschen und Mitglieder aus dem Chat verweisen. Jede Moderationsaktion wird mit Begründung protokolliert.', 'shieldCheck')}</div>` : ''}
    </div>`;
}

function openBanModal(roomId, userId, name) {
  const body = `
    <form class="stack" data-form="live-ban" novalidate>
      <input type="hidden" name="room_id" value="${roomId}">
      <input type="hidden" name="user_id" value="${userId}">
      ${alertBox('warn', `${name} kann danach in diesem Raum nicht mehr im Live-Chat schreiben. Die Maßnahme wird protokolliert.`, 'warning')}
      <div class="field">
        <label class="label" for="ban-reason">Begründung</label>
        <textarea class="textarea" id="ban-reason" name="reason" minlength="3" maxlength="300" required placeholder="z. B. Wiederholte Beleidigungen im Live-Chat"></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-danger-solid" type="submit">${icon('shield')} Aus Raum verweisen</button>
      </div>
    </form>`;
  openModal({ title: 'Aus Live-Chat verweisen', sub: esc(name), body });
}
