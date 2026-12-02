import './select.js';

document.documentElement.classList.add('has-js');
const formStateKey = 'devhub_form_state';
const destination = () => location.pathname + location.search;
const icon = name => `/static/icons.svg#${name}`;
const formUser = () => document.querySelector('main form[data-form-user]')?.dataset.formUser || document.querySelector('.user-menu [data-dropdown-trigger] span')?.textContent?.trim() || 'guest';
const editable = field => field.name && !['password', 'hidden', 'file', 'submit', 'button'].includes(field.type) && !/token|secret|password|csrf/i.test(field.name);
const formIdentity = form => `${form.method}:${form.action}`;

function saveFormState() {
  const forms = [...document.querySelectorAll('main form')].map(form => {
    const values = [...form.elements].filter(editable).filter(field => !field.closest('[data-link-list]')).map(field => ({ name: field.name, type: field.type, value: field.value, checked: field.checked }));
    const list = form.querySelector('[data-link-list]');
    const links = list ? [...list.querySelectorAll('[data-link-row]')].map(row => ({ kind: row.querySelector('[name="link_kind"]')?.value ?? '', url: row.querySelector('[name="link_url"]')?.value ?? '' })) : null;
    return { identity: formIdentity(form), values, links };
  });
  try { sessionStorage.setItem(formStateKey, JSON.stringify({ path: destination(), user: formUser(), forms })); } catch { return; }
}

function restoreFormState() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(formStateKey) || 'null');
    sessionStorage.removeItem(formStateKey);
    if (!saved || saved.path !== destination() || saved.user !== formUser() || !Array.isArray(saved.forms)) return;
    const forms = [...document.querySelectorAll('main form')];
    saved.forms.forEach((state, index) => {
      const form = forms[index];
      if (!form || state.identity !== formIdentity(form) || !Array.isArray(state.values)) return;
      const list = form.querySelector('[data-link-list]');
      const template = form.querySelector('[data-link-template]');
      if (list && template && Array.isArray(state.links) && state.links.length <= Number(list.dataset.maxLinks || 10)) {
        list.replaceChildren();
        for (const link of state.links) {
          if (typeof link.kind !== 'string' || typeof link.url !== 'string') continue;
          const row = template.content.cloneNode(true);
          const kind = row.querySelector('[name="link_kind"]');
          if ([...kind.options].some(option => option.value === link.kind)) kind.value = link.kind;
          row.querySelector('[name="link_url"]').value = link.url;
          list.append(row);
        }
      }
      const fields = [...form.elements].filter(editable).filter(field => !field.closest('[data-link-list]'));
      state.values.forEach((item, position) => {
        const field = fields[position];
        if (!field || field.name !== item.name || field.type !== item.type || typeof item.value !== 'string') return;
        if (field.type === 'checkbox' || field.type === 'radio') field.checked = item.checked === true;
        else field.value = item.value;
      });
      for (const field of form.querySelectorAll('input[name="technology_id"]')) field.dispatchEvent(new Event('change', { bubbles: true }));
      list?.dispatchEvent(new Event('input', { bubbles: true }));
    });
  } catch { return; }
}

function closeDropdown(dropdown, focus = false) {
  const trigger = dropdown.querySelector('[data-dropdown-trigger]');
  dropdown.querySelector('[data-dropdown-menu]').hidden = true;
  trigger.setAttribute('aria-expanded', 'false');
  if (focus) trigger.focus();
}

function openDropdown(dropdown) {
  for (const other of document.querySelectorAll('[data-dropdown]')) closeDropdown(other);
  const trigger = dropdown.querySelector('[data-dropdown-trigger]');
  const menu = dropdown.querySelector('[data-dropdown-menu]');
  menu.hidden = false;
  trigger.setAttribute('aria-expanded', 'true');
  menu.querySelector('[data-hue-range], button, a')?.focus();
}

