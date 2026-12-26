'use strict';
/* YOULO Frontend – Teil 4: Communitys, Themenräume, Musik-Schnittstelle */

function openCommunityCreateModal() {
  const body = `
    <form class="stack" data-form="community-create" novalidate>
      ${alertBox('info', 'Nur verifizierte Mitglieder können neue Communitys gründen. Die Verifizierung ist kostenlos. Als Gründer wirst du automatisch Mitglied und kannst die Community nicht verlassen.')}
      <div class="field">
        <label class="label" for="comm-name">Name der Community</label>
        <input class="input" id="comm-name" name="name" type="text" minlength="3" maxlength="60" required placeholder="z. B. Songwriting & Feedback">
      </div>
      <div class="field">
        <label class="label" for="comm-topic">Thema</label>
        <input class="input" id="comm-topic" name="topic" type="text" maxlength="40" placeholder="z. B. Musik, Aufklärung, Unterhaltung">
      </div>
      <div class="field">
        <label class="label" for="comm-desc">Beschreibung</label>
        <textarea class="textarea" id="comm-desc" name="description" maxlength="500" placeholder="Worum geht es in dieser Community? Welche Regeln gelten?"></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('users')} Community gründen</button>
      </div>
    </form>`;
  openModal({ title: 'Community gründen', sub: 'Ein eigener Themenraum für echte Community', body });
}

function openSongModal() {
  const body = `
    <form class="stack" data-form="song-create" novalidate>
      ${alertBox('info', 'Die Songbühne ist in Phase 1 als Schnittstelle vorbereitet. Du reichst Titel und Beschreibung ein; die Audio-Wiedergabe wird in Phase 2 ergänzt.')}
      <div class="form-grid">
        <div class="field">
          <label class="label" for="song-title">Songtitel</label>
          <input class="input" id="song-title" name="title" type="text" maxlength="100" required placeholder="z. B. Nachtfahrt">
        </div>
        <div class="field">
          <label class="label" for="song-artist">Künstler*in</label>
          <input class="input" id="song-artist" name="artist" type="text" maxlength="80" required value="${esc(state.me.display_name)}">
        </div>
      </div>
      <div class="field">
        <label class="label" for="song-desc">Beschreibung</label>
        <textarea class="textarea" id="song-desc" name="description" maxlength="500" placeholder="Worum geht es in dem Song? Wer hat mitgewirkt?"></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('music')} Song präsentieren</button>
      </div>
    </form>`;
  openModal({ title: 'Song präsentieren', sub: 'Musik-Schnittstelle · Phase 1', body });
}

function openRadioModal() {
  const body = `
    <form class="stack" data-form="radio-create" novalidate>
      ${alertBox('info', 'Kündige eine Radiosendung an. Der Live-Stream wird in Phase 2 angeschlossen; die Sendung erscheint bis dahin als geplanter Eintrag in der Musik-Sektion.')}
      <div class="field">
        <label class="label" for="radio-title">Sendungstitel</label>
        <input class="input" id="radio-title" name="title" type="text" minlength="3" maxlength="100" required placeholder="z. B. YOULO Radio: Indie-Stunde">
      </div>
      <div class="field">
        <label class="label" for="radio-desc">Beschreibung</label>
        <textarea class="textarea" id="radio-desc" name="description" maxlength="500" placeholder="Was erwartet die Hörer*innen?"></textarea>
      </div>
      <div class="field">
        <label class="label" for="radio-schedule">Geplanter Zeitpunkt (optional)</label>
        <input class="input" id="radio-schedule" name="scheduled_at" type="datetime-local">
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-primary" type="submit">${icon('radio')} Sendung ankündigen</button>
      </div>
    </form>`;
  openModal({ title: 'Radiosendung ankündigen', sub: 'Live-Radio-Schnittstelle · Phase 1', body });
}

