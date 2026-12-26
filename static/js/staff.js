'use strict';
/* YOULO Frontend – Teil 5: Sicherheitszentrale, Meldungen, Verifizierung, Einsprüche, Rollen */

function reportSnippet(s) {
  if (!s) return 'Kein Schnappschuss vorhanden.';
  if (s.type === 'video') return s.caption || '[Video ohne Bildunterschrift]';
  if (s.type === 'profile') return `Profil von ${s.display_name || 'Unbekannt'}`;
  if (s.type === 'live') return `${s.title || 'Livestream'} · Status: ${s.status || '–'}`;
  return s.body || s.title || s.display_name || s.room_title || '–';
}

function snapshotKvHtml(s) {
  const author = s.author || s.host || s.sender;
  const rows = [];
  if (author) rows.push(['Autor / Host', `${author.display_name || '–'}${author.role ? ` (${author.role})` : ''}`]);
  if (s.title) rows.push(['Titel', s.title]);
  if (s.caption) rows.push(['Bildunterschrift', s.caption]);
  if (s.description) rows.push(['Beschreibung', s.description]);
  if (s.body) rows.push([s.type === 'message' ? 'Nachricht' : 'Inhalt', s.body]);
  if (s.room_title) rows.push(['Raum', s.room_title]);
  if (s.community_name) rows.push(['Community', s.community_name]);
  if (s.video_caption) rows.push(['Video', s.video_caption]);
  if (s.kind) rows.push(['Nachrichtentyp', s.kind === 'image' ? 'Bild' : 'Text']);
  if (s.image_url) rows.push(['Bildzugriff', 'Bild ist der Unterhaltung zugeordnet (nur für Beteiligte und Sicherheitsteam).']);
  if (Array.isArray(s.categories) && s.categories.length) rows.push(['Erkannte Muster', s.categories.join(', ')]);
  if (s.video_id) rows.push(['Video-ID', String(s.video_id)]);
  if (s.room_id) rows.push(['Raum-ID', String(s.room_id)]);
  if (s.conversation_id) rows.push(['Unterhaltung', `#${s.conversation_id}`]);
  rows.push(['Gesichert am', fmtDateTime(s.captured_at)]);
  return `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;
}

function reportCard(r) {
  const subject = r.subject;
  return `
    <article class="card report-card">
      <div class="report-head">
        <span class="chip ${r.priority === 'high' ? 'chip-red' : 'chip-neutral'}">${r.priority === 'high' ? 'Hohe Priorität' : 'Normal'}</span>
        <span class="chip chip-blue">${esc(TARGET_LABELS[r.target_type] || r.target_type)}</span>
        <span class="chip ${r.status === 'open' ? 'chip-amber' : r.status === 'in_review' ? 'chip-purple' : r.status === 'resolved' ? 'chip-green' : 'chip-neutral'}">${esc(REPORT_STATUS_LABELS[r.status] || r.status)}</span>
        ${r.source === 'automatic' ? `<span class="chip chip-orange">${icon('shield')} Automatisch erkannt</span>` : ''}
        <span class="tiny muted">#${r.id}</span>
      </div>
      <div class="report-title">${esc(r.reason_label)}${subject ? ` – ${esc(subject.display_name)}` : ' – Konto unbekannt'}</div>
      <div class="report-snippet">${esc(reportSnippet(r.snapshot))}</div>
      <div class="report-meta">
        <span>Quelle: ${esc(r.reporter.display_name)}</span>
        <span>${esc(fmtDateTime(r.created_at))}</span>
        ${subject ? `<span>Konto: ${esc(statusLabel(subject.status))}${subject.warning_count ? ` · ${subject.warning_count} Verwarnung(en)` : ''}</span>` : ''}
        ${r.evidence_count ? `<span>${r.evidence_count} Beweismittel</span>` : ''}
      </div>
      <div class="report-actions">
        <button class="btn btn-primary btn-sm" type="button" data-action="report-detail" data-id="${r.id}">${icon('search')} Details &amp; entscheiden</button>
        ${r.status === 'resolved' || r.status === 'dismissed' ? `<span class="tiny muted">${esc(r.handled_by ? r.handled_by.display_name : 'Sicherheitsteam')} · ${esc(fmtDateTime(r.handled_at))}</span>` : ''}
      </div>
    </article>`;
}

function renderReportsTab(data) {
  const items = data.items;
  const counts = data.counts || {};
  const filterDefs = [['open', 'Offen'], ['in_review', 'In Prüfung'], ['resolved', 'Erledigt'], ['dismissed', 'Abgelehnt'], ['all', 'Alle']];
  const activeFilter = state.reportFilter || 'open';
  const filtered = activeFilter === 'all' ? items : items.filter((r) => r.status === activeFilter);
  const filterBar = `
    <div class="segmented mb-3" role="tablist" aria-label="Meldungen filtern" style="flex-wrap:wrap">
      ${filterDefs.map(([key, label]) => `<button class="seg-btn ${activeFilter === key ? 'active' : ''}" type="button" role="tab" aria-selected="${activeFilter === key}" data-action="report-filter" data-filter="${key}">${label}${key !== 'all' ? ` (${counts[key] || 0})` : ''}</button>`).join('')}
    </div>`;
  const list = filtered.length
    ? `<div class="stack">${filtered.map(reportCard).join('')}</div>`
    : emptyState('shieldCheck', 'Keine Meldungen in diesem Bereich', 'Sobald Nutzer Inhalte melden oder die automatische Scam-Erkennung anschlägt, erscheinen die Fälle hier.');
  return `${filterBar}${list}`;
}

async function openReportDetailModal(reportId) {
  const r = (await api(`/moderation/reports/${reportId}`)).report;
  const s = r.snapshot || {};
  const acct = r.subject_account;
  const evidence = r.evidence || [];
  const history = r.history || [];
  const evidenceHtml = evidence.length ? `
    <div><h3 class="mb-2">Beweismittel</h3><div class="evidence-list">
      ${evidence.map((e) => `<div class="evidence-item"><div class="grow"><strong>${esc(e.original_name)}</strong><div class="tiny muted">${esc(e.mime_type)} · ${Math.round(e.size_bytes / 1024)} KB · ${esc(fmtDateTime(e.created_at))}</div></div><a href="${esc(e.url)}" target="_blank" rel="noopener">Beweis öffnen</a></div>`).join('')}
    </div></div>` : '';
  const accountHtml = acct ? `
    <div class="snapshot-box">
      <h3 class="mb-2">Gemeldetes Konto</h3>
      <dl class="kv">
        <dt>Name</dt><dd>${esc(acct.display_name)}</dd>
        <dt>E-Mail</dt><dd>${esc(acct.email)}</dd>
        <dt>Rolle</dt><dd>${esc(ROLE_LABELS_LOCAL[acct.role] || acct.role)}${acct.is_verified ? ' · verifiziert' : ''}</dd>
        <dt>Kontostatus</dt><dd>${esc(statusLabel(acct.status))}${acct.suspended_until ? ` bis ${esc(fmtDateTime(acct.suspended_until))}` : ''}</dd>
        <dt>Verwarnungen</dt><dd>${acct.warning_count}</dd>
        <dt>Dabei seit</dt><dd>${esc(fmtDate(acct.created_at))}</dd>
      </dl>
      ${acct.status_reason ? `<p class="small mt-1"><span class="strong">Letzte Begründung:</span> ${esc(acct.status_reason)}</p>` : ''}
    </div>` : '';
  const historyHtml = history.length ? `
    <div><h3 class="mb-2">Frühere Entscheidungen zum Konto</h3><div class="stack-sm">
      ${history.slice(0, 8).map((a) => `<div class="card-soft small"><span class="strong">${esc(ACTION_LABELS[a.action] || a.action)}</span> · ${esc(fmtDateTime(a.created_at))}<div class="muted">${esc(a.reason)}</div></div>`).join('')}
    </div></div>` : '';

  let decisionBlock = '';
  if (r.status === 'open' || r.status === 'in_review') {
    const canAct = !!r.can_act;
    const statusOptions = [['in_review', 'In Prüfung lassen'], ['resolved', 'Erledigt'], ['dismissed', 'Abgelehnt (kein Verstoß)']]
      .map(([v, l]) => `<option value="${v}" ${(r.status === 'in_review' ? 'in_review' : 'resolved') === v ? 'selected' : ''}>${l}</option>`).join('');
    const actionDefs = [['none', 'Keine Maßnahme'], ['warn', 'Verwarnung aussprechen'], ['suspend_user', 'Konto befristet sperren (1–30 Tage)']];
    if (r.target_type !== 'profile') actionDefs.splice(2, 0, ['remove_content', 'Gemeldeten Inhalt entfernen']);
    if (state.me.role === 'admin') actionDefs.push(['ban_user', 'Konto dauerhaft sperren']);
    const actionOptions = actionDefs.map(([v, l]) => `<option value="${v}">${l}</option>`).join('');
    decisionBlock = `
      <hr class="divider">
      <h3 class="mb-2">${icon('shieldCheck')} Entscheidung &amp; Begründung</h3>
      ${!canAct ? `<div class="mb-2">${alertBox('warn', 'Gegen dieses Konto darfst du keine Maßnahme aussprechen (Schutzhierarchie oder eigenes Konto). Du kannst die Meldung nur abschließen.', 'warning')}</div>` : ''}
      <form class="stack" data-form="report-resolve" novalidate>
        <input type="hidden" name="report_id" value="${r.id}">
        <div class="form-grid">
          <div class="field">
            <label class="label" for="resolve-status">Status der Meldung</label>
            <select class="select" id="resolve-status" name="status">${statusOptions}</select>
          </div>
          <div class="field">
            <label class="label" for="resolve-action">Maßnahme</label>
            <select class="select" id="resolve-action" name="action" ${canAct ? '' : 'disabled'}>${actionOptions}</select>
            <span class="hint">Maßnahmen sind nur bei Status „Erledigt“ möglich.</span>
          </div>
          <div class="field">
            <label class="label" for="resolve-days">Sperrdauer in Tagen (nur bei befristeter Sperre)</label>
            <input class="input" id="resolve-days" name="duration_days" type="number" min="1" max="30" value="7" ${canAct ? '' : 'disabled'}>
          </div>
        </div>
        <div class="field">
          <label class="label" for="resolve-note">Begründung (wird protokolliert)</label>
          <textarea class="textarea" id="resolve-note" name="resolution" minlength="3" maxlength="1500" required placeholder="Nachvollziehbare Begründung für die Entscheidung …"></textarea>
          <span class="hint">Bei Sperren wird die Begründung dem betroffenen Konto angezeigt. Dauerhafte Sperren darf nur die Hauptadministration aussprechen.</span>
        </div>
        ${formErrorSlot()}
        <div class="row-between row-wrap">
          <button class="btn btn-ghost" type="button" data-action="close-modal">Schließen</button>
          <button class="btn btn-primary" type="submit">${icon('check')} Entscheidung speichern</button>
        </div>
      </form>`;
  } else {
    decisionBlock = `
      <hr class="divider">
      <div class="alert ${r.status === 'resolved' ? 'alert-success' : 'alert-info'}">${icon(r.status === 'resolved' ? 'shieldCheck' : 'info')}
        <div><strong>${esc(REPORT_STATUS_LABELS[r.status] || r.status)}:</strong> ${esc(r.resolution || 'Keine Begründung hinterlegt.')}
        <div class="tiny mt-1">${esc(r.handled_by ? r.handled_by.display_name : 'Sicherheitsteam')} · ${esc(fmtDateTime(r.handled_at))}${r.action_taken && r.action_taken !== 'none' ? ` · ${esc(ACTION_LABELS[r.action_taken] || r.action_taken)}` : ''}</div></div>
      </div>`;
  }

  const body = `
    <div class="stack">
      <div class="row row-wrap">
        <span class="chip ${r.priority === 'high' ? 'chip-red' : 'chip-neutral'}">${r.priority === 'high' ? 'Hohe Priorität' : 'Normal'}</span>
        <span class="chip chip-blue">${esc(TARGET_LABELS[r.target_type] || r.target_type)} #${r.target_id}</span>
        <span class="chip ${r.status === 'open' ? 'chip-amber' : r.status === 'in_review' ? 'chip-purple' : r.status === 'resolved' ? 'chip-green' : 'chip-neutral'}">${esc(REPORT_STATUS_LABELS[r.status] || r.status)}</span>
        ${r.source === 'automatic' ? '<span class="chip chip-orange">Automatische Scam-Erkennung</span>' : ''}
      </div>
      <div class="snapshot-box">
        <dl class="kv">
          <dt>Grund</dt><dd>${esc(r.reason_label)}</dd>
          <dt>Quelle</dt><dd>${esc(r.reporter.display_name)}</dd>
          <dt>Eingegangen</dt><dd>${esc(fmtDateTime(r.created_at))}</dd>
          <dt>Beschreibung</dt><dd>${esc(r.details || '–')}</dd>
          <dt>Ziel</dt><dd>${esc(TARGET_LABELS[r.target_type] || r.target_type)} #${r.target_id}${r.subject ? ` · ${esc(r.subject.display_name)}` : ''}</dd>
        </dl>
      </div>
      <div><h3 class="mb-2">Gesicherter Beweisschnappschuss</h3><div class="snapshot-box">${snapshotKvHtml(s)}</div></div>
      ${evidenceHtml}
      ${accountHtml}
      ${historyHtml}
      ${decisionBlock}
    </div>`;
  openModal({
    title: `Meldung #${r.id} · ${esc(TARGET_LABELS[r.target_type] || r.target_type)}`,
    sub: `${esc(r.reason_label)} · ${esc(fmtDateTime(r.created_at))}`,
    body, size: 'xwide'
  });
}

