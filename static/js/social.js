'use strict';
/* YOULO Frontend – Teil 2: Feed, Kommentare, Melden, Upload, Profil & Verifizierung */

function videoCard(v) {
  const author = v.author;
  return `
    <article class="video-card" data-video-id="${v.id}">
      <div class="video-frame">
        <video src="${esc(v.video_url)}" controls playsinline preload="metadata" aria-label="Kurzvideos von ${esc(author.display_name)}"></video>
        <div class="video-top">
          <a class="video-author-pill" href="#/profile/${author.id}" title="Profil von ${esc(author.display_name)}">
            ${avatar(author, 'xs')}<span>${esc(author.display_name)}</span>
          </a>
          <button class="overlay-btn" type="button" data-action="report" data-type="video" data-id="${v.id}" data-label="Video von ${esc(author.display_name)}" aria-label="Video von ${esc(author.display_name)} melden" title="Video melden">${icon('flag')}</button>
        </div>
      </div>
      <div class="video-body">
        <div class="video-meta">
          <div class="row row-wrap">
            <a class="strong small" href="#/profile/${author.id}">@${esc(author.display_name)}</a>
            ${verifiedBadge(author)}
            ${staffChip(author)}
          </div>
          <span class="tiny muted">${esc(timeAgo(v.created_at))}</span>
        </div>
        ${v.caption ? `<p class="video-caption">${esc(v.caption)}</p>` : ''}
        <div class="video-actions">
          <button class="act-btn ${v.liked_by_me ? 'liked' : ''}" type="button" data-action="like" data-id="${v.id}" aria-label="Gefällt mir" aria-pressed="${v.liked_by_me ? 'true' : 'false'}">${icon('heart')}<span data-like-count>${v.like_count}</span></button>
          <button class="act-btn" type="button" data-action="open-comments" data-id="${v.id}" aria-label="Kommentare ansehen">${icon('comment')}<span>${v.comment_count}</span></button>
          <button class="act-btn" type="button" data-action="share" data-id="${v.id}" aria-label="Video teilen">${icon('share')}<span data-share-count>${v.share_count}</span></button>
        </div>
      </div>
    </article>`;
}

async function renderFeed(param) {
  let single = null;
  let items = [];
  let hasMore = false;
  if (param) {
    const data = await api(`/videos/${encodeURIComponent(param)}`);
    single = data.video;
  } else {
    const data = await api(`/videos?tab=${encodeURIComponent(state.feedTab)}&limit=${state.feedLimit}`);
    items = data.items;
    hasMore = data.has_more;
  }
  const uploadBtn = `<button class="btn btn-primary" type="button" data-action="upload-video">${icon('plus')} Video hochladen</button>`;
  const head = `
    <div class="page-head">
      <div class="page-head-text">
        <h1 class="page-title">Kurzvideos</h1>
        <p class="page-sub">Echte Stimmen im Hochformat. Like, kommentiere und teile, was dich berührt – und melde verdächtige Inhalte mit einem Klick.</p>
      </div>
      <div class="page-actions">${uploadBtn}</div>
    </div>`;

  if (single) {
    return `
      <div class="page narrow">
        <a class="back-link" href="#/feed">${icon('back')} Zurück zum Feed</a>
        <div class="feed-wrap">${videoCard(single)}</div>
        <p class="feed-end">Du siehst dir ein einzelnes Video an. <a href="#/feed">Weitere Videos entdecken</a></p>
      </div>`;
  }

  const toolbar = `
    <div class="feed-toolbar">
      <div class="segmented" role="tablist" aria-label="Feed-Sortierung">
        <button class="seg-btn ${state.feedTab === 'foryou' ? 'active' : ''}" type="button" role="tab" aria-selected="${state.feedTab === 'foryou'}" data-action="feed-tab" data-tab="foryou">${icon('sparkles')} Für dich</button>
        <button class="seg-btn ${state.feedTab === 'chronological' ? 'active' : ''}" type="button" role="tab" aria-selected="${state.feedTab === 'chronological'}" data-action="feed-tab" data-tab="chronological">${icon('clock')} Chronologisch</button>
      </div>
      <p class="hint">${state.feedTab === 'foryou'
        ? 'Für dich mischt Frische, Interaktion und einen Extrabonus für kleine Creator (weniger als 3 aktive Videos). So bekommen neue Stimmen Sichtbarkeit.'
        : 'Chronologisch: Die neuesten Videos zuerst. Jede Stimme bekommt ihren Platz – ohne versteckte Reihenfolge.'}</p>
    </div>`;

  let list;
  if (!items.length) {
    list = emptyState('live', state.feedTab === 'foryou' ? 'Noch keine Videos im Feed' : 'Noch keine Videos vorhanden',
      'Lade das erste Kurzvideo hoch und eröffne den Feed. 9:16-Hochformat, maximal 80 MB.',
      `<button class="btn btn-primary" type="button" data-action="upload-video">${icon('plus')} Erstes Video hochladen</button>`);
  } else {
    list = `<div class="feed-wrap">${items.map(videoCard).join('')}</div>
      ${hasMore && state.feedLimit < 50
        ? `<div class="center mt-3"><button class="btn btn-secondary" type="button" data-action="feed-more">Mehr laden</button></div>`
        : '<p class="feed-end">Du bist auf dem neuesten Stand. Bleib fair und respektvoll.</p>'}`;
  }
  return `<div class="page narrow">${head}${toolbar}${list}</div>`;
}