async function renderCommunities() {
  const [commData, radioData, songData] = await Promise.all([api('/communities'), api('/music/radio'), api('/music/songs')]);
  const comms = commData.items;
  const shows = radioData.items;
  const songs = songData.items;
  const verified = isVerified(state.me);
  const commIcons = ['music', 'shieldCheck', 'sparkles'];
  const commColors = ['', 'purple', 'orange'];

  const communityCards = comms.map((c, i) => `
    <a class="card comm-card" href="#/communities/${c.id}">
      <div class="row-between">
        <div class="comm-icon ${commColors[i % 3]}">${icon(commIcons[i % 3])}</div>
        <span class="chip chip-neutral">${esc(c.topic || 'Community')}</span>
      </div>
      <h3>${esc(c.name)}</h3>
      <p>${esc(c.description || 'Keine Beschreibung vorhanden.')}</p>
      <div class="comm-meta">
        <span class="row" style="gap:5px">${icon('users')} ${c.member_count} Mitglieder</span>
        <span class="row" style="gap:5px">${icon('comment')} ${c.post_count} Beiträge</span>
        ${c.joined_by_me ? '<span class="chip chip-green">Beigetreten</span>' : ''}
        ${c.is_owner ? '<span class="chip chip-purple">Deine Community</span>' : ''}
      </div>
    </a>`).join('');

  const showCards = shows.length ? shows.map((s, i) => `
    <div class="track-card">
      <div class="track-cover ${i % 2 ? 'orange' : 'teal'}">${icon('radio')}</div>
      <div class="grow">
        <div class="row row-wrap"><span class="track-title">${esc(s.title)}</span><span class="chip ${s.status === 'live' ? 'chip-red' : s.status === 'offline' ? 'chip-neutral' : 'chip-purple'}">${s.status === 'live' ? 'Live' : s.status === 'offline' ? 'Offline' : 'Geplant'}</span></div>
        <div class="track-artist">${s.host ? esc(s.host.display_name) : 'YOULO Radio'}${s.scheduled_at ? ` · ${esc(fmtDateTime(s.scheduled_at))}` : ''}</div>
        ${s.description ? `<div class="tiny muted mt-1">${esc(s.description)}</div>` : ''}
        ${s.status === 'planned' ? '<div class="tiny muted mt-1">Stream wird in Phase 2 angeschlossen.</div>' : ''}
      </div>
    </div>`).join('')
    : '<p class="muted small">Noch keine Radiosendungen angekündigt.</p>';

  const songCards = songs.length ? songs.map((s, i) => `
    <div class="track-card">
      <div class="track-cover ${i % 3 === 0 ? '' : i % 3 === 1 ? 'teal' : 'orange'}">${icon('music')}</div>
      <div class="grow">
        <div class="track-title">${esc(s.title)}</div>
        <div class="track-artist">${esc(s.artist)}${s.submitted_by ? ` · eingereicht von ${esc(s.submitted_by.display_name)}` : ''}</div>
        ${s.description ? `<div class="tiny muted mt-1">${esc(s.description)}</div>` : ''}
      </div>
    </div>`).join('')
    : '<p class="muted small">Noch keine Songs präsentiert.</p>';

  return `
    <div class="page">
      <div class="page-head">
        <div class="page-head-text">
          <h1 class="page-title">Communitys &amp; Musik</h1>
          <p class="page-sub">Themenräume für Musik, Aufklärung und Unterhaltung. Kleine Künstler*innen finden hier Feedback, Kooperationen und ein Publikum.</p>
        </div>
        <div class="page-actions">
          ${verified
            ? `<button class="btn btn-primary" type="button" data-action="community-create">${icon('plus')} Community gründen</button>`
            : `<a class="btn btn-secondary" href="#/profile">${icon('shieldCheck')} Kostenlos verifizieren</a>`}
        </div>
      </div>

      <div class="stack-lg">
        <section>
          <div class="section-head"><div><h2>Communitys</h2><p>${comms.length} Themenräume · Beitreten ist für alle Mitglieder kostenlos.</p></div></div>
          ${comms.length ? `<div class="grid grid-auto">${communityCards}</div>`
            : emptyState('users', 'Noch keine Communitys', 'Gründe die erste Community oder warte auf verifizierte Mitglieder.')}
        </section>

        <section>
          <div class="section-head">
            <div><h2>Musik &amp; Radio</h2><p>${esc(radioData.phase_note || 'Schnittstelle für Live-Radio und Songpräsentationen vorbereitet.')}</p></div>
            <div class="page-actions">
              ${verified
                ? `<button class="btn btn-secondary btn-sm" type="button" data-action="radio-create">${icon('radio')} Sendung ankündigen</button>
                   <button class="btn btn-secondary btn-sm" type="button" data-action="song-create">${icon('music')} Song präsentieren</button>`
                : '<span class="hint">Radiosendungen und Songpräsentationen sind für verifizierte Mitglieder freigeschaltet.</span>'}
            </div>
          </div>
          <div class="music-grid">
            <div class="card card-pad">
              <h3 class="card-title">${icon('radio')} Live-Radio</h3>
              <p class="card-sub">Geplante Sendungen aus der Community</p>
              <div class="stack-sm">${showCards}</div>
            </div>
            <div class="card card-pad">
              <h3 class="card-title">${icon('music')} Songbühne</h3>
              <p class="card-sub">Songpräsentationen unabhängiger Künstler*innen</p>
              <div class="stack-sm">${songCards}</div>
            </div>
          </div>
        </section>
      </div>
    </div>`;
}