/* ---------- Verifizierung ---------- */
function openVerifyReviewModal(requestId, approve, name) {
  const body = `
    <form class="stack" data-form="verify-review" novalidate>
      <input type="hidden" name="request_id" value="${requestId}">
      <input type="hidden" name="approve" value="${approve ? '1' : '0'}">
      ${approve
        ? alertBox('success', `Mit dem Freischalten erhält ${name} das kostenlose Echtheitszeichen. Es bestätigt die geprüfte Identität – nicht käuflich, keine Garantie für ehrliches Verhalten.`, 'shieldCheck')
        : alertBox('warn', `Der Prüfantrag von ${name} wird abgelehnt. Die Person kann es mit korrigierten Angaben erneut kostenlos versuchen. Eine Begründung ist Pflicht.`, 'warning')}
      <div class="field">
        <label class="label" for="verify-note">${approve ? 'Notiz (optional)' : 'Begründung der Ablehnung'}</label>
        <textarea class="textarea" id="verify-note" name="note" maxlength="1000" ${approve ? '' : 'required minlength="5"'} placeholder="${approve ? 'z. B. Prüfdaten stimmen mit dem Konto überein.' : 'z. B. Name stimmt nicht mit dem Klarnamen überein.'}"></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        ${approve
          ? `<button class="btn btn-primary" type="submit">${icon('shieldCheck')} Identität freischalten</button>`
          : `<button class="btn btn-danger-solid" type="submit">${icon('close')} Prüfantrag ablehnen</button>`}
      </div>
    </form>`;
  openModal({ title: approve ? 'Identität freischalten' : 'Prüfantrag ablehnen', sub: esc(name), body });
}