/* ---------- Kommentare ---------- */
function commentHtml(c) {
  const a = c.author;
  return `
    <div class="comment-item">
      ${avatar(a, 'sm')}
      <div class="comment-main">
        <div class="comment-head">
          <a class="comment-author" href="#/profile/${a.id}">${esc(a.display_name)}</a>
          ${verifiedBadge(a)}${staffChip(a)}
          <span class="comment-time">${esc(timeAgo(c.created_at))}</span>
        </div>
        <div class="comment-body">${esc(c.body)}</div>
        ${c.safety_warning ? `<div class="mt-1">${safetyBanner(c.safety_warning)}</div>` : ''}
        <div class="comment-tools">
          ${a.id !== state.me.id ? `<button class="link-btn" type="button" data-action="report" data-type="comment" data-id="${c.id}" data-label="Kommentar von ${esc(a.display_name)}">Melden</button>` : ''}
          ${c.can_delete ? `<button class="link-btn link-danger" type="button" data-action="comment-delete" data-video="${c.video_id}" data-id="${c.id}">Löschen</button>` : ''}
        </div>
      </div>
    </div>`;
}

async function openComments(videoId, warning = null) {
  const data = await api(`/videos/${videoId}/comments`);
  const comments = data.items;
  const body = `
    ${warning ? `<div class="mb-2">${safetyBanner(warning)}</div>` : ''}
    <div class="comment-list">
      ${comments.length ? comments.map(commentHtml).join('') : '<p class="muted small">Noch keine Kommentare. Schreib den ersten – freundlich und respektvoll.</p>'}
    </div>
    <form class="comment-form" data-form="comment" novalidate>
      <input type="hidden" name="video_id" value="${videoId}">
      <label class="label" for="comment-input">Kommentar schreiben</label>
      <textarea class="textarea" id="comment-input" name="body" maxlength="1000" required placeholder="Was denkst du über dieses Video?"></textarea>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <span class="hint">Automatische Scam-Prüfung aktiv. Teile niemals Zahlungsdaten oder Codes.</span>
        <button class="btn btn-primary" type="submit">${icon('send')} Senden</button>
      </div>
    </form>`;
  openModal({
    title: 'Kommentare',
    sub: `${comments.length} ${comments.length === 1 ? 'Kommentar' : 'Kommentare'} · Öffentlich sichtbar`,
    body
  });
}

/* ---------- Video-Upload ---------- */
function openUploadModal() {
  const body = `
    <form class="stack" data-form="upload-video" enctype="multipart/form-data" novalidate>
      <div class="field">
        <label class="label" for="video-file">Videodatei</label>
        <input class="file-input" id="video-file" name="file" type="file" accept="video/mp4,video/webm,video/quicktime,video/x-m4v,.mp4,.webm,.mov,.m4v" required>
        <span class="hint">9:16-Hochformat empfohlen. MP4, MOV, M4V oder WebM, maximal 80 MB. Bitte lade nur Videos hoch, deren Rechte du besitzt.</span>
      </div>
      <div class="field">
        <label class="label" for="video-caption">Bildunterschrift</label>
        <textarea class="textarea" id="video-caption" name="caption" maxlength="300" placeholder="Worum geht es in deinem Video? (optional)"></textarea>
        <span class="hint">Maximal 300 Zeichen. Unverifizierte Konten: bis 5 Videos pro 24 Stunden, verifizierte: bis 20.</span>
      </div>
      <div class="alert alert-warn">${icon('shield')}<div>Sicherheitstipp: Teile in Videos und Bildunterschriften keine privaten Adressen, Ausweisdaten oder Zahlungsinformationen.</div></div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('plus')} Video veröffentlichen</button>
      </div>
    </form>`;
  openModal({ title: 'Video hochladen', sub: 'Dein Beitrag für den Kurzvideo-Feed', body });
}

