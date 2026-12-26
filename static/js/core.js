'use strict';
/* YOULO Frontend – Teil 1: Kern, Icons, API, Modal, Toast, Shell, Auth
   Klassische Skripte, die in fester Reihenfolge geladen werden. */

const appEl = document.getElementById('app');
const modalRoot = document.getElementById('modal-root');
const toastRoot = document.getElementById('toast-root');

const DEMO_ACCOUNTS = [
  { label: 'Hauptadmin', email: 'admin@youlo.local', password: 'YouloAdmin!2026', note: 'Vollzugriff, Sicherheitszentrale, Rollen, Einsprüche' },
  { label: 'Mara Klang', email: 'mara@youlo.local', password: 'YouloDemo!2026', note: 'Verifiziert, erweiterter Sicherheitsmodus aktiv' },
  { label: 'Lina Licht', email: 'lina@youlo.local', password: 'YouloDemo!2026', note: 'Unverifiziert, offener Prüfantrag' }
];

const TARGET_LABELS = {
  video: 'Video', comment: 'Kommentar', profile: 'Profil', live: 'Livestream',
  live_message: 'Live-Chat', message: 'Direktnachricht', community_post: 'Community-Beitrag'
};
const REPORT_STATUS_LABELS = { open: 'Offen', in_review: 'In Prüfung', resolved: 'Erledigt', dismissed: 'Abgelehnt' };
const ACCOUNT_STATUS_LABELS = { active: 'Aktiv', suspended: 'Vorübergehend gesperrt', banned: 'Dauerhaft gesperrt' };
const APPEAL_STATUS_LABELS = { open: 'In Prüfung', accepted: 'Angenommen', rejected: 'Abgelehnt' };
const VERIFY_STATUS_LABELS = { pending: 'In Prüfung', approved: 'Freigeschaltet', rejected: 'Abgelehnt' };
const ACTION_LABELS = {
  warn: 'Verwarnung', remove_content: 'Inhalt entfernt', suspend_user: 'Konto befristet gesperrt', ban_user: 'Konto dauerhaft gesperrt',
  report_resolved: 'Meldung erledigt', report_dismissed: 'Meldung abgelehnt', verification_approved: 'Verifizierung freigeschaltet',
  verification_rejected: 'Verifizierung abgelehnt', verification_document_viewed: 'Prüfdokument eingesehen', appeal_accepted: 'Einspruch angenommen',
  appeal_rejected: 'Einspruch abgelehnt', role_changed: 'Rolle geändert', live_user_banned: 'Aus Live-Raum verwiesen',
  live_message_deleted: 'Live-Nachricht gelöscht', live_ended: 'Live-Raum beendet', comment_removed: 'Kommentar entfernt',
  video_removed: 'Video entfernt', community_post_removed: 'Beitrag entfernt'
};

const state = {
  me: null, meta: null, blocked: null, appealToken: null, authMode: 'login',
  feedTab: 'foryou', feedLimit: 20, route: { name: 'feed', param: null, query: {} },
  intervals: [], chatWarnings: {}, liveWarnings: {}, communityWarnings: {},
  staffTab: 'reports', reportFilter: 'open', adminQuery: '', staffCounts: {}
};

const ICONS = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9.5 21v-6h5v6"/>',
  live: '<rect x="3" y="7" width="13" height="10" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  shieldCheck: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
  heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8z"/>',
  comment: '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4"/><path d="m15.4 6.5-6.8 4"/>',
  flag: '<path d="M4 22V4"/><path d="M4 4h13l-2 4 2 4H4"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  close: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
  send: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  back: '<path d="M19 12H5"/><path d="m12 19-7-7 7-7"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  warning: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>',
  music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  radio: '<circle cx="12" cy="12" r="2"/><path d="M16.2 7.8a6 6 0 0 1 0 8.4"/><path d="M7.8 16.2a6 6 0 0 1 0-8.4"/><path d="M19.1 4.9a10 10 0 0 1 0 14.2"/><path d="M4.9 19.1a10 10 0 0 1 0-14.2"/>',
  star: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
  sparkles: '<path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  play: '<polygon points="6 4 20 12 6 20 6 4" fill="currentColor" stroke="none"/>'
};

