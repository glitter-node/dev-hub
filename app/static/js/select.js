let selectSequence = 0;
const enhancedSelects = new WeakSet();
const selectInstances = new Set();

function enhanceSelect(select) {
  if (enhancedSelects.has(select) || select.closest('template') || !select.form || select.multiple || select.size > 1 || select.querySelector('optgroup')) return;
  const wrapper = document.createElement('span');
  wrapper.className = 'custom-select';
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-select-trigger';
  trigger.setAttribute('role', 'combobox');
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  const list = document.createElement('span');
  list.className = 'custom-select-list';
  list.id = `custom-select-list-${++selectSequence}`;
  list.setAttribute('role', 'listbox');
  list.hidden = true;
  trigger.setAttribute('aria-controls', list.id);
  const label = select.labels?.[0];
  if (label) {
    if (!label.id) label.id = `custom-select-label-${selectSequence}`;
    trigger.setAttribute('aria-labelledby', label.id);
  } else if (select.getAttribute('aria-label')) {
    trigger.setAttribute('aria-label', select.getAttribute('aria-label'));
  } else if (select.getAttribute('aria-labelledby')) {
    trigger.setAttribute('aria-labelledby', select.getAttribute('aria-labelledby'));
  } else {
    return;
  }
  const display = document.createElement('span');
  display.className = 'custom-select-value';
  trigger.append(display);
  select.before(wrapper);
  wrapper.append(select, trigger, list);
  let rows = [];
  let active = -1;
  let search = '';
  let searchTimer;
  let signature = '';
  let selectedIndex = select.selectedIndex;
  let validationInvalid = select.getAttribute('aria-invalid') === 'true';
  const formListeners = new AbortController();
  const originalTabIndex = select.getAttribute('tabindex');
  const originalAriaHidden = select.getAttribute('aria-hidden');
  let instance;

  const selectDisabled = () => select.matches(':disabled');
  const optionDisabled = option => option.matches(':disabled');
  const enabledIndices = () => rows.map((_, index) => index).filter(index => !optionDisabled(select.options[index]));

  function clearActive() {
    active = -1;
    rows.forEach(row => row.classList.remove('is-active'));
    trigger.removeAttribute('aria-activedescendant');
  }

  function restoreNative() {
    observer.disconnect();
    formListeners.abort();
    selectInstances.delete(instance);
    enhancedSelects.delete(select);
    select.classList.remove('custom-select-native');
    if (originalTabIndex === null) select.removeAttribute('tabindex');
    else select.setAttribute('tabindex', originalTabIndex);
    if (originalAriaHidden === null) select.removeAttribute('aria-hidden');
    else select.setAttribute('aria-hidden', originalAriaHidden);
    wrapper.replaceWith(select);
  }

  function close(restoreFocus = false) {
    list.hidden = true;
    wrapper.classList.remove('is-open', 'opens-up');
    trigger.setAttribute('aria-expanded', 'false');
    trigger.removeAttribute('aria-activedescendant');
    if (restoreFocus) trigger.focus();
  }
  function sync() {
    if (select.multiple || select.size > 1 || select.querySelector('optgroup')) {
      restoreNative();
      return;
    }
    const options = [...select.options];
    if (select.getAttribute('aria-invalid') === 'true') validationInvalid = true;
    const nextSignature = options.map(option => `${option.value}\u0000${option.textContent}\u0000${option.disabled}\u0000${option.parentElement?.disabled}`).join('\u0001');
    if (nextSignature !== signature) {
      signature = nextSignature;
      if (!list.hidden) clearActive();
      list.replaceChildren();
      rows = options.map((option, index) => {
        const row = document.createElement('span');
        row.className = 'custom-select-option';
        row.id = `${list.id}-option-${index}`;
        row.setAttribute('role', 'option');
        row.dataset.index = String(index);
        const title = document.createElement('span');
        title.textContent = option.textContent;
        const check = document.createElement('span');
        check.className = 'custom-select-check';
        check.setAttribute('aria-hidden', 'true');
        check.textContent = '✓';
        row.append(title, check);
        list.append(row);
        return row;
      });
    }
    display.textContent = select.selectedOptions[0]?.textContent ?? '';
    selectedIndex = select.selectedIndex;
    trigger.setAttribute('aria-disabled', String(selectDisabled()));
    trigger.tabIndex = selectDisabled() ? -1 : 0;
    trigger.setAttribute('aria-required', String(select.required));
    trigger.setAttribute('aria-invalid', validationInvalid ? 'true' : 'false');
    rows.forEach((row, index) => {
      row.setAttribute('aria-selected', String(select.options[index]?.selected === true));
      row.setAttribute('aria-disabled', String(optionDisabled(select.options[index])));
    });
    if (active >= rows.length || (active >= 0 && optionDisabled(select.options[active]))) clearActive();
    if (!list.hidden && active < 0) activate(select.selectedIndex >= 0 ? select.selectedIndex : enabledIndices()[0]);
  }
  function activate(index) {
    if (index === undefined || index < 0 || !rows[index] || optionDisabled(select.options[index])) {
      clearActive();
      return;
    }
    active = index;
    rows.forEach((row, position) => row.classList.toggle('is-active', position === index));
    trigger.setAttribute('aria-activedescendant', rows[index].id);
    rows[index].scrollIntoView({ block: 'nearest' });
  }
  function move(direction) {
    const enabled = enabledIndices();
    if (!enabled.length) return;
    const position = enabled.indexOf(active);
    const next = position < 0 ? (direction > 0 ? 0 : enabled.length - 1) : (position + direction + enabled.length) % enabled.length;
    activate(enabled[next]);
  }
  function open() {
    sync();
    if (!selectInstances.has(instance)) return;
    if (selectDisabled()) return;
    for (const instance of selectInstances) instance.close();
    list.hidden = false;
    wrapper.classList.add('is-open');
    trigger.setAttribute('aria-expanded', 'true');
    const bounds = wrapper.getBoundingClientRect();
    const below = window.innerHeight - bounds.bottom;
    wrapper.classList.toggle('opens-up', below < Math.min(288, window.innerHeight * .45) && bounds.top > below);
    activate(select.selectedIndex >= 0 ? select.selectedIndex : enabledIndices()[0]);
  }
  function commit(index) {
    const option = select.options[index];
    if (!option || optionDisabled(option)) return;
    const changed = select.selectedIndex !== index;
    select.selectedIndex = index;
    sync();
    close(true);
    if (changed) {
      select.dispatchEvent(new Event('input', { bubbles: true }));
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
  }
  trigger.addEventListener('click', event => { event.preventDefault(); if (!selectDisabled()) list.hidden ? open() : close(true); });
  trigger.addEventListener('keydown', event => {
    if (selectDisabled()) return;
    if (event.key === 'Escape' && !list.hidden) { close(true); event.preventDefault(); return; }
    if (event.key === 'Tab') { close(); return; }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (list.hidden) open();
      else move(event.key === 'ArrowDown' ? 1 : -1);
      event.preventDefault();
    } else if (event.key === 'Home' || event.key === 'End') {
      if (list.hidden) open();
      const indices = enabledIndices();
      activate(event.key === 'Home' ? indices[0] : indices[indices.length - 1]);
      event.preventDefault();
    } else if (event.key === 'Enter' || event.key === ' ') {
      if (list.hidden) open(); else commit(active);
      event.preventDefault();
    } else if (event.key.length === 1 && !event.ctrlKey && !event.altKey && !event.metaKey) {
      search += event.key.toLocaleLowerCase();
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { search = ''; }, 700);
      if (list.hidden) open();
      const found = [...select.options].findIndex(option => !optionDisabled(option) && option.textContent.trim().toLocaleLowerCase().startsWith(search));
      if (found >= 0) activate(found);
    }
  });
  list.addEventListener('click', event => {
    event.preventDefault();
    const row = event.target.closest('[data-index]');
    if (row) commit(Number(row.dataset.index));
  });
  label?.addEventListener('click', event => {
    if (!wrapper.contains(event.target)) {
      event.preventDefault();
      if (selectDisabled()) return;
      trigger.focus();
      if (list.hidden) open();
    }
  }, { signal: formListeners.signal });
  const clearValidation = () => {
    validationInvalid = false;
    if (select.getAttribute('aria-invalid') === 'true') select.removeAttribute('aria-invalid');
    sync();
  };
  select.addEventListener('input', clearValidation, { signal: formListeners.signal });
  select.addEventListener('change', clearValidation, { signal: formListeners.signal });
  select.addEventListener('invalid', () => {
    validationInvalid = true;
    trigger.setAttribute('aria-invalid', 'true');
    trigger.focus();
  }, { signal: formListeners.signal });
  select.addEventListener('focus', () => { sync(); trigger.focus(); }, { signal: formListeners.signal });
  select.form.addEventListener('reset', () => setTimeout(sync, 0), { signal: formListeners.signal });
  select.form.addEventListener('submit', sync, { signal: formListeners.signal });
  const observer = new MutationObserver(sync);
  observer.observe(select, { childList: true, subtree: true, attributes: true, characterData: true });
  const fieldset = select.closest('fieldset');
  if (fieldset) observer.observe(fieldset, { attributes: true, attributeFilter: ['disabled'] });
  instance = { wrapper, select, close, sync, observer, formListeners, get selectedIndex() { return selectedIndex; } };
  selectInstances.add(instance);
  sync();
  select.tabIndex = -1;
  select.setAttribute('aria-hidden', 'true');
  select.classList.add('custom-select-native');
  wrapper.classList.add('is-ready');
  enhancedSelects.add(select);
}

function scanSelects(root) {
  if (root instanceof HTMLSelectElement) enhanceSelect(root);
  root.querySelectorAll?.('select').forEach(enhanceSelect);
}
scanSelects(document);
new MutationObserver(records => {
  for (const record of records) for (const node of record.addedNodes) if (node.nodeType === Node.ELEMENT_NODE) scanSelects(node);
  for (const instance of selectInstances) if (!instance.wrapper.isConnected) {
    instance.observer.disconnect();
    instance.formListeners.abort();
    selectInstances.delete(instance);
    enhancedSelects.delete(instance.select);
  }
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener('pointerdown', event => {
  for (const instance of selectInstances) if (!instance.wrapper.contains(event.target)) instance.close();
});
window.addEventListener('pageshow', () => {
  for (const instance of selectInstances) instance.sync();
});
window.addEventListener('selects-restored', () => {
  for (const instance of selectInstances) instance.sync();
});
setInterval(() => {
  if (document.visibilityState !== 'visible') return;
  for (const instance of selectInstances) if (instance.select.selectedIndex !== instance.selectedIndex) instance.sync();
}, 500);