for (const dropdown of document.querySelectorAll('[data-dropdown]')) {
  const trigger = dropdown.querySelector('[data-dropdown-trigger]');
  trigger.addEventListener('click', () => {
    if (trigger.getAttribute('aria-expanded') === 'true') closeDropdown(dropdown, true);
    else openDropdown(dropdown);
  });
  dropdown.addEventListener('keydown', event => {
    if (event.key === 'Escape') { closeDropdown(dropdown, true); event.preventDefault(); }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (event.target.matches('[data-hue-range]')) return;
      const options = [...dropdown.querySelectorAll('.dropdown-menu:not([hidden]) button, .dropdown-menu:not([hidden]) a')];
      if (!options.length) return;
      const index = options.indexOf(document.activeElement);
      options[(index + (event.key === 'ArrowDown' ? 1 : options.length - 1)) % options.length].focus();
      event.preventDefault();
    }
  });
}
document.addEventListener('pointerdown', event => {
  for (const dropdown of document.querySelectorAll('[data-dropdown]')) {
    if (!dropdown.contains(event.target)) closeDropdown(dropdown);
  }
});

async function savePreference(form, value) {
  form.querySelector('[name=next]').value = destination();
  const response = await fetch(form.dataset.path + encodeURIComponent(value), {
    method: 'POST', body: new FormData(form), credentials: 'same-origin',
    headers: { 'X-Requested-With': 'XMLHttpRequest' },
  });
  if (response.status !== 204) throw new Error('preference_update_failed');
}

const hueControls = [...document.querySelectorAll('[data-hue-control]')];
const defaultHue = Number(hueControls[0]?.dataset.defaultHue);
let savedHue = document.documentElement.dataset.themeHue ?? 'default';
let desiredHue = savedHue;
let previewedHue = savedHue;
let hueTimer = null;
let hueSaving = null;

function normalizeHue(value) {
  if (!/^(?:0|[1-9][0-9]{0,2})$/.test(value)) return null;
  const number = Number(value);
  return number <= 360 ? String(number % 360) : null;
}

function hueMessage(kind) {
  const globalError = document.querySelector('[data-hue-global-error]');
  if (globalError) globalError.hidden = kind !== 'error';
  for (const control of hueControls) {
    control.querySelector('[data-hue-success]').hidden = kind !== 'success';
    control.querySelector('[data-hue-error]').hidden = kind !== 'error';
  }
}

function previewHue(value, visibleValue = null) {
  previewedHue = value;
  if (value === 'default') delete document.documentElement.dataset.themeHue;
  else document.documentElement.dataset.themeHue = value;
  const shown = visibleValue ?? (value === 'default' ? defaultHue : Number(value));
  for (const control of hueControls) {
    control.querySelector('[data-hue-range]').value = String(shown);
    control.querySelector('[data-hue-output]').textContent = `${shown}°`;
    control.querySelector('[data-hue-state]').textContent = value === 'default' ? control.dataset.defaultLabel : control.dataset.customLabel;
  }
}

async function persistHue() {
  if (hueSaving) return hueSaving;
  hueSaving = (async () => {
    while (desiredHue !== savedHue) {
      const target = desiredHue;
      const body = new FormData();
      body.set('csrf_token', hueControls[0].dataset.csrfToken);
      body.set('hue', target);
      body.set('next', destination());
      try {
        const response = await fetch('/theme/hue', {
          method: 'POST', body, credentials: 'same-origin',
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        });
        if (response.status !== 204) throw new Error('theme_hue_save_failed');
        savedHue = target;
        if (desiredHue === target && previewedHue === target) hueMessage('success');
      } catch (error) {
        if (desiredHue === target && previewedHue !== target) desiredHue = previewedHue;
        if (desiredHue === target) {
          desiredHue = savedHue;
          previewHue(savedHue);
          hueMessage('error');
          throw error;
        }
      }
    }
  })();
  try { await hueSaving; } finally { hueSaving = null; }
}

function queueHue(value) {
  desiredHue = value;
  clearTimeout(hueTimer);
  hueTimer = setTimeout(() => { persistHue().catch(() => {}); }, 350);
}

async function settleHue() {
  clearTimeout(hueTimer);
  if (previewedHue !== desiredHue) desiredHue = previewedHue;
  if (hueSaving || desiredHue !== savedHue) await persistHue();
}

for (const control of hueControls) {
  const range = control.querySelector('[data-hue-range]');
  range.addEventListener('input', () => {
    const value = normalizeHue(range.value);
    if (value === null) return;
    previewHue(value, Number(range.value));
    hueMessage(null);
  });
  range.addEventListener('change', () => {
    const value = normalizeHue(range.value);
    if (value !== null) queueHue(value);
  });
  control.querySelector('[data-hue-reset]').addEventListener('click', () => {
    previewHue('default');
    hueMessage(null);
    queueHue('default');
  });
}