/* ---------- Kontaktanfrage ---------- */
function openContactModal(userId, name) {
  const body = `
    <form class="stack" data-form="contact-request" novalidate>
      <input type="hidden" name="receiver_id" value="${userId}">
      ${alertBox('info', 'Kontaktanfragen sind bewusst begrenzt: Unverifizierte Konten dürfen 3 Anfragen pro 24 Stunden senden und höchstens 5 offen haben. Mit der kostenlosen Verifizierung steigt das Limit auf 20 pro 24 Stunden.')}
      <div class="field">
        <label class="label" for="contact-note">Kurze Vorstellung (optional)</label>
        <textarea class="textarea" id="contact-note" name="note" maxlength="200" placeholder="Hi! Ich bin … und würde mich gern austauschen."></textarea>
        <span class="hint">Schreibe keine Zahlungsdaten und keine Codes. Die erste Nachricht kann erst nach Annahme gesendet werden.</span>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('send')} Anfrage an ${esc(name)} senden</button>
      </div>
    </form>`;
  openModal({ title: 'Kontaktanfrage senden', sub: `An ${esc(name)} – erst nach Annahme entsteht ein Chat.`, body });
}

/* ---------- Melden mit Beweissicherung ---------- */
function openReportModal(targetType, targetId, label) {
  const reasons = (state.meta && state.meta.report_reasons) || [];
  const options = reasons.map((r) => `<option value="${esc(r.value)}">${esc(r.label)}</option>`).join('');
  const body = `
    <form class="stack" data-form="report" enctype="multipart/form-data" novalidate>
      <input type="hidden" name="target_type" value="${esc(targetType)}">
      <input type="hidden" name="target_id" value="${esc(targetId)}">
      <div class="card-soft small">
        <span class="strong">Gemeldeter Inhalt:</span> ${esc(label || TARGET_LABELS[targetType] || 'Inhalt')}
      </div>
      <div class="field">
        <label class="label" for="report-reason">Warum meldest du diesen Inhalt?</label>
        <select class="select" id="report-reason" name="reason" required>${options}</select>
      </div>
      <div class="field">
        <label class="label" for="report-details">Was ist passiert? (optional)</label>
        <textarea class="textarea" id="report-details" name="details" maxlength="1500" placeholder="Beschreibe kurz den Vorfall. Bei Betrug: Wurde Geld oder eine Zahlung gefordert?"></textarea>
      </div>
      <div class="field">
        <label class="label" for="report-evidence">Beweismittel anhängen (optional)</label>
        <input class="file-input" id="report-evidence" name="evidence_file" type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime,.jpg,.jpeg,.png,.webp,.mp4,.mov,.m4v,.webm">
        <span class="hint">Bild oder Video, maximal 15 MB. Ein Schnappschuss des gemeldeten Inhalts wird automatisch gesichert.</span>
      </div>
      <div class="safety-banner">${icon('shield')}<div><strong>Deine Sicherheit ist uns wichtig.</strong>Überweise kein Geld und teile keine Zahlungsdaten, Zugangsdaten oder Codes. Das Sicherheitsteam prüft jede Meldung von Hand.</div></div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('flag')} Meldung absenden</button>
      </div>
    </form>`;
  openModal({ title: 'Inhalt melden', sub: 'Sicherheitszentrale · Beweissicherung inklusive', body });
}