function icon(name, cls = 'icon') {
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

/* ---------- Text- und Zeit-Helfer ---------- */
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}
function fmtDateTime(iso) {
  if (!iso) return '–';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '–';
  return `${d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })}, ${d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })} Uhr`;
}
function fmtDate(iso) {
  if (!iso) return '–';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '–';
  return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}
function fmtTime(iso) {
  if (!iso) return '–';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '–';
  return d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr';
}
function timeAgo(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  const diff = Math.max(0, (Date.now() - d.getTime()) / 1000);
  if (diff < 60) return 'gerade eben';
  if (diff < 3600) return `vor ${Math.floor(diff / 60)} Min.`;
  if (diff < 86400) return `vor ${Math.floor(diff / 3600)} Std.`;
  if (diff < 604800) return `vor ${Math.floor(diff / 86400)} Tg.`;
  return fmtDate(iso);
}
function initials(name) {
  const parts = String(name || '?').trim().split(/\s+/).filter(Boolean);
  return ((parts[0] || '?')[0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase();
}
function isStaff(user = state.me) {
  return !!user && (user.role === 'moderator' || user.role === 'admin');
}
function isVerified(user = state.me) {
  return !!user && ['verified', 'moderator', 'admin'].includes(user.role);
}
function plausible(value) { return typeof value === 'string' && value.trim() ? value.trim() : ''; }

/* ---------- UI-Bausteine ---------- */
function avatar(user, size = 'md') {
  if (!user) return `<span class="avatar-fallback avatar-${size}">?</span>`;
  const cls = `avatar-${size}`;
  if (user.avatar_url) {
    return `<img class="avatar ${cls}" src="${esc(user.avatar_url)}" alt="" loading="lazy">`;
  }
  return `<span class="avatar-fallback ${cls}" aria-hidden="true">${esc(initials(user.display_name))}</span>`;
}
function verifiedBadge(user, extraClass = '') {
  if (!user || !user.is_verified) return '';
  const tip = user.badge_tooltip || (state.meta && state.meta.badge_tooltip) || '';
  return `<span class="verified ${extraClass}" tabindex="0" data-tip="${esc(tip)}" title="${esc(tip)}">${icon('shieldCheck')} Verifiziert</span>`;
}
function staffChip(user) {
  if (!user || (user.role !== 'moderator' && user.role !== 'admin')) return '';
  return `<span class="chip ${user.role === 'admin' ? 'chip-purple' : 'chip-blue'}">${esc(user.role_label || 'Sicherheitsteam')}</span>`;
}
function statusLabel(status) { return ACCOUNT_STATUS_LABELS[status] || status; }
function safetyBanner(text) {
  return `<div class="safety-banner">${icon('shield')}<div><strong>Sicherheitshinweis</strong>${esc(text)}</div></div>`;
}
function emptyState(iconName, title, text, extra = '') {
  return `<div class="empty-state"><div class="empty-icon">${icon(iconName)}</div><h3>${esc(title)}</h3><p>${esc(text)}</p>${extra}</div>`;
}
function alertBox(type, text, iconName = 'info') {
  return `<div class="alert alert-${type}">${icon(iconName)}<div>${esc(text)}</div></div>`;
}

/* ---------- Toast ---------- */
function toast(message, type = 'success') {
  const node = document.createElement('div');
  node.className = `toast ${type}`;
  node.setAttribute('role', 'status');
  const ic = type === 'error' || type === 'warn' ? 'warning' : type === 'success' ? 'check' : 'info';
  node.innerHTML = `${icon(ic)}<div></div>`;
  node.querySelector('div').textContent = message;
  toastRoot.appendChild(node);
  setTimeout(() => {
    node.style.opacity = '0';
    node.style.transform = 'translateY(6px)';
    node.style.transition = 'opacity .2s, transform .2s';
    setTimeout(() => node.remove(), 220);
  }, 4600);
}

/* ---------- Modal ---------- */
function openModal({ title, sub = '', body = '', foot = '', size = '' }) {
  modalRoot.innerHTML = `
    <div class="modal-backdrop">
      <div class="modal-card ${size}" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div class="modal-head">
          <div><div class="modal-title" id="modal-title">${title}</div>${sub ? `<div class="modal-sub">${sub}</div>` : ''}</div>
          <button class="modal-close" type="button" data-action="close-modal" aria-label="Dialog schließen" title="Schließen">${icon('close')}</button>
        </div>
        <div class="modal-body">${body}</div>
        ${foot ? `<div class="modal-foot">${foot}</div>` : ''}
      </div>
    </div>`;
  document.documentElement.classList.add('modal-open');
  const closeBtn = modalRoot.querySelector('.modal-close');
  if (closeBtn) closeBtn.focus();
}
function closeModal() {
  modalRoot.innerHTML = '';
  document.documentElement.classList.remove('modal-open');
}
function formErrorSlot() {
  return '<div class="alert alert-error form-error" role="alert" hidden></div>';
}
function modalSubmit(label, iconName = 'check', cls = 'btn-primary') {
  return `<button class="btn ${cls}" type="submit">${icon(iconName)} ${label}</button>`;
}

/* ---------- API ---------- */
function handleBlocked(detail) {
  if (!detail || !detail.appeal_token) return;
  state.blocked = {
    status: detail.status, status_reason: detail.status_reason, suspended_until: detail.suspended_until,
    message: detail.message
  };
  state.appealToken = detail.appeal_token;
  state.me = null;
  closeModal();
  if (location.hash !== '#/login') location.hash = '#/login';
  else router();
}
async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  let body = options.body;
  if (options.json !== undefined) {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(options.json);
  }
  if (options.authToken) headers.set('Authorization', 'Bearer ' + options.authToken);
  const method = options.method || (body !== undefined ? 'POST' : 'GET');
  let response;
  try {
    response = await fetch('/api' + path, { method, headers, body, credentials: 'same-origin' });
  } catch (networkError) {
    const e = new Error('Keine Verbindung zum Server. Bitte prüfe deine Internetverbindung.');
    e.code = 'network_error';
    throw e;
  }
  const text = await response.text();
  let data = null;
  if (text) { try { data = JSON.parse(text); } catch { data = text; } }
  if (!response.ok) {
    const detail = data && typeof data === 'object' ? data.detail : null;
    let message = 'Die Anfrage ist fehlgeschlagen.';
    let code = null;
    if (typeof detail === 'string') message = detail;
    else if (Array.isArray(detail)) message = detail.map((d) => d.msg || 'Ungültige Eingabe').join(' ');
    else if (detail && typeof detail === 'object') { message = detail.message || message; code = detail.code || null; }
    const error = new Error(message);
    error.status = response.status;
    error.code = code;
    error.detail = detail;
    if (response.status === 403 && code === 'ACCOUNT_BLOCKED') handleBlocked(detail);
    throw error;
  }
  return data;
}
function navigate(hash) {
  if (location.hash === hash) router();
  else location.hash = hash;
}
async function logout() {
  try { await api('/auth/logout', { method: 'POST' }); } catch { /* egal */ }
  state.me = null; state.blocked = null; state.appealToken = null;
  state.chatWarnings = {}; state.liveWarnings = {}; state.communityWarnings = {};
  closeModal();
  navigate('#/login');
}

/* ---------- Shell / Navigation ---------- */
const NAV_ITEMS = [
  { key: 'feed', label: 'Kurzvideos', href: '#/feed', icon: 'home' },
  { key: 'live', label: 'Livestreams', href: '#/live', icon: 'live' },
  { key: 'communities', label: 'Communitys', href: '#/communities', icon: 'users' },
  { key: 'messages', label: 'Nachrichten', href: '#/messages', icon: 'message' },
  { key: 'profile', label: 'Mein Profil', href: '#/profile', icon: 'user' }
];
function renderSidebar(active) {
  const user = state.me;
  const nav = NAV_ITEMS.map((item) => `
    <a class="side-link ${active === item.key ? 'active' : ''}" href="${item.href}">
      ${icon(item.icon)}<span>${item.label}</span>
    </a>`).join('');
  const staffLink = isStaff(user) ? `
    <div class="side-section-label" style="margin-top:10px">Vertrauen &amp; Schutz</div>
    <a class="side-link staff-link ${active === 'staff' ? 'active' : ''}" href="#/staff">${icon('shieldCheck')}<span>Sicherheitszentrale</span></a>` : `
    <div class="side-section-label" style="margin-top:10px">Vertrauen &amp; Schutz</div>
    <a class="side-link" href="#/profile" data-action="scroll-verification">${icon('shieldCheck')}<span>Verifizierung</span></a>`;
  return `
    <aside class="sidebar" aria-label="Hauptnavigation">
      <a class="brand" href="#/feed" aria-label="YOULO – Startseite">
        <img class="brand-logo" src="/static/assets/youlo-logo.svg" alt="YOULO – Deine Bühne. Deine Welt. Sei du selbst.">
      </a>
      <div>
        <div class="side-section-label">Entdecken</div>
        <nav class="side-nav">${nav}</nav>
        ${staffLink}
      </div>
      <div class="side-spacer"></div>
      <div class="safety-note-mini">${icon('shield')} Echtheitszeichen sind kostenlos und nicht käuflich. Sie bestätigen eine geprüfte Identität – kein ehrliches Verhalten.</div>
      <div class="side-foot">
        <a class="user-chip" href="#/profile" title="Mein Profil">
          ${avatar(user, 'sm')}
          <span class="user-chip-info"><span class="user-chip-name">${esc(user.display_name)}</span><span class="user-chip-role">${esc(user.role_label || '')}</span></span>
        </a>
        <button class="side-link" type="button" data-action="logout">${icon('logout')}<span>Abmelden</span></button>
      </div>
    </aside>`;
}
function renderMobileTop(active) {
  const user = state.me;
  return `
    <header class="mobile-top">
      <a class="brand" href="#/feed" aria-label="YOULO – Startseite"><img class="brand-logo" src="/static/assets/youlo-logo.svg" alt="YOULO – Deine Bühne. Deine Welt. Sei du selbst."></a>
      <div class="mobile-top-actions">
        ${isStaff(user) ? `<a class="top-icon-link ${active === 'staff' ? 'active' : ''}" href="#/staff" aria-label="Sicherheitszentrale" title="Sicherheitszentrale">${icon('shieldCheck')}</a>` : ''}
        <a class="top-icon-link" href="#/profile" aria-label="Mein Profil" title="Mein Profil">${avatar(user, 'xs')}</a>
      </div>
    </header>`;
}
function renderBottomNav(active) {
  return `
    <nav class="bottom-nav" aria-label="Mobile Navigation">
      ${NAV_ITEMS.map((item) => `
        <a class="bottom-link ${active === item.key ? 'active' : ''}" href="${item.href}">${icon(item.icon)}<span>${item.label === 'Mein Profil' ? 'Profil' : item.label === 'Communitys' ? 'Gruppen' : item.label.replace('Kurzvideos', 'Start').replace('Livestreams', 'Live').replace('Nachrichten', 'Chats')}</span></a>`).join('')}
    </nav>`;
}
function renderShell(pageHtml, active) {
  appEl.innerHTML = `<div class="layout">${renderSidebar(active)}${renderMobileTop(active)}<main class="content" id="main" tabindex="-1">${pageHtml}</main>${renderBottomNav(active)}</div>`;
}

/* ---------- Auth-Ansicht ---------- */
async function renderAuth() {
  clearTimers();
  let appealsInfo = null;
  let appealError = null;
  if (state.appealToken) {
    try { appealsInfo = await api('/appeals/me', { authToken: state.appealToken }); }
    catch (error) {
      if (error.status === 401) { state.appealToken = null; appealError = 'Deine Einspruchs-Sitzung ist abgelaufen. Bitte melde dich erneut an, um Einspruch einzulegen.'; }
      else appealError = error.message;
    }
  }
  const mode = state.authMode === 'register' ? 'register' : 'login';
  const hero = `
    <section class="auth-hero" aria-label="Über YOULO">
      <div class="auth-hero-inner">
        <a class="auth-brand" href="#/login" aria-label="YOULO"><img class="auth-logo" src="/static/assets/youlo-logo.svg" alt="YOULO – Deine Bühne. Deine Welt. Sei du selbst."></a>
        <h1>Echte Menschen.<br>Echte Community.<br>Sicherheit von Anfang an.</h1>
        <p class="lead">Die geschlossene Beta ab 18 Jahren. Ein ruhiger Ort für Kurzvideos, Livestreams und Musik – geschützt durch menschliche Moderation und klare Regeln.</p>
        <ul class="auth-points">
          <li><span class="point-icon">${icon('shieldCheck')}</span><div><strong>Kostenloses Echtheitszeichen</strong><span>Geprüfte Identität durch unser Sicherheitsteam. Nicht käuflich.</span></div></li>
          <li><span class="point-icon">${icon('shield')}</span><div><strong>Schutz vor Love-Scamming</strong><span>Automatische Warnung bei Zahlungsaufforderungen und keine Bilder in neuen Chats.</span></div></li>
          <li><span class="point-icon">${icon('users')}</span><div><strong>Raum für kleine Creator</strong><span>Chronologischer Feed und Extra-Sichtbarkeit für neue Stimmen.</span></div></li>
          <li><span class="point-icon">${icon('lock')}</span><div><strong>Klarname bleibt privat</strong><span>Öffentlich ist nur dein Künstlername. Prüfdaten sieht nur das Sicherheitsteam.</span></div></li>
        </ul>
      </div>
      <div class="auth-hero-foot"><span>Geschlossene Beta ab 18 Jahren</span><span>Keine Werbung</span><span>Menschliche Moderation</span></div>
    </section>`;
  const mobileBrand = `
    <div class="auth-mobile-brand">
      <img class="auth-mobile-logo" src="/static/assets/youlo-logo.svg" alt="YOULO – Deine Bühne. Deine Welt. Sei du selbst.">
    </div>`;

  let cardInner = '';
  if (state.blocked) {
    const blocked = state.blocked;
    const appealForm = state.appealToken ? `
      <form class="auth-form" data-form="appeal" novalidate>
        <div class="field">
          <label class="label" for="appeal-reason">Deine Stellungnahme</label>
          <textarea class="textarea" id="appeal-reason" name="reason" minlength="10" maxlength="2000" required placeholder="Erkläre kurz, warum die Sperre aus deiner Sicht nicht richtig ist …"></textarea>
          <span class="hint">Mindestens 10 Zeichen. Die Hauptadministration prüft deinen Einspruch von Hand.</span>
        </div>
        ${formErrorSlot()}
        <button class="btn btn-dark btn-lg btn-block" type="submit">${icon('send')} Einspruch einlegen</button>
      </form>` : `
      <div class="alert alert-warn">${icon('clock')}<div>${esc(appealError || 'Für einen Einspruch brauchst du eine aktuelle Anmelde-Sitzung. Bitte melde dich erneut an.')}</div></div>
      <button class="btn btn-dark btn-block mt-2" type="button" data-action="clear-blocked">Zur Anmeldung</button>`;
    const appeals = appealsInfo && appealsInfo.appeals && appealsInfo.appeals.length ? `
      <hr class="divider">
      <h3 class="mb-1">Deine Einsprüche</h3>
      <div class="stack-sm">
        ${appealsInfo.appeals.map((a) => `
          <div class="card-soft">
            <div class="row-between row-wrap"><span class="strong small">Aktenzeichen ${esc(a.reference_code)}</span><span class="chip ${a.status === 'accepted' ? 'chip-green' : a.status === 'rejected' ? 'chip-red' : 'chip-amber'}">${esc(APPEAL_STATUS_LABELS[a.status] || a.status)}</span></div>
            <div class="small muted mt-1">Eingereicht: ${esc(fmtDateTime(a.created_at))}</div>
            ${a.decision_note ? `<div class="small mt-1"><span class="strong">Entscheidung:</span> ${esc(a.decision_note)}</div><div class="tiny muted">${esc(fmtDateTime(a.decided_at))}</div>` : ''}
          </div>`).join('')}
      </div>` : '';
    cardInner = `
      <div class="blocked-box">
        <div class="row row-wrap mb-2"><span class="chip chip-red">${icon('lock')} ${esc(statusLabel(blocked.status))}</span><span class="tiny muted">Konto gesperrt</span></div>
        <h2 class="auth-title">Dein Konto ist gesperrt</h2>
        <p class="small muted mb-2">${esc(appealError || blocked.message || 'Du kannst Einspruch einlegen. Die Hauptadministration entscheidet von Hand.')}</p>
        ${blocked.status_reason ? `<p class="small"><span class="strong">Begründung:</span> ${esc(blocked.status_reason)}</p>` : ''}
        ${blocked.status === 'suspended' && blocked.suspended_until ? `<p class="small mt-1"><span class="strong">Befristet bis:</span> ${esc(fmtDateTime(blocked.suspended_until))}</p>` : ''}
      </div>
      <h2 class="card-title">${icon('shield')} Einspruch einlegen</h2>
      <p class="card-sub">Du kannst die Entscheidung einmal pro offenem Verfahren überprüfen lassen. Bleib sachlich und beschreibe den Sachverhalt.</p>
      ${appealForm}${appeals}
      <div class="center mt-3"><button class="link-btn" type="button" data-action="clear-blocked">Zurück zur Anmeldung</button></div>`;
  } else if (mode === 'login') {
    cardInner = `
      <div class="auth-tabs" role="tablist" aria-label="Anmeldung oder Registrierung">
        <button class="auth-tab active" type="button" role="tab" aria-selected="true" data-action="auth-tab" data-tab="login">Anmelden</button>
        <button class="auth-tab" type="button" role="tab" aria-selected="false" data-action="auth-tab" data-tab="register">Registrieren</button>
      </div>
      <h2 class="auth-title">Willkommen zurück</h2>
      <p class="auth-sub">Melde dich an, um deine Community, Chats und Livestreams zu sehen.</p>
      <form class="auth-form" data-form="login" novalidate>
        <div class="field">
          <label class="label" for="login-email">E-Mail-Adresse</label>
          <input class="input" id="login-email" name="email" type="email" autocomplete="email" required placeholder="name@beispiel.de">
        </div>
        <div class="field">
          <label class="label" for="login-password">Passwort</label>
          <input class="input" id="login-password" name="password" type="password" autocomplete="current-password" required placeholder="Dein Passwort">
        </div>
        ${formErrorSlot()}
        <button class="btn btn-primary btn-lg btn-block" type="submit">${icon('lock')} Sicher anmelden</button>
      </form>
      <details class="demo-box">
        <summary>Demo-Zugänge für die lokale Beta</summary>
        ${DEMO_ACCOUNTS.map((a) => `
          <div class="demo-row">
            <div class="grow"><div class="small strong">${esc(a.label)}</div><code>${esc(a.email)} · ${esc(a.password)}</code><div class="tiny muted">${esc(a.note)}</div></div>
            <button class="btn btn-secondary btn-sm" type="button" data-action="demo-fill" data-email="${esc(a.email)}" data-password="${esc(a.password)}">Einsetzen</button>
          </div>`).join('')}
      </details>
      <p class="auth-foot">Geschlossene Beta ab 18 Jahren. Deine Anmeldung erfolgt verschlüsselt über eine sichere Sitzung.</p>`;
  } else {
    cardInner = `
      <div class="auth-tabs" role="tablist" aria-label="Anmeldung oder Registrierung">
        <button class="auth-tab" type="button" role="tab" aria-selected="false" data-action="auth-tab" data-tab="login">Anmelden</button>
        <button class="auth-tab active" type="button" role="tab" aria-selected="true" data-action="auth-tab" data-tab="register">Registrieren</button>
      </div>
      <h2 class="auth-title">Dein sicherer Start</h2>
      <p class="auth-sub">Kostenlos registrieren. Die Verifizierung ist freiwillig und immer kostenlos.</p>
      <form class="auth-form" data-form="register" novalidate>
        <div class="field">
          <label class="label" for="reg-email">E-Mail-Adresse</label>
          <input class="input" id="reg-email" name="email" type="email" autocomplete="email" required placeholder="name@beispiel.de">
        </div>
        <div class="field">
          <label class="label" for="reg-password">Passwort</label>
          <input class="input" id="reg-password" name="password" type="password" autocomplete="new-password" minlength="10" required placeholder="Mindestens 10 Zeichen mit Buchstabe und Zahl">
          <span class="hint">Mindestens 10 Zeichen, davon ein Buchstabe und eine Zahl.</span>
        </div>
        <div class="field">
          <label class="label" for="reg-display">Öffentlicher Künstlername oder Spitzname</label>
          <input class="input" id="reg-display" name="display_name" type="text" autocomplete="nickname" maxlength="30" required placeholder="So sehen dich andere, z. B. Mara Klang">
          <span class="hint">2 bis 30 Zeichen. Dieser Name ist öffentlich sichtbar.</span>
        </div>
        <div class="field">
          <label class="label" for="reg-legal">Klarname (bleibt privat)</label>
          <input class="input" id="reg-legal" name="legal_name" type="text" autocomplete="name" maxlength="120" required placeholder="Vor- und Nachname laut Ausweis">
          <span class="hint">Nur für die kostenlose Identitätsprüfung. Wird niemals öffentlich angezeigt.</span>
        </div>
        <div class="field">
          <label class="label" for="reg-birth">Geburtsdatum (bleibt privat)</label>
          <input class="input" id="reg-birth" name="birth_date" type="date" autocomplete="bday" required>
          <span class="hint">YOULO ist in Phase 1 eine geschlossene Beta ab 18 Jahren.</span>
        </div>
        <label class="check-row"><input type="checkbox" name="age_confirmed" required><span>Ich bestätige, dass ich mindestens 18 Jahre alt bin.</span></label>
        <label class="check-row"><input type="checkbox" name="accept_terms" required><span>Ich akzeptiere die Nutzungsbedingungen und die Datenschutzhinweise. Klarname, Geburtsdatum und Prüfdaten bleiben privat.</span></label>
        ${formErrorSlot()}
        <button class="btn btn-primary btn-lg btn-block" type="submit">${icon('shieldCheck')} Sicher registrieren</button>
      </form>
      <p class="auth-foot">Mindestschutz für neue Konten: keine eigenen Livestreams, stark begrenzte Kontaktanfragen und aktive Scam-Erkennung.</p>`;
  }

  appEl.innerHTML = `
    <div class="auth-page">
      ${hero}
      <section class="auth-panel">
        <div class="auth-card">
          ${mobileBrand}
          ${state.blocked ? '' : `<div class="center mb-2"><span class="chip chip-green">${icon('shieldCheck')} Geschlossene Beta · ab 18 Jahren</span></div>`}
          <div class="card">${cardInner}</div>
        </div>
      </section>
    </div>`;
  window.scrollTo(0, 0);
}

/* ---------- Timer-Verwaltung ---------- */
function clearTimers() {
  state.intervals.forEach((id) => clearInterval(id));
  state.intervals = [];
}
function addInterval(fn, ms) {
  const id = setInterval(fn, ms);
  state.intervals.push(id);
  return id;
}
