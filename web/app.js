(() => {
  const state = {
    token: null,
    customerId: null,
    name: null,
    chatId: null,
    messages: [],
    busy: false,
  };

  const els = {
    loginScreen: document.getElementById('login-screen'),
    chatScreen: document.getElementById('chat-screen'),
    ticketsPanel: document.getElementById('tickets-panel'),
    loginForm: document.getElementById('login-form'),
    customerId: document.getElementById('customer-id'),
    last4: document.getElementById('last4'),
    loginError: document.getElementById('login-error'),
    customerLabel: document.getElementById('customer-label'),
    conversation: document.getElementById('conversation'),
    typing: document.getElementById('typing-indicator'),
    chatForm: document.getElementById('chat-form'),
    messageInput: document.getElementById('message-input'),
    sendBtn: document.getElementById('send-btn'),
    chatError: document.getElementById('chat-error'),
    newChatBtn: document.getElementById('new-chat-btn'),
    logoutBtn: document.getElementById('logout-btn'),
    myTicketsBtn: document.getElementById('my-tickets-btn'),
    closeTicketsBtn: document.getElementById('close-tickets-btn'),
    talkPersonBtn: document.getElementById('talk-person-btn'),
    ticketsList: document.getElementById('tickets-list'),
    ticketsEmpty: document.getElementById('tickets-empty'),
  };

  function newChatId() {
    return 'chat-' + Math.random().toString(36).slice(2, 10);
  }

  function showLoggedOut() {
    state.token = null;
    state.customerId = null;
    state.name = null;
    state.chatId = null;
    state.messages = [];
    state.busy = false;
    els.loginScreen.classList.remove('hidden');
    els.chatScreen.classList.add('hidden');
    els.ticketsPanel.classList.add('hidden');
    els.loginError.textContent = '';
    els.chatError.textContent = '';
    els.messageInput.value = '';
    els.customerId.value = '';
    els.last4.value = '';
    renderMessages();
    setBusy(false);
  }

  function showChat() {
    els.loginScreen.classList.add('hidden');
    els.chatScreen.classList.remove('hidden');
    els.customerLabel.textContent = state.name ? `${state.name} (${state.customerId})` : (state.customerId || '');
    if (!state.chatId) state.chatId = newChatId();
    renderMessages();
  }

  function setBusy(busy) {
    state.busy = busy;
    els.sendBtn.disabled = busy;
    els.talkPersonBtn.disabled = busy || !state.token;
    els.messageInput.disabled = busy || !state.token;
    els.typing.classList.toggle('hidden', !busy);
  }

  function escapeHtml(text) {
    return String(text ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderMessages() {
    els.conversation.innerHTML = '';
    for (const msg of state.messages) {
      const item = document.createElement('div');
      item.className = `message ${msg.role}`;
      const role = msg.role === 'user' ? 'You' : 'QuickBasket';
      let html = `<div class="message-role">${role}</div><div class="message-text">${escapeHtml(msg.text || '')}</div>`;

      if (msg.role === 'assistant' && Array.isArray(msg.sources) && msg.sources.length > 0) {
        html += '<div class="message-meta"><strong>Sources</strong><ul>' +
          msg.sources.map((s) => `<li>${escapeHtml(s)}</li>`).join('') +
          '</ul></div>';
      }
      if (msg.role === 'assistant' && msg.ticket && msg.ticket.ticket_id) {
        html += `<div class="ticket-pill">Ticket ${escapeHtml(msg.ticket.ticket_id)} (${escapeHtml(msg.ticket.status || 'open')})</div>`;
      }
      item.innerHTML = html;
      els.conversation.appendChild(item);
    }
    els.conversation.scrollTop = els.conversation.scrollHeight;
  }

  async function api(path, options = {}) {
    const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    const resp = await fetch(path, { ...options, headers });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const err = new Error(data.detail || data.error || 'Request failed');
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function handleLogin(event) {
    event.preventDefault();
    els.loginError.textContent = '';
    const customer_id = els.customerId.value.trim();
    const last4 = els.last4.value.trim();
    if (!customer_id || !last4) {
      els.loginError.textContent = 'Please enter your customer ID and last 4 phone digits.';
      return;
    }
    try {
      const data = await api('/api/login', {
        method: 'POST',
        body: JSON.stringify({ customer_id, last4 }),
      });
      state.token = data.token;
      state.customerId = data.customer_id;
      state.name = data.name || data.customer_id;
      state.chatId = newChatId();
      state.messages = [];
      els.loginError.textContent = '';
      showChat();
    } catch (err) {
      state.token = null;
      els.loginError.textContent = err.data?.detail || 'Wrong customer ID or digits.';
    }
  }

  async function sendMessage(messageText, opts = {}) {
    const text = String(messageText || '').trim();
    if (!text || !state.token || state.busy) return;
    els.chatError.textContent = '';
    state.messages.push({ role: 'user', text });
    renderMessages();
    if (!opts.keepInput) els.messageInput.value = '';
    setBusy(true);
    try {
      const data = await api('/api/chat', {
        method: 'POST',
        body: JSON.stringify({ chat_id: state.chatId, message: text }),
      });
      state.messages.push({
        role: 'assistant',
        text: data.reply || '',
        sources: Array.isArray(data.sources) ? data.sources : [],
        ticket: data.ticket || null,
      });
      renderMessages();
    } catch (err) {
      if (err.status === 401) {
        showLoggedOut();
        els.loginError.textContent = 'Please log in again.';
        return;
      }
      state.messages.push({
        role: 'assistant',
        text: 'Sorry, something went wrong. Please try again or use Talk to a person.',
        sources: [],
        ticket: null,
      });
      renderMessages();
      els.chatError.textContent = err.data?.detail || 'Could not send message.';
    } finally {
      setBusy(false);
      els.messageInput.focus();
    }
  }

  async function handleChatSubmit(event) {
    event.preventDefault();
    await sendMessage(els.messageInput.value);
  }

  function handleNewChat() {
    if (!state.token) {
      showLoggedOut();
      return;
    }
    state.chatId = newChatId();
    state.messages = [];
    els.chatError.textContent = '';
    els.ticketsPanel.classList.add('hidden');
    renderMessages();
  }

  async function handleLogout() {
    const token = state.token;
    state.token = null;
    try {
      if (token) {
        await fetch('/api/logout', { method: 'POST', headers: { Authorization: `Bearer ${token}` } });
      }
    } catch (_) {
      // ignore network/logout errors; local session is still forgotten
    }
    showLoggedOut();
  }

  function renderTickets(tickets) {
    els.ticketsList.innerHTML = '';
    if (!tickets || tickets.length === 0) {
      els.ticketsEmpty.classList.remove('hidden');
      return;
    }
    els.ticketsEmpty.classList.add('hidden');
    for (const t of tickets) {
      const card = document.createElement('div');
      card.className = 'ticket-card';
      card.innerHTML = `
        <p><strong>Ticket:</strong> ${escapeHtml(t.ticket_id || '')}</p>
        <p><strong>Status:</strong> ${escapeHtml(t.status || '')}</p>
        <p><strong>Summary:</strong> ${escapeHtml(t.summary || '')}</p>
        <p><strong>Staff reply:</strong> ${escapeHtml(t.staff_reply || 'No reply yet.')}</p>
      `;
      els.ticketsList.appendChild(card);
    }
  }

  async function handleMyTickets() {
    if (!state.token) {
      showLoggedOut();
      els.loginError.textContent = 'Please log in again.';
      return;
    }
    els.chatError.textContent = '';
    try {
      const data = await api('/api/tickets', { method: 'GET' });
      renderTickets(Array.isArray(data.tickets) ? data.tickets : []);
      els.ticketsPanel.classList.remove('hidden');
    } catch (err) {
      if (err.status === 401) {
        showLoggedOut();
        els.loginError.textContent = 'Please log in again.';
        return;
      }
      els.chatError.textContent = 'Could not load tickets.';
    }
  }

  async function handleTalkToPerson() {
    if (!state.token) {
      showLoggedOut();
      return;
    }
    await sendMessage('I want to talk to a person');
    // Refresh tickets panel if open so status/number is visible there too.
    if (!els.ticketsPanel.classList.contains('hidden')) {
      try {
        const data = await api('/api/tickets', { method: 'GET' });
        renderTickets(Array.isArray(data.tickets) ? data.tickets : []);
      } catch (_) {
        /* ignore */
      }
    }
  }

  els.loginForm.addEventListener('submit', handleLogin);
  els.chatForm.addEventListener('submit', handleChatSubmit);
  els.newChatBtn.addEventListener('click', handleNewChat);
  els.logoutBtn.addEventListener('click', handleLogout);
  els.myTicketsBtn.addEventListener('click', handleMyTickets);
  els.closeTicketsBtn.addEventListener('click', () => els.ticketsPanel.classList.add('hidden'));
  els.talkPersonBtn.addEventListener('click', handleTalkToPerson);

  showLoggedOut();
})();