function renderVerificationTab(items) {
  const pending = items.filter((r) => r.status === 'pending');
  const decided = items.filter((r) => r.status !== 'pending').sort((a, b) => String(b.reviewed_at || b.created_at).localeCompare(String(a.reviewed_at || a.created_at)));
  const pendingHtml = pending.length ? pending.map((r) => `
    <article class="card card-pad">
      <div class="row-between row-wrap">
        <div class="row">
          ${avatar({ display_name: r.account.display_name }, 'sm')}
          <div>
            <div class="strong">${esc(r.account.display_name)}</div>
            <div class="small muted">${esc(r.account.email)} · Konto seit ${esc(fmtDate(r.account.created_at))} · Verwarnungen: ${r.account.warning_count}</div>
          </div>
        </div>
        <span class="chip chip-amber">${icon('clock')} In Prüfung</span>
      </div>
      <hr class="divider">
      <dl class="kv">
        <dt>Prüfname</dt><dd>${esc(r.full_name)} <span class="muted">(Klarname im Konto: ${esc(r.account.legal_name)})</span></dd>
        <dt>Geburtsdatum</dt><dd>${esc(fmtDate(r.account.birth_date))} · Konto-Registrierung als erwachsen bestätigt</dd>
        <dt>Ausweisart</dt><dd>${esc(r.document_type_label)}</dd>
        <dt>Ausweisnummer</dt><dd>•••• ${esc(r.doc_last4)} <span class="muted">(nur letzte 4 Zeichen und Prüfsumme gespeichert)</span></dd>
        <dt>Begründung</dt><dd>${esc(r.motivation || '–')}</dd>
        <dt>Prüfdokument</dt><dd>${r.document_url ? `<a href="${esc(r.document_url)}" target="_blank" rel="noopener">Prüfdokument öffnen (nur Sicherheitsteam)</a>` : 'Kein Dokument hochgeladen'}</dd>
        <dt>Eingereicht</dt><dd>${esc(fmtDateTime(r.created_at))}</dd>
      </dl>
      <div class="report-actions mt-2">
        <button class="btn btn-primary btn-sm" type="button" data-action="verify-review" data-id="${r.id}" data-approve="1" data-name="${esc(r.account.display_name)}">${icon('shieldCheck')} Freischalten</button>
        <button class="btn btn-danger btn-sm" type="button" data-action="verify-review" data-id="${r.id}" data-approve="0" data-name="${esc(r.account.display_name)}">${icon('close')} Ablehnen</button>
      </div>
    </article>`).join('')
    : emptyState('shieldCheck', 'Keine offenen Prüfanträge', 'Neue Anträge auf die kostenlose Verifizierung erscheinen hier. Jede Prüfung erfolgt von Hand.');
  const decidedHtml = decided.length ? `
    <section>
      <div class="section-head"><div><h2>Zuletzt entschieden</h2><p>${decided.length} abgeschlossene Prüfanträge</p></div></div>
      <div class="stack-sm">
        ${decided.slice(0, 20).map((r) => `
          <div class="card card-soft">
            <div class="row-between row-wrap">
              <div><strong>${esc(r.account.display_name)}</strong> <span class="muted small">${esc(r.account.email)}</span></div>
              <span class="chip ${r.status === 'approved' ? 'chip-green' : 'chip-red'}">${esc(VERIFY_STATUS_LABELS[r.status] || r.status)}</span>
            </div>
            <div class="small muted mt-1">${esc(r.document_type_label)} · eingereicht ${esc(fmtDateTime(r.created_at))}${r.reviewed_at ? ` · entschieden ${esc(fmtDateTime(r.reviewed_at))}` : ''}</div>
            ${r.review_note ? `<div class="small mt-1"><span class="strong">Notiz:</span> ${esc(r.review_note)}</div>` : ''}
          </div>`).join('')}
      </div>
    </section>` : '';
  return `<div class="stack-lg"><section><div class="section-head"><div><h2>Offene Prüfanträge</h2><p>${pending.length} ${pending.length === 1 ? 'Antrag wartet' : 'Anträge warten'} auf menschliche Prüfung. Die Verifizierung ist immer kostenlos und nicht käuflich.</p></div></div>${pending.length ? `<div class="stack">${pendingHtml}</div>` : pendingHtml}</section>${decidedHtml}</div>`;
}