/* ---------- Profil & Verifizierung ---------- */
function verificationForm(me, prefillName) {
  const docTypes = (state.meta && state.meta.verification_document_types) || { id_card: 'Personalausweis', passport: 'Reisepass', residence_permit: 'Aufenthaltstitel' };
  const options = Object.entries(docTypes).map(([value, label]) => `<option value="${esc(value)}">${esc(label)}</option>`).join('');
  return `
    <form class="stack" data-form="verification" enctype="multipart/form-data" novalidate>
      ${alertBox('info', 'Die Verifizierung ist kostenlos und nicht käuflich. Das Echtheitszeichen bestätigt die geprüfte Identität – es ist keine Garantie für ehrliches Verhalten.')}
      <div class="form-grid">
        <div class="field">
          <label class="label" for="verif-name">Prüfname (laut Ausweis)</label>
          <input class="input" id="verif-name" name="full_name" type="text" value="${esc(prefillName || me.legal_name)}" maxlength="120" required autocomplete="name">
          <span class="hint">Muss mit dem bei der Registrierung angegebenen Klarnamen übereinstimmen.</span>
        </div>
        <div class="field">
          <label class="label" for="verif-doctype">Ausweisart</label>
          <select class="select" id="verif-doctype" name="document_type" required>${options}</select>
        </div>
        <div class="field">
          <label class="label" for="verif-number">Ausweisnummer</label>
          <input class="input" id="verif-number" name="document_number" type="text" maxlength="40" required autocomplete="off" placeholder="z. B. T22000129">
          <span class="hint">Gespeichert werden nur die letzten 4 Zeichen und eine nicht umkehrbare Prüfsumme.</span>
        </div>
        <div class="field">
          <label class="label" for="verif-file">Lichtbild oder Scan (optional)</label>
          <input class="file-input" id="verif-file" name="document_file" type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp">
          <span class="hint">JPG, PNG oder WebP, maximal 8 MB. Nur das Sicherheitsteam kann die Datei öffnen.</span>
        </div>
        <div class="field full">
          <label class="label" for="verif-motivation">Kurze Begründung (optional)</label>
          <textarea class="textarea" id="verif-motivation" name="motivation" maxlength="500" placeholder="Warum möchtest du verifiziert werden?"></textarea>
        </div>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <span class="hint">Klarname, Geburtsdatum und Prüfdaten sind niemals öffentlich sichtbar.</span>
        <button class="btn btn-primary" type="submit">${icon('shieldCheck')} Kostenlose Prüfung einreichen</button>
      </div>
    </form>`;
}

function profileVideoCard(v) {
  return `
    <div class="card card-pad profile-video-item">
      <video src="${esc(v.video_url)}" controls playsinline preload="metadata" aria-label="Video von ${esc(v.author.display_name)}"></video>
      <p class="small muted preline">${esc(v.caption || 'Ohne Bildunterschrift')}</p>
      <div class="row-between row-wrap">
        <span class="tiny muted">${esc(timeAgo(v.created_at))} · ${v.like_count} Likes · ${v.comment_count} Kommentare</span>
        <div class="row row-wrap">
          <button class="act-btn ${v.liked_by_me ? 'liked' : ''}" type="button" data-action="like" data-id="${v.id}" aria-label="Gefällt mir" aria-pressed="${v.liked_by_me ? 'true' : 'false'}">${icon('heart')}<span data-like-count>${v.like_count}</span></button>
          <button class="act-btn" type="button" data-action="open-comments" data-id="${v.id}" aria-label="Kommentare ansehen">${icon('comment')}<span>${v.comment_count}</span></button>
          <a class="act-btn" href="#/video/${v.id}">${icon('play')}<span>Im Feed</span></a>
        </div>
      </div>
    </div>`;
}