for (const form of document.querySelectorAll('[data-preference-form]')) {
  const dropdown = form.closest('[data-dropdown]');
  const kind = form.dataset.path === '/theme/' ? 'theme' : 'locale';
  form.addEventListener('click', async event => {
    const option = event.target.closest('[data-preference-value]');
    if (!option) return;
    const value = option.dataset.preferenceValue;
    const previous = form.querySelector('[aria-pressed=true]')?.dataset.preferenceValue;
    if (value === previous) { closeDropdown(dropdown, true); return; }
    option.disabled = true;
    try {
      if (kind === 'locale') await settleHue();
      await savePreference(form, value);
      if (kind === 'locale') { saveFormState(); location.reload(); return; }
      document.documentElement.dataset.theme = value;
      dropdown.querySelector('[data-preference-icon] use').setAttribute('href', icon(value === 'system' ? 'monitor' : value === 'light' ? 'sun' : 'moon'));
      dropdown.querySelector('[data-preference-label]').textContent = option.querySelector('span:not(.option-check)').textContent;
      for (const item of form.querySelectorAll('[data-preference-value]')) item.setAttribute('aria-pressed', String(item === option));
      closeDropdown(dropdown, true);
    } catch {
      closeDropdown(dropdown, true);
    } finally { option.disabled = false; }
  });
}

const profileForm = document.querySelector('[data-profile-form]');
if (profileForm) {
  let ready = false;
  profileForm.addEventListener('submit', async event => {
    if (ready) { ready = false; return; }
    if (!hueSaving && desiredHue === savedHue && previewedHue === savedHue) return;
    event.preventDefault();
    const submitter = event.submitter;
    try {
      await settleHue();
      ready = true;
      profileForm.requestSubmit(submitter || undefined);
    } catch { return; }
  });
}

const mobileToggle = document.querySelector('[data-mobile-toggle]');
const mobileNav = document.getElementById('primary-navigation');
mobileToggle?.addEventListener('click', () => {
  const open = mobileNav.classList.toggle('is-open');
  mobileToggle.setAttribute('aria-expanded', String(open));
  mobileToggle.querySelector('use').setAttribute('href', icon(open ? 'close' : 'menu'));
});


const adminToggle = document.querySelector('[data-admin-toggle]');
adminToggle?.addEventListener('click', () => {
  const sidebar = document.getElementById('admin-sidebar');
  const open = sidebar.classList.toggle('is-open');
  adminToggle.setAttribute('aria-expanded', String(open));
});

const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
if (zone) {
  for (const form of document.querySelectorAll('[data-timezone-form]')) {
    form.querySelector('[name=timezone]').value = zone;
  }
  for (const element of document.querySelectorAll('time.utc-time')) {
    const instant = new Date(element.dateTime);
    if (!Number.isNaN(instant.getTime())) {
      element.textContent = new Intl.DateTimeFormat(document.documentElement.lang, { dateStyle: 'medium', timeStyle: 'short', timeZone: zone }).format(instant);
      element.title = zone;
    }
  }
}

const sessionDialog = document.querySelector('[data-session-dialog]');
if (sessionDialog) {
  let pendingSessionForm = null;
  let approvedSessionForm = null;
  for (const form of document.querySelectorAll('[data-confirm-session]')) {
    form.addEventListener('submit', event => {
      if (approvedSessionForm === form) {
        approvedSessionForm = null;
        return;
      }
      event.preventDefault();
      pendingSessionForm = form;
      sessionDialog.querySelector('[data-session-confirm-message]').textContent = form.dataset.confirmMessage;
      sessionDialog.showModal();
      sessionDialog.querySelector('[data-session-cancel]').focus();
    });
  }
  sessionDialog.querySelector('[data-session-cancel]').addEventListener('click', () => sessionDialog.close());
  sessionDialog.querySelector('[data-session-accept]').addEventListener('click', () => {
    if (!pendingSessionForm) return;
    approvedSessionForm = pendingSessionForm;
    pendingSessionForm = null;
    sessionDialog.close();
    approvedSessionForm.requestSubmit();
  });
  sessionDialog.addEventListener('close', () => { pendingSessionForm = null; });
}