/* ---------- Einsprüche ---------- */
function openAppealDecideModal(appealId, accept, name) {
  const body = `
    <form class="stack" data-form="appeal-decide" novalidate>
      <input type="hidden" name="appeal_id" value="${appealId}">
      <input type="hidden" name="accept" value="${accept ? '1' : '0'}">
      ${accept
        ? alertBox('success', `Bei Annahme wird das Konto von ${name} sofort wieder aktiv. Die Sperre und ihre Begründung werden aufgehoben.`, 'shieldCheck')
        : alertBox('warn', `Bei Ablehnung bleibt die Sperre von ${name} bestehen. Die Entscheidung wird mit Begründung protokolliert.`, 'warning')}
      <div class="field">
        <label class="label" for="appeal-note">Begründung der Entscheidung</label>
        <textarea class="textarea" id="appeal-note" name="note" minlength="5" maxlength="1500" required placeholder="Nachvollziehbare Begründung …"></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        ${accept
          ? `<button class="btn btn-primary" type="submit">${icon('check')} Einspruch annehmen</button>`
          : `<button class="btn btn-danger-solid" type="submit">${icon('close')} Einspruch ablehnen</button>`}
      </div>
    </form>`;
  openModal({ title: accept ? 'Einspruch annehmen' : 'Einspruch ablehnen', sub: esc(name), body });
}

