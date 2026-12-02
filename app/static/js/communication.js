const header = document.querySelector('[data-communication-poll]');
const conversation = document.querySelector('[data-conversation-id]');
let authFailed = false;

function poll(endpoint, interval, handle) {
  let timer;
  let controller;
  let failures = 0;
  let stopped = false;
  let suspended = false;
  const available = () => !stopped && !suspended && !authFailed && !document.hidden && navigator.onLine;
  const schedule = delay => {
    window.clearTimeout(timer);
    if (available()) timer = window.setTimeout(tick, delay);
  };
  const pause = () => {
    window.clearTimeout(timer);
    controller?.abort();
  };
  const tick = async () => {
    if (!available() || controller) return;
    controller = new AbortController();
    let timedOut = false;
    let delay = interval + Math.random() * Math.min(interval * 0.1, 1000);
    const deadline = window.setTimeout(() => {
      timedOut = true;
      controller?.abort();
    }, 15000);
    try {
      const response = await fetch(endpoint(), { credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
      if (response.status === 401) {
        stopped = true;
        authFailed = true;
        return;
      }
      if (response.status === 403 || response.status === 404) {
        stopped = true;
        return;
      }
      if (response.status === 429 || response.status === 503) {
        failures = Math.min(failures + 1, 5);
        const retry = Number(response.headers.get('Retry-After'));
        delay = Number.isFinite(retry) && retry > 0 ? Math.max(retry * 1000, interval) : Math.min(interval * 2 ** failures, 300000);
      } else if (!response.ok) {
        throw new Error('Polling failed');
      } else {
        handle(await response.json());
        failures = 0;
      }
    } catch (error) {
      if (error.name !== 'AbortError' || timedOut) {
        failures = Math.min(failures + 1, 5);
        delay = Math.min(interval * 2 ** failures, 300000);
      }
    } finally {
      window.clearTimeout(deadline);
      controller = undefined;
      schedule(delay);
    }
  };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
    else schedule(Math.random() * 500);
  });
  window.addEventListener('offline', pause);
  window.addEventListener('online', () => schedule(Math.random() * 500));
  window.addEventListener('pagehide', () => {
    suspended = true;
    pause();
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) {
      suspended = false;
      schedule(Math.random() * 500);
    }
  });
  schedule(Math.random() * 500);
}

if (header) {
  const interval = Math.max(5000, Number(header.dataset.communicationPoll || 30) * 1000);
  poll(() => '/communication/unread', interval, data => {
    const notification = header.querySelector('[data-notification-count]');
    const messages = header.querySelector('[data-message-count]');
    if (notification) {
      notification.textContent = String(data.notifications ?? 0);
      notification.setAttribute('aria-label', notification.dataset.unreadTemplate.replace('{count}', notification.textContent));
    }
    if (messages) {
      messages.textContent = String(data.messages ?? 0);
      messages.setAttribute('aria-label', messages.dataset.unreadTemplate.replace('{count}', messages.textContent));
    }
  });
}

if (conversation && conversation.dataset.live === 'true') {
  const interval = Math.max(5000, Number(header?.dataset.messagePoll || 10) * 1000);
  let lastId = Number(conversation.dataset.lastMessageId || 0);
  poll(() => `/messages/${encodeURIComponent(conversation.dataset.conversationId)}/updates?after=${lastId}`, interval, data => {
    const list = conversation.querySelector('[data-message-list]');
    for (const message of data.messages || []) {
      if (message.id <= lastId) continue;
      lastId = message.id;
      list.querySelector('[data-message-empty]')?.remove();
      const article = document.createElement('article');
      article.className = 'card';
      const author = document.createElement('p');
      author.textContent = `${message.sender_id === Number(conversation.dataset.selfId) ? conversation.dataset.selfLabel : conversation.dataset.peerLabel} · `;
      const time = document.createElement('time');
      time.className = 'utc-time';
      const timestamp = message.created_at || '';
      const utcTimestamp = /(?:Z|[+-]\d{2}:\d{2})$/.test(timestamp) ? timestamp : `${timestamp}Z`;
      time.dateTime = utcTimestamp;
      const instant = new Date(utcTimestamp);
      const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      time.textContent = zone && !Number.isNaN(instant.getTime()) ? new Intl.DateTimeFormat(document.documentElement.lang, { dateStyle: 'medium', timeStyle: 'short', timeZone: zone }).format(instant) : timestamp;
      if (zone) time.title = zone;
      author.append(time);
      const body = document.createElement('p');
      body.className = 'preserve-lines';
      body.textContent = message.body;
      article.append(author, body);
      if (conversation.dataset.reportEnabled === 'true' && message.sender_id !== Number(conversation.dataset.selfId)) {
        const link = document.createElement('a');
        link.href = `/communication/reports/message/${message.id}`;
        link.textContent = conversation.dataset.reportLabel;
        article.append(link);
      }
      list.append(article);
    }
    if (data.last_seen && data.read_token) {
      const form = document.querySelector(`form[action="/messages/${conversation.dataset.conversationId}/read"]`);
      if (form) {
        form.elements.last_seen.value = String(data.last_seen);
        form.elements.read_token.value = data.read_token;
        form.hidden = false;
      }
    }
  });
}