async function renderCommunity(communityId) {
  const [commData, postData] = await Promise.all([api(`/communities/${encodeURIComponent(communityId)}`), api(`/communities/${encodeURIComponent(communityId)}/posts`)]);
  const c = commData.community;
  const posts = postData.items;
  const warning = state.communityWarnings[c.id] || null;

  let joinAction;
  if (c.is_owner) joinAction = '<span class="chip chip-green">Deine Community</span>';
  else if (c.joined_by_me) joinAction = `<button class="btn btn-secondary" type="button" data-action="community-leave" data-id="${c.id}">${icon('logout')} Verlassen</button>`;
  else joinAction = `<button class="btn btn-primary" type="button" data-action="community-join" data-id="${c.id}">${icon('plus')} Beitreten</button>`;

  const hero = `
    <div class="comm-hero">
      <div class="row row-wrap"><span class="chip chip-purple">${esc(c.topic || 'Community')}</span>${c.joined_by_me ? '<span class="chip chip-green">Beigetreten</span>' : ''}</div>
      <h1>${esc(c.name)}</h1>
      <p>${esc(c.description || 'Keine Beschreibung vorhanden.')}</p>
      <div class="comm-meta">
        <span class="row" style="gap:6px">${icon('users')} ${c.member_count} Mitglieder</span>
        <span class="row" style="gap:6px">${icon('comment')} ${c.post_count} Beiträge</span>
      </div>
      <div class="row row-wrap" style="margin-top:16px">${joinAction}</div>
    </div>`;

  const newPostForm = c.joined_by_me ? `
    <form class="card card-pad stack-sm" data-form="community-post" novalidate>
      <input type="hidden" name="community_id" value="${c.id}">
      <label class="label" for="post-body">Neuer Beitrag in „${esc(c.name)}“</label>
      <textarea class="textarea" id="post-body" name="body" maxlength="2000" required placeholder="Teile eine Idee, stelle eine Frage oder gib Feedback …"></textarea>
      ${warning ? safetyBanner(warning) : ''}
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <span class="hint">Schreibe respektvoll. Bei verdächtigen Zahlungsaufforderungen erscheint automatisch ein Sicherheitshinweis.</span>
        <button class="btn btn-primary" type="submit">${icon('send')} Veröffentlichen</button>
      </div>
    </form>`
    : alertBox('info', 'Tritt der Community bei, um Beiträge zu schreiben und mitzudiskutieren. Lesen kannst du alle Beiträge schon jetzt.', 'users');

  const postCards = posts.length ? posts.map((p) => {
    const a = p.author;
    return `
      <article class="card post-card">
        <div class="post-head">
          ${avatar(a, 'sm')}
          <div class="grow">
            <a class="post-author" href="#/profile/${a.id}">${esc(a.display_name)}</a> ${verifiedBadge(a)} ${staffChip(a)}
            <div class="tiny muted">${esc(timeAgo(p.created_at))} · ${esc(fmtDateTime(p.created_at))}</div>
          </div>
        </div>
        <div class="post-body">${esc(p.body)}</div>
        ${p.safety_warning ? `<div class="mt-2">${safetyBanner(p.safety_warning)}</div>` : ''}
        <div class="post-actions">
          ${a.id !== state.me.id ? `<button class="link-btn" type="button" data-action="report" data-type="community_post" data-id="${p.id}" data-label="Beitrag von ${esc(a.display_name)} in ${esc(c.name)}">Melden</button>` : ''}
          ${p.can_delete ? `<button class="link-btn link-danger" type="button" data-action="post-delete" data-community="${c.id}" data-id="${p.id}">Löschen</button>` : ''}
        </div>
      </article>`;
  }).join('') : emptyState('comment', 'Noch keine Beiträge', 'Starte die Diskussion und schreibe den ersten Beitrag in dieser Community.');

  return `
    <div class="page mid">
      <a class="back-link" href="#/communities">${icon('back')} Alle Communitys</a>
      <div class="stack-lg">
        ${hero}
        ${newPostForm}
        <section>
          <div class="section-head"><div><h2>Beiträge</h2><p>${posts.length} ${posts.length === 1 ? 'Beitrag' : 'Beiträge'} · Neueste zuerst</p></div></div>
          <div class="stack">${postCards}</div>
        </section>
      </div>
    </div>`;
}