function renderAppealsTab(data) {
  const items = data.items;
  if (!items.length) return emptyState('lock', 'Keine Einsprüche vorhanden', 'Einsprüche gegen Sperren erscheinen hier. Nur die Hauptadministration entscheidet.');
  return `<div class="stack">${items.map((a) => {
    const u = a.user;
    return `
      <article class="card report-card">
        <div class="report-head">
          <span class="chip ${a.status === 'open' ? 'chip-amber' : a.status === 'accepted' ? 'chip-green' : 'chip-red'}">${esc(APPEAL_STATUS_LABELS[a.status] || a.status)}</span>
          <span class="chip chip-neutral">Aktenzeichen ${esc(a.reference_code)}</span>
          <span class="tiny muted">Eingereicht ${esc(fmtDateTime(a.created_at))}</span>
        </div>
        ${u ? `
          <div class="row">
            ${avatar({ display_name: u.display_name }, 'sm')}
            <div class="grow">
              <div class="strong">${esc(u.display_name)} <span class="muted small">· ${esc(u.email)}</span></div>
              <div class="small muted">Konto: ${esc(statusLabel(u.status))}${u.suspended_until ? ` bis ${esc(fmtDateTime(u.suspended_until))}` : ''} · Rolle: ${esc(ROLE_LABELS_LOCAL[u.role] || u.role)} · Verwarnungen: ${u.warning_count}</div>
              ${u.status_reason ? `<div class="tiny muted mt-1">Sperrgrund: ${esc(u.status_reason)}</div>` : ''}
            </div>
          </div>` : ''}
        <div class="report-snippet">${esc(a.reason)}</div>
        ${a.status !== 'open' ? `
          <div class="alert ${a.status === 'accepted' ? 'alert-success' : 'alert-info'}">${icon(a.status === 'accepted' ? 'shieldCheck' : 'info')}
            <div><strong>${esc(APPEAL_STATUS_LABELS[a.status])}:</strong> ${esc(a.decision_note || 'Keine Begründung hinterlegt.')}
            <div class="tiny mt-1">${esc(a.decided_by ? a.decided_by.display_name : 'Hauptadministration')} · ${esc(fmtDateTime(a.decided_at))}</div></div>
          </div>` : ''}
        ${a.status === 'open' ? (state.me.role === 'admin'
          ? `<div class="report-actions"><button class="btn btn-primary btn-sm" type="button" data-action="appeal-decide" data-id="${a.id}" data-accept="1" data-name="${esc(u ? u.display_name : 'Konto')}">${icon('check')} Annehmen</button><button class="btn btn-danger btn-sm" type="button" data-action="appeal-decide" data-id="${a.id}" data-accept="0" data-name="${esc(u ? u.display_name : 'Konto')}">${icon('close')} Ablehnen</button></div>`
          : '<div class="hint">Entscheidung nur durch die Hauptadministration. Das Sicherheitsteam kann den Fall einsehen und dem Admin-Team melden.</div>') : ''}
      </article>`;
  }).join('')}</div>`;
}