for (const picture of document.querySelectorAll('img[src^="/media/"]')) {
  picture.addEventListener('error', () => {
    const fallback = document.createElement('span');
    fallback.className = 'media-placeholder';
    fallback.setAttribute('role', 'img');
    fallback.setAttribute('aria-label', picture.alt);
    fallback.textContent = picture.alt;
    picture.replaceWith(fallback);
  });
}

const linkManager = document.querySelector('[data-link-manager]');
if (linkManager) {
  const list = linkManager.querySelector('[data-link-list]');
  const template = linkManager.querySelector('[data-link-template]');
  const add = linkManager.querySelector('[data-link-add]');
  const count = linkManager.querySelector('[data-link-count]');
  const empty = linkManager.querySelector('[data-link-empty]');
  const max = Number(list?.dataset.maxLinks || 10);
  const rows = () => [...(list?.querySelectorAll('[data-link-row]') || [])];
  const sync = () => {
    const all = rows();
    const filled = all.filter(row => row.querySelector('[name="link_url"]')?.value.trim());
    if (count) count.textContent = String(filled.length);
    if (empty) empty.hidden = filled.length > 0;
    all.forEach((row, index) => {
      const up = row.querySelector('[data-link-up]');
      const down = row.querySelector('[data-link-down]');
      if (up) up.disabled = index === 0;
      if (down) down.disabled = index === all.length - 1;
    });
    if (add) add.disabled = all.length >= max;
  };
  add?.addEventListener('click', event => {
    event.preventDefault();
    if (!template || rows().length >= max) return;
    list.append(template.content.cloneNode(true));
    sync();
    const addedRows = rows();
    addedRows[addedRows.length - 1]?.querySelector('[name="link_url"]')?.focus();
  });
  list?.addEventListener('click', event => {
    const button = event.target.closest('button[data-link-remove], button[data-link-up], button[data-link-down]');
    if (!button) return;
    event.preventDefault();
    const row = button.closest('[data-link-row]');
    if (!row) return;
    if (button.hasAttribute('data-link-remove')) row.remove();
    if (button.hasAttribute('data-link-up') && row.previousElementSibling) list.insertBefore(row, row.previousElementSibling);
    if (button.hasAttribute('data-link-down') && row.nextElementSibling) list.insertBefore(row.nextElementSibling, row);
    sync();
  });
  list?.addEventListener('input', sync);
  sync();
}

for (const picker of document.querySelectorAll('[data-technology-picker]')) {
  const inputs = [...picker.querySelectorAll('input[name="technology_id"]')];
  const count = picker.querySelector('[data-technology-count]');
  const clear = picker.querySelector('[data-technology-clear]');
  const sync = () => { const selected = inputs.filter(input => input.checked).length; if (count) count.textContent = String(selected); if (clear) clear.disabled = selected === 0; };
  clear?.addEventListener('click', event => { event.preventDefault(); inputs.forEach(input => { input.checked = false; }); sync(); });
  inputs.forEach(input => input.addEventListener('change', sync));
  sync();
}

for (const picker of document.querySelectorAll('[data-file-picker]')) {
  const input = picker.querySelector('[data-file-input]');
  const name = picker.querySelector('[data-file-name]');
  input?.addEventListener('change', () => { if (name) name.textContent = input.files?.[0]?.name || name.dataset.emptyLabel || ''; });
}

restoreFormState();
window.dispatchEvent(new Event('selects-restored'));

const backToTop = document.querySelector('[data-back-to-top]');
if (backToTop) {
  let scrollFrame = null;
  const syncBackToTop = () => {
    backToTop.hidden = window.scrollY < 200;
    scrollFrame = null;
  };
  window.addEventListener('scroll', () => {
    if (scrollFrame === null) scrollFrame = requestAnimationFrame(syncBackToTop);
  }, { passive: true });
  window.addEventListener('pageshow', syncBackToTop);
  backToTop.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  });
  syncBackToTop();
}

document.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-copy-checksum]');
  if (!button) return;
  const checksum = button.dataset.copyChecksum;
  if (!/^[0-9a-f]{64}$/.test(checksum)) return;
  try {
    await navigator.clipboard.writeText(checksum);
  } catch {
    button.focus();
  }
});
