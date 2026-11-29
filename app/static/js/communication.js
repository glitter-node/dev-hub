const header = document.querySelector('[data-communication-poll]');
const conversation = document.querySelector('[data-conversation-id]');
let authFailed = false;

function poll(endpoint, interval, handle) {
  let timer;
  let controller;
  let failures = 0;
  let stopped = false;
  const tick = async () => {
    if (stopped || authFailed || document.hidden || controller) return;
    controller = new AbortController();
    let delay = interval;
    try {
      const response = await fetch(endpoint(), { credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
      if (response.status === 401) {
        stopped = true;
        authFailed = true;
        return;
      }
      if (response.status === 429) {
        const retry = Number(response.headers.get('Retry-After'));
        delay = Number.isFinite(retry) && retry > 0 ? Math.min(retry * 1000, 300000) : interval * 2;
      } else if (!response.ok) {
        throw new Error('Polling failed');
      } else {
        handle(await response.json());
        failures = 0;
      }
    } catch (error) {
      if (error.name !== 'AbortError') {
        failures = Math.min(failures + 1, 5);
        delay = Math.min(interval * 2 ** failures, 300000);
      }
    } finally {
      controller = undefined;
      if (!stopped && !authFailed && !document.hidden) timer = window.setTimeout(tick, delay);
    }
  };
  document.addEventListener('visibilitychange', () => {
    window.clearTimeout(timer);
    if (document.hidden) controller?.abort();
    else if (!stopped && !authFailed) timer = window.setTimeout(tick, 0);
  });
  window.addEventListener('pagehide', () => {
    stopped = true;
    window.clearTimeout(timer);
    controller?.abort();
  });
  if (!document.hidden) timer = window.setTimeout(tick, 0);
}

if (header) {
  const interval = Math.max(5000, Number(header.dataset.communicationPoll || 30) * 1000);
  poll(() => '/communication/unread', interval, data => {
    const notification = header.querySelector('[data-notification-count]');
    const messages = header.querySelector('[data-message-count]');
    if (notification) {
      notification.textContent = String(data.notifications ?? 0);
      notification.setAttribute('aria-label', `${notification.dataset.unreadLabel} ${notification.textContent}`);
    }
    if (messages) {
      messages.textContent = String(data.messages ?? 0);
      messages.setAttribute('aria-label', `${messages.dataset.unreadLabel} ${messages.textContent}`);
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
      author.textContent = `${message.sender_id === Number(conversation.dataset.selfId) ? conversation.dataset.selfLabel : conversation.dataset.peerLabel} · ${message.created_at}`;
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