/* ---------- Protokoll & Nutzer ---------- */
function renderActionsTab(items) {
  if (!items.length) return emptyState('clock', 'Noch keine Einträge', 'Jede Moderationsentscheidung, Rollenänderung und Einsicht in Prüfdokumente wird hier protokolliert.');
  return `<div class="stack-sm">${items.map((a) => `
    <div class="card card-soft">
      <div class="row-between row-wrap">
        <div class="row row-wrap"><span class="chip chip-neutral">${esc(ACTION_LABELS[a.action] || a.action)}</span><span class="small strong">${esc(a.actor_name || 'System')}</span>${a.target_type ? `<span class="small muted">· ${esc(TARGET_LABELS[a.target_type] || a.target_type)} #${a.target_id}</span>` : ''}${a.report_id ? `<span class="small muted">· Meldung #${a.report_id}</span>` : ''}</div>
        <span class="tiny muted">${esc(fmtDateTime(a.created_at))}</span>
      </div>
      <div class="small mt-1">${esc(a.reason)}</div>
    </div>`).join('')}</div>`;
}

function renderUsersTab(data) {
  const items = data.items || [];
  const list = items.length ? `<div class="stack-sm">${items.map((u) => `
    <div class="admin-user">
      ${avatar(u, 'sm')}
      <div class="admin-user-info">
        <div class="admin-user-name">${esc(u.display_name)} ${u.is_verified ? '<span class="verified" tabindex="0" data-tip="' + esc((state.meta && state.meta.badge_tooltip) || '') + '">Verifiziert</span>' : ''}</div>
        <div class="admin-user-mail">${esc(u.email)} · Mitglied seit ${esc(fmtDate(u.created_at))}${u.warning_count ? ` · ${u.warning_count} Verwarnung(en)` : ''}</div>
      </div>
      <div class="row row-wrap">
        <span class="chip ${u.role === 'admin' ? 'chip-purple' : u.role === 'moderator' ? 'chip-blue' : u.role === 'verified' ? 'chip-green' : 'chip-neutral'}">${esc(u.role_label)}</span>
        <span class="chip ${u.status === 'active' ? 'chip-green' : 'chip-red'}">${esc(statusLabel(u.status))}</span>
        ${u.id === state.me.id ? '<span class="tiny muted">Das bist du</span>' : `<button class="btn btn-secondary btn-sm" type="button" data-action="admin-role" data-id="${u.id}" data-name="${esc(u.display_name)}" data-role="${esc(u.role)}">Rolle ändern</button>`}
      </div>
    </div>`).join('')}</div>` : emptyState('users', 'Keine Konten gefunden', 'Passe deine Suche an oder leere das Suchfeld.');
  return `
    <form class="row row-wrap mb-3" data-form="admin-search">
      <input class="input grow" name="query" type="search" maxlength="80" value="${esc(state.adminQuery)}" placeholder="Name oder E-Mail suchen …" aria-label="Konten suchen" style="max-width:420px">
      <button class="btn btn-secondary" type="submit">${icon('search')} Suchen</button>
      ${state.adminQuery ? `<a class="btn btn-ghost" href="#/staff" data-action="admin-clear">Zurücksetzen</a>` : ''}
    </form>
    <div class="mb-3">${alertBox('info', 'Rollenwechsel werden mit Begründung protokolliert. Die Hauptadministration kann das Echtheitszeichen nicht verkaufen – Verifizierungen bleiben immer kostenlos.', 'shieldCheck')}</div>
    ${list}`;
}