async function renderProfile(userId) {
  const own = !userId || Number(userId) === state.me.id;
  const uid = own ? state.me.id : Number(userId);
  const [profileRes, videosRes] = await Promise.all([api(`/users/${uid}`), api(`/users/${uid}/videos`)]);
  let profile = profileRes.profile;
  const videos = videosRes.items;
  let verif = null;
  if (own) {
    const [meRes, verifRes] = await Promise.all([api('/auth/me'), api('/verification/me')]);
    state.me = meRes.user;
    verif = verifRes;
  }
  const isMine = !!profile.is_self;
  const staffLabel = staffChip(profile);
  const actions = isMine ? '' : `
    <div class="profile-actions">
      <button class="btn btn-primary" type="button" data-action="contact-request" data-id="${profile.id}" data-name="${esc(profile.display_name)}">${icon('send')} Kontakt anfragen</button>
      <button class="btn btn-secondary" type="button" data-action="report" data-type="profile" data-id="${profile.id}" data-label="Profil von ${esc(profile.display_name)}">${icon('flag')} Melden</button>
    </div>`;
  let verifyStat = profile.is_verified ? 'Verifiziert' : 'Nicht verifiziert';
  if (isMine && verif && verif.request && verif.request.status === 'pending') verifyStat = 'Prüfung läuft';
  const profileHead = `
    <div class="card profile-head">
      <div class="profile-cover"></div>
      <div class="profile-head-body">
        <div class="profile-top">
          ${avatar(profile, 'xl')}
          <div class="profile-ident">
            <h1>${esc(profile.display_name)} ${verifiedBadge(profile)}</h1>
            <div class="handle">
              <span class="chip chip-neutral">${esc(profile.role_label)}</span>${staffLabel}
              <span>Dabei seit ${esc(fmtDate(profile.created_at))}</span>
              ${profile.is_verified && profile.verified_at ? `<span>· verifiziert seit ${esc(fmtDate(profile.verified_at))}</span>` : ''}
            </div>
          </div>
          ${actions}
        </div>
        ${isMine && state.me.warning_count > 0 ? `<div class="mt-2">${alertBox('warn', `Du hast ${state.me.warning_count} Verwarnung${state.me.warning_count === 1 ? '' : 'en'}. Bitte beachte die Community-Regeln, damit dein Konto aktiv bleibt.`, 'warning')}</div>` : ''}
        <div class="stat-grid">
          <div class="stat"><div class="stat-value">${profile.stats.videos}</div><div class="stat-label">Videos</div></div>
          <div class="stat"><div class="stat-value">${profile.stats.likes_received}</div><div class="stat-label">Erhaltene Likes</div></div>
          <div class="stat"><div class="stat-value">${esc(profile.role === 'unverified' ? 'Basis' : 'Geprüft')}</div><div class="stat-label">${isMine ? esc(verifyStat) : (profile.is_verified ? 'Identität bestätigt' : 'Noch nicht verifiziert')}</div></div>
        </div>
      </div>
    </div>`;

  let ownSections = '';
  if (isMine && verif) {
    const req = verif.request;
    let verificationCard = '';
    if (verif.is_verified) {
      verificationCard = `
        <div class="verify-banner">
          <div class="verify-banner-icon">${icon('shieldCheck')}</div>
          <div class="grow">
            <div class="row row-wrap"><strong>Dein Konto ist verifiziert.</strong>${verifiedBadge(profile)}</div>
            <p class="small muted mt-1">${esc(verif.badge_tooltip)}</p>
            ${req ? `<p class="tiny muted mt-1">Freigeschaltet am ${esc(fmtDateTime(req.reviewed_at))}${req.review_note ? ` · ${esc(req.review_note)}` : ''}</p>` : ''}
          </div>
        </div>`;
    } else if (req && req.status === 'pending') {
      verificationCard = `
        <div class="verify-banner pending">
          <div class="verify-banner-icon">${icon('clock')}</div>
          <div class="grow">
            <div class="row row-wrap"><strong>Deine Identitätsprüfung ist eingegangen.</strong><span class="chip chip-amber">In Prüfung</span></div>
            <p class="small muted mt-1">Das Sicherheitsteam prüft deinen Antrag von Hand. Die Verifizierung ist kostenlos und nicht käuflich. Du bekommst hier Bescheid, sobald entschieden wurde.</p>
            <p class="tiny muted mt-1">Eingereicht am ${esc(fmtDateTime(req.created_at))} · Ausweisart: ${esc(req.document_type_label)} · Nummer: •••• ${esc(req.doc_last4)}${req.has_document ? ' · Dokument liegt vor' : ' · ohne Dokument'}</p>
          </div>
        </div>`;
    } else {
      verificationCard = `
        ${req && req.status === 'rejected' ? `
          <div class="verify-banner rejected mb-2">
            <div class="verify-banner-icon">${icon('warning')}</div>
            <div class="grow">
              <div class="row row-wrap"><strong>Dein letzter Prüfantrag wurde nicht freigeschaltet.</strong><span class="chip chip-red">Abgelehnt</span></div>
              <p class="small mt-1"><span class="strong">Begründung des Sicherheitsteams:</span> ${esc(req.review_note || 'Keine Begründung hinterlegt.')}</p>
              <p class="tiny muted mt-1">Du kannst den Antrag mit korrigierten Angaben erneut kostenlos einreichen.</p>
            </div>
          </div>` : ''}
        ${verificationForm(state.me, req && req.full_name ? req.full_name : state.me.legal_name)}`;
    }
    ownSections = `
      <section class="card card-pad" id="verification-section">
        <div class="section-head mb-1"><div><h2 class="card-title">${icon('shieldCheck')} Kostenlose Verifizierung</h2><p class="card-sub" style="margin-bottom:0">Freiwillig, kostenlos und nicht käuflich. Das Echtheitszeichen bestätigt die geprüfte Identität – nicht käuflich, keine Garantie für ehrliches Verhalten.</p></div></div>
        ${verificationCard}
      </section>
      <div class="grid grid-2">
        <section class="card card-pad">
          <h2 class="card-title">${icon('user')} Profil</h2>
          <p class="card-sub">Diese Angaben sind öffentlich sichtbar.</p>
          <form class="stack-sm" data-form="avatar" enctype="multipart/form-data" novalidate>
            <label class="label" for="avatar-file">Profilbild ändern</label>
            <div class="row row-wrap">
              <input class="file-input grow" id="avatar-file" name="file" type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" required>
              <button class="btn btn-secondary" type="submit">${icon('image')} Hochladen</button>
            </div>
            <span class="hint">JPG, PNG oder WebP, maximal 5 MB.</span>
            ${formErrorSlot()}
          </form>
          <hr class="divider">
          <form class="stack-sm" data-form="profile-settings" novalidate>
            <label class="label" for="display-name">Öffentlicher Künstlername</label>
            <div class="row row-wrap">
              <input class="input grow" id="display-name" name="display_name" type="text" maxlength="30" value="${esc(state.me.display_name)}" required>
              <button class="btn btn-secondary" type="submit">Speichern</button>
            </div>
            <span class="hint">2 bis 30 Zeichen. Klarname, E-Mail und Geburtsdatum bleiben privat.</span>
            ${formErrorSlot()}
          </form>
        </section>
        <section class="card card-pad">
          <h2 class="card-title">${icon('shield')} Sicherheit &amp; Sitzung</h2>
          <p class="card-sub">Mehr Schutz kostet nichts – du entscheidest.</p>
          <div class="switch-row">
            <div class="grow">
              <div class="strong">Erweiterter Sicherheitsmodus</div>
              <p class="hint mt-1">Nur verifizierte Mitglieder können dir Kontaktanfragen senden. Links von unverifizierten Konten werden in Kommentaren unter deinen Videos und in deinen Chats blockiert. Bilder in Chats erlaubt dieser Modus nur verifizierten Mitgliedern, nachdem du geantwortet hast.</p>
            </div>
            <label class="switch" title="Erweiterten Sicherheitsmodus ein- oder ausschalten">
              <input type="checkbox" data-role="extended-safety-toggle" aria-label="Erweiterten Sicherheitsmodus einschalten" ${state.me.extended_safety ? 'checked' : ''}>
              <span class="switch-track"></span>
            </label>
          </div>
          <div class="row row-wrap mt-2">
            <span class="chip ${state.me.extended_safety ? 'chip-green' : 'chip-neutral'}">${state.me.extended_safety ? 'Aktiv' : 'Aus'}</span>
            <span class="tiny muted">Gilt sofort für neue Anfragen, Kommentare und Nachrichten.</span>
          </div>
          <hr class="divider">
          <div class="row-between row-wrap">
            <div><div class="strong small">Angemeldet als</div><div class="small muted">${esc(state.me.email)}</div></div>
            <button class="btn btn-secondary" type="button" data-action="logout">${icon('logout')} Abmelden</button>
          </div>
        </section>
      </div>`;
  }

  const videoSection = `
    <section>
      <div class="section-head">
        <div><h2>${isMine ? 'Deine Videos' : 'Videos von ' + esc(profile.display_name)}</h2><p>${videos.length} ${videos.length === 1 ? 'Beitrag' : 'Beiträge'} im Kurzvideo-Feed</p></div>
        ${isMine ? `<button class="btn btn-primary btn-sm" type="button" data-action="upload-video">${icon('plus')} Video hochladen</button>` : ''}
      </div>
      ${videos.length ? `<div class="grid grid-2">${videos.map(profileVideoCard).join('')}</div>`
        : emptyState('live', isMine ? 'Noch keine eigenen Videos' : 'Noch keine Videos', isMine ? 'Lade dein erstes Kurzvideo hoch. Kleine Creator bekommen im „Für dich“-Feed einen Extrabonus.' : 'Dieses Mitglied hat noch keine Videos veröffentlicht.')}
    </section>`;

  return `
    <div class="page mid">
      ${isMine ? '' : `<a class="back-link" href="#/feed">${icon('back')} Zurück zum Feed</a>`}
      <div class="stack-lg">
        ${profileHead}
        ${ownSections ? `<div class="stack-lg">${ownSections}</div>` : ''}
        ${videoSection}
      </div>
    </div>`;
}