const ROLE_LABELS_LOCAL = { unverified: 'Unverifiziertes Mitglied', verified: 'Verifiziertes Mitglied', moderator: 'Moderator / Sicherheitsteam', admin: 'Hauptadministration' };

function openRoleModal(userId, name, currentRole) {
  const roleOptions = ['unverified', 'verified', 'moderator', 'admin'].map((role) => `<option value="${role}" ${role === currentRole ? 'selected' : ''}>${esc(ROLE_LABELS_LOCAL[role])}</option>`).join('');
  const body = `
    <form class="stack" data-form="role-update" novalidate>
      <input type="hidden" name="user_id" value="${userId}">
      ${alertBox('info', `Rolle von ${name} ändern. Die Verleihung der Rolle „Verifiziertes Mitglied“ ist immer kostenlos und nicht käuflich.`, 'shieldCheck')}
      <div class="field">
        <label class="label" for="role-select">Neue Rolle</label>
        <select class="select" id="role-select" name="role">${roleOptions}</select>
        <span class="hint">Moderator/Sicherheitsteam und Hauptadministration sind verifiziert. Die eigene Rolle kann nicht geändert werden.</span>
      </div>
      <div class="field">
        <label class="label" for="role-reason">Begründung (wird protokolliert)</label>
        <textarea class="textarea" id="role-reason" name="reason" minlength="3" maxlength="500" required placeholder="z. B. Aufnahme in das Sicherheitsteam nach Schulung."></textarea>
      </div>
      ${formErrorSlot()}
      <div class="row-between row-wrap">
        <button class="btn btn-ghost" type="button" data-action="close-modal">Abbrechen</button>
        <button class="btn btn-dark" type="submit">${icon('shieldCheck')} Rolle speichern</button>
      </div>
    </form>`;
  openModal({ title: 'Rolle ändern', sub: esc(name), body });
}

async function renderStaff() {
  if (!isStaff(state.me)) {
    return `<div class="page narrow">${emptyState('lock', 'Kein Zugriff', 'Die Sicherheitszentrale ist dem Moderations- und Sicherheitsteam sowie der Hauptadministration vorbehalten.')}</div>`;
  }
  const [repData, verData, appData] = await Promise.all([
    api('/moderation/reports?status=all&limit=200'),
    api('/moderation/verification-requests?status=all'),
    api('/moderation/appeals?status=all')
  ]);
  const admin = state.me.role === 'admin';
  const tabs = [
    { key: 'reports', label: 'Meldungen', icon: 'flag', count: (repData.counts.open || 0) + (repData.counts.in_review || 0) },
    { key: 'verification', label: 'Verifizierung', icon: 'shieldCheck', count: verData.counts.pending || 0 },
    { key: 'appeals', label: 'Einsprüche', icon: 'lock', count: appData.counts.open || 0 },
    { key: 'actions', label: 'Protokoll', icon: 'clock' }
  ];
  if (admin) tabs.push({ key: 'users', label: 'Nutzer & Rollen', icon: 'users' });
  if (!tabs.some((t) => t.key === state.staffTab)) state.staffTab = 'reports';

  let content = '';
  if (state.staffTab === 'reports') content = renderReportsTab(repData);
  else if (state.staffTab === 'verification') content = renderVerificationTab(verData.items);
  else if (state.staffTab === 'appeals') content = renderAppealsTab(appData);
  else if (state.staffTab === 'actions') content = renderActionsTab((await api('/moderation/actions?limit=80')).items);
  else if (state.staffTab === 'users' && admin) content = renderUsersTab(await api(`/admin/users?limit=100&query=${encodeURIComponent(state.adminQuery)}`));
  else content = renderReportsTab(repData);

  const tabBar = `
    <div class="staff-tabs" role="tablist" aria-label="Bereiche der Sicherheitszentrale">
      ${tabs.map((t) => `<button class="staff-tab ${state.staffTab === t.key ? 'active' : ''}" type="button" role="tab" aria-selected="${state.staffTab === t.key}" data-action="staff-tab" data-tab="${t.key}">${icon(t.icon)} ${t.label}${t.count !== undefined ? `<span class="tab-count">${t.count}</span>` : ''}</button>`).join('')}
    </div>`;

  return `
    <div class="page">
      <div class="page-head">
        <div class="page-head-text">
          <h1 class="page-title">Sicherheitszentrale</h1>
          <p class="page-sub">Menschliche Prüfung statt Blackbox. Jede Meldung wird mit Beweisschnappschuss gesichert, jede Entscheidung mit Begründung protokolliert. Verifizierungen bleiben immer kostenlos.</p>
        </div>
        <div class="page-actions"><span class="chip chip-green">${icon('shieldCheck')} ${esc(state.me.role_label)}</span></div>
      </div>
      ${tabBar}
      ${content}
    </div>`;
}
