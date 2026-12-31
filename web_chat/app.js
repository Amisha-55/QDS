import * as store from './store.js';
import { createIdentity, identityFromSeed, inviteLink, parseInvite, randomHex, safetyCode, sign, verify } from './crypto.js';
import { Connection } from './connection.js';

const PAGE_SIZE = 200;
const CONNECTION_TEXT = {
  connecting: 'Connecting…',
  online: 'Online',
  offline: 'Offline, retrying…',
  replaced: 'Open in another tab',
  rejected: 'Login failed',
};
const BLOCKED_TEXT = {
  signature: 'A message was blocked because its signature is not valid.',
  replay: 'A message was blocked because it is a repeat of one you already received.',
};
const STATUS_TEXT = { sending: 'Waiting…', sent: 'Sent', delivered: 'Delivered', failed: 'Not sent' };

const $ = (id) => document.getElementById(id);

const state = {
  identity: null,
  name: '',
  inviteCode: '',
  config: { lan_address: null, max_body_chars: 2000 },
  contacts: new Map(), // contact ID -> contact
  chats: new Map(), // contact ID -> messages, oldest first
  active: null,
  shown: PAGE_SIZE,
};
let connection;

// ---------------------------------------------------------------- helpers

/** Build an element. Text is always set as text, never parsed as HTML. */
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child !== null));
  return node;
}

function toast(text) {
  const node = el('div', { className: 'toast', textContent: text });
  $('toasts').append(node);
  setTimeout(() => node.remove(), 6000);
}

function paintAvatar(node, id, name) {
  const hue = [...id].reduce((sum, c) => (sum * 31 + c.charCodeAt(0)) % 360, 0);
  node.textContent = [...name][0].toUpperCase();
  node.style.background = `hsl(${hue} 45% 38%)`;
}

const time = (at) => new Date(at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
const day = (at) => new Date(at).toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' });
const isThreat = (m) => m.blocked || (m.security && m.security.final_decision !== 'TRUSTED');

/** Show a dialog. Each action is [label, handler, className]; closing without choosing does nothing. */
function showDialog(title, content, actions) {
  const buttons = actions.map(([label, handler, className = '']) =>
    el('button', {
      type: 'button',
      textContent: label,
      className,
      onclick: async () => {
        if ((await handler?.()) !== false) $('dialog').close();
      },
    }));
  $('dialog-body').replaceChildren(
    el('h2', { textContent: title }), ...content, el('div', { className: 'actions' }, ...buttons));
  if (!$('dialog').open) $('dialog').showModal();
}

function details(rows) {
  return el('dl', {}, ...rows.flatMap(([term, value]) => [
    el('dt', { textContent: term }), el('dd', { textContent: value })]));
}

async function copyText(input) {
  input.select();
  try {
    await navigator.clipboard.writeText(input.value);
  } catch {
    // The clipboard API is missing on http:// LAN pages
    if (!document.execCommand('copy')) return toast('Press Ctrl+C to copy the link.');
  }
  toast('Invite link copied.');
}

// ---------------------------------------------------------------- data

const messagesWith = (id) => state.chats.get(id) ?? [];

async function saveMessage(message) {
  await store.putMessage(message);
  if (!state.chats.has(message.chat)) state.chats.set(message.chat, []);
  const messages = state.chats.get(message.chat);
  const index = messages.findIndex((m) => m.id === message.id);
  if (index === -1) messages.push(message);
  else messages[index] = message;
}

async function saveContact(contact) {
  await store.putContact(contact);
  state.contacts.set(contact.id, contact);
}

function findMessage(id) {
  for (const messages of state.chats.values()) {
    const message = messages.find((m) => m.id === id);
    if (message) return message;
  }
  return null;
}

const ownMessages = (status) =>
  [...state.chats.values()].flat().filter((m) => m.mine && m.status === status).sort((a, b) => a.at - b.at);

// ---------------------------------------------------------------- sending

function transmit(message) {
  connection.send({ type: 'send', ref: message.id, data: message.data, sig: message.sig });
}

/** Sign and store a message, then send it. If offline it goes out on reconnect. */
async function sendMessage(to, kind, body) {
  const id = randomHex(16);
  const data = JSON.stringify({ id, from: state.identity.id, to, kind, at: Date.now(), body });
  const message = {
    id, chat: to, mine: true, kind, body, at: Date.now(), status: 'sending',
    data, sig: sign(state.identity, data),
  };
  await saveMessage(message);
  transmit(message);
  render();
}

async function updateOwn(id, change) {
  const message = findMessage(id);
  if (!message?.mine) return;
  await saveMessage({ ...message, ...change });
  render();
}

async function syncOutbox() {
  ownMessages('sending').forEach(transmit);
  const sent = ownMessages('sent').map((m) => m.id);
  // The server answers for at most 1000 messages at a time
  for (let i = 0; i < sent.length; i += 200) connection.send({ type: 'status', ids: sent.slice(i, i + 200) });
}

// ---------------------------------------------------------------- receiving

async function handleFrame(frame) {
  switch (frame.type) {
    case 'ready':
      return syncOutbox();
    case 'message':
      return receive(frame);
    case 'ack': {
      // "delivered" can overtake the ack, so never move the status backwards
      const status = findMessage(frame.id)?.status === 'delivered' ? 'delivered' : 'sent';
      return updateOwn(frame.id, { status, ...(frame.security && { security: frame.security }) });
    }
    case 'confirmed': {
      const message = findMessage(frame.id);
      if (message && !message.mine) await saveMessage({ ...message, confirmed: true });
      return;
    }
    case 'delivered':
      return updateOwn(frame.id, { status: 'delivered' });
    case 'statuses':
      for (const [id, status] of Object.entries(frame.statuses)) {
        if (status === 'delivered') await updateOwn(id, { status });
        if (status === 'unknown') {
          await updateOwn(id, { status: 'sending' });
          transmit(findMessage(id));
        }
      }
      return;
    case 'error':
      if (frame.ref) return updateOwn(frame.ref, { status: 'failed', error: frame.message });
      return toast(frame.message);
  }
}

async function receive({ data, sig, security }) {
  const message = JSON.parse(data);
  const contact = state.contacts.get(message.from);
  const saved = await store.getMessage(message.id);

  // Do not rely on the server's verdict: check the signature against the
  // sender's key, which came from their invite link.
  if (message.to !== state.identity.id || !verify(message.from, data, sig)) {
    if (contact) await recordBlocked(contact, 'signature');
    toast('Blocked a message with an invalid signature.');
  } else if (saved?.confirmed) {
    // The relay confirmed our receipt and will not resend, so this is a replay
    if (contact) await recordBlocked(contact, 'replay');
    toast('Blocked a replayed message.');
  } else if (saved) {
    // The relay sent it again because it missed our receipt
  } else if (message.kind === 'hello') {
    if (!contact) await acceptHello(message);
  } else if (contact) {
    await saveMessage({
      id: message.id, chat: contact.id, mine: false, kind: 'text', at: Date.now(),
      body: message.body, data, sig, security,
    });
    await notify(contact);
  }
  connection.send({ type: 'received', id: message.id });
  render();
}

async function recordBlocked(contact, reason) {
  await saveMessage({
    id: `blocked-${randomHex(16)}`, chat: contact.id, mine: false, kind: 'text', at: Date.now(),
    body: '', blocked: true, reason,
  });
  await notify(contact);
}

/** Someone opened our invite link. Its secret code proves they really had it. */
async function acceptHello(message) {
  const { name, code } = JSON.parse(message.body);
  if (code !== state.inviteCode || typeof name !== 'string' || !name.trim()) return;
  const contact = { id: message.from, name: name.trim().slice(0, 40), unread: 0, addedAt: Date.now() };
  await saveContact(contact);
  toast(`${contact.name} joined from your invite.`);
}

async function notify(contact) {
  if (state.active === contact.id && document.visibilityState === 'visible') return;
  await saveContact({ ...contact, unread: contact.unread + 1 });
}

// ---------------------------------------------------------------- rendering

function render() {
  renderContacts();
  renderChat();
  const unread = [...state.contacts.values()].reduce((sum, c) => sum + c.unread, 0);
  document.title = unread ? `(${unread}) QDS Chat` : 'QDS Chat';
}

function lastActivity(contact) {
  return messagesWith(contact.id).at(-1)?.at ?? contact.addedAt;
}

function preview(contact) {
  const last = messagesWith(contact.id).filter((m) => m.kind === 'text').at(-1);
  if (!last) return 'Say hello';
  if (last.blocked) return 'Blocked message';
  return (last.mine ? 'You: ' : '') + last.body;
}

function renderContacts() {
  const contacts = [...state.contacts.values()].sort((a, b) => lastActivity(b) - lastActivity(a));
  $('contacts').replaceChildren(...contacts.map((contact) => {
    const avatar = el('div', { className: 'avatar' });
    paintAvatar(avatar, contact.id, contact.name);
    return el('button', {
      className: `contact${contact.id === state.active ? ' active' : ''}`,
      onclick: () => openChat(contact.id),
    },
    avatar,
    el('span', { className: 'grow' },
      el('strong', { textContent: contact.name }),
      el('span', { className: 'preview', textContent: preview(contact) })),
    el('span', { className: 'side' },
      contact.unread ? el('span', { className: 'badge', textContent: contact.unread }) : null));
  }));

  $('empty-title').textContent = contacts.length ? 'Pick a chat' : 'No friends here yet';
  $('empty-text').textContent = contacts.length
    ? 'Choose someone on the left to start chatting.'
    : 'Send a friend your invite link. When they open it, they appear in your chats.';
}

function messageNode(message) {
  const threat = isThreat(message);
  const check = message.blocked || message.security
    ? el('button', {
      type: 'button',
      className: threat ? 'bad' : '',
      textContent: threat ? '⚠ Suspicious' : '✓ Verified',
      onclick: () => showSecurity(message),
    })
    : null;
  const failed = message.status === 'failed';
  return el('li', { className: `message${message.mine ? ' mine' : ''}${threat ? ' threat' : ''}` },
    el('p', { textContent: message.blocked ? BLOCKED_TEXT[message.reason ?? 'signature'] : message.body }),
    failed ? el('p', { className: 'danger', textContent: message.error }) : null,
    el('div', { className: 'meta' },
      check,
      el('span', { textContent: time(message.at) }),
      message.mine ? el('span', { textContent: STATUS_TEXT[message.status] }) : null,
      failed ? el('button', { type: 'button', className: 'bad', textContent: 'Try again', onclick: () => retry(message) }) : null));
}

async function retry(message) {
  await updateOwn(message.id, { status: 'sending', error: undefined });
  transmit(message);
}

function renderChat() {
  const contact = state.contacts.get(state.active);
  $('chat').hidden = !contact;
  $('empty').hidden = Boolean(contact);
  $('app').classList.toggle('chatting', Boolean(contact));
  if (!contact) return;

  $('chat-name').textContent = contact.name;
  paintAvatar($('chat-avatar'), contact.id, contact.name);

  const list = $('messages');
  const atBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
  const messages = messagesWith(contact.id).filter((m) => m.kind === 'text');
  const visible = messages.slice(-state.shown);
  const nodes = [];
  if (visible.length < messages.length) {
    nodes.push(el('li', { className: 'day' }, el('button', {
      type: 'button',
      textContent: 'Show earlier messages',
      onclick: () => { state.shown += PAGE_SIZE; renderChat(); },
    })));
  }
  let lastDay = '';
  for (const message of visible) {
    if (day(message.at) !== lastDay) {
      lastDay = day(message.at);
      nodes.push(el('li', { className: 'day', textContent: lastDay }));
    }
    nodes.push(messageNode(message));
  }
  list.replaceChildren(...nodes);
  if (atBottom) list.scrollTop = list.scrollHeight;
}

async function markRead() {
  const contact = state.contacts.get(state.active);
  if (contact?.unread && document.visibilityState === 'visible') {
    await saveContact({ ...contact, unread: 0 });
    render();
  }
}

async function openChat(id) {
  if (state.active !== id) $('draft').value = '';
  state.active = id;
  state.shown = PAGE_SIZE;
  render();
  $('messages').scrollTop = $('messages').scrollHeight;
  $('draft').focus();
  await markRead();
}

// ---------------------------------------------------------------- dialogs

function showSecurity(message) {
  const s = message.security;
  const replay = message.reason === 'replay';
  const rows = [
    ['Ed25519 signature', message.blocked && !replay ? 'Invalid' : message.mine ? 'Signed by this browser' : 'Valid, checked in this browser'],
  ];
  if (replay) rows.push(['Replay check', 'Failed, already received before']);
  if (s) {
    rows.push(
      ['Quantum check', s.qds_valid ? 'Passed' : 'Failed'],
      ['Measurement accuracy', `${(s.verification_accuracy * 100).toFixed(1)}%`],
      ['Qubits simulated', String(s.quantum_bit_count)],
      ['Measurements', s.total_shots.toLocaleString()]);
  }
  showDialog(isThreat(message) ? 'Suspicious message' : 'Verified message', [
    details(rows),
    el('p', { className: 'hint', textContent: 'The signature proves who sent the message and that it was not changed. The quantum check is a simulation run by the server on the start of the message.' }),
  ], [['Close']]);
}

function inviteBase() {
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  if (!local || !state.config.lan_address) return location.origin + location.pathname;
  return `${location.protocol}//${state.config.lan_address}:${location.port || 80}${location.pathname}`;
}

function showInvite() {
  const link = inviteLink(inviteBase(), state.identity, state.name, state.inviteCode);
  const input = el('input', { value: link, readOnly: true, ariaLabel: 'Invite link', id: 'invite-link' });
  showDialog('Invite a friend', [
    el('p', { textContent: 'Send this link to a friend. Anyone who has it can message you.' }),
    input,
    el('p', { className: 'hint', textContent: 'While the app runs on your computer, friends must be on the same Wi-Fi or network.' }),
  ], [
    ['Make a new link', async () => {
      state.inviteCode = randomHex(8);
      await store.setSetting('inviteCode', state.inviteCode);
      showInvite();
      toast('New link made. The old one no longer works.');
      return false;
    }],
    ['Copy link', async () => { await copyText(input); return false; }, 'primary'],
  ]);
}

function showContact() {
  const contact = state.contacts.get(state.active);
  showDialog(contact.name, [
    el('p', { textContent: 'Safety code' }),
    el('p', { className: 'code', textContent: safetyCode(contact.id) }),
    el('p', { className: 'hint', textContent: `Ask ${contact.name} to read out the safety code in their Settings. If it matches, you are talking to the right person.` }),
  ], [
    ['Remove contact', () => {
      showDialog(`Remove ${contact.name}?`, [
        el('p', { textContent: 'This deletes the chat from this browser. New messages from them will be ignored.' }),
      ], [
        ['Cancel'],
        ['Remove', async () => {
          await store.removeContact(contact.id);
          state.contacts.delete(contact.id);
          state.chats.delete(contact.id);
          state.active = null;
          render();
        }, 'danger'],
      ]);
      return false;
    }, 'danger'],
    ['Close'],
  ]);
}

function showSettings() {
  const input = el('input', { value: state.name, maxLength: 40, id: 'settings-name' });
  showDialog('Settings', [
    el('label', { htmlFor: 'settings-name', textContent: 'Your name on new invites' }),
    input,
    el('p', { textContent: 'Your safety code' }),
    el('p', { className: 'code', textContent: safetyCode(state.identity.id) }),
    el('p', { className: 'hint', textContent: 'Clearing this browser’s data deletes your key and chats. A backup file can restore them. Keep it private: anyone who has it can read your chats and send messages as you.' }),
  ], [
    ['Download backup', async () => { await downloadBackup(); return false; }],
    ['Save', async () => {
      if (!input.value.trim()) return false;
      state.name = input.value.trim();
      await store.setSetting('name', state.name);
      renderMe();
    }, 'primary'],
  ]);
}

async function downloadBackup() {
  const file = new Blob([JSON.stringify(await store.exportAll())], { type: 'application/json' });
  const url = URL.createObjectURL(file);
  el('a', { href: url, download: 'qds-chat-backup.json' }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

async function restoreBackup(file) {
  try {
    const backup = JSON.parse(await file.text());
    if (backup.format !== 'qds-chat-backup-1') throw new Error('unknown format');
    identityFromSeed(backup.settings.identity);
    await store.importAll(backup);
  } catch (error) {
    console.error(error);
    return toast('That file is not a valid QDS Chat backup.');
  }
  location.reload();
}

/** Handle an invite link in the address bar, then remove it from there. */
function openInvite() {
  const invite = parseInvite(location.hash);
  if (!invite) return;
  history.replaceState(null, '', location.pathname);
  if (invite.invalid) return toast('That invite link is incomplete. Ask your friend to copy it again.');
  if (invite.id === state.identity.id) return toast('That is your own invite link. Send it to a friend.');
  if (state.contacts.has(invite.id)) return openChat(invite.id);

  showDialog(`Chat with ${invite.name}?`, [
    el('p', { textContent: `${invite.name} invited you. They will see your name, ${state.name}.` }),
  ], [
    ['Not now'],
    ['Add friend', async () => {
      await saveContact({ id: invite.id, name: invite.name, unread: 0, addedAt: Date.now() });
      await sendMessage(invite.id, 'hello', JSON.stringify({ name: state.name, code: invite.code }));
      await openChat(invite.id);
    }, 'primary'],
  ]);
}

// ---------------------------------------------------------------- startup

function renderMe() {
  $('my-name').textContent = state.name;
  paintAvatar($('my-avatar'), state.identity.id, state.name);
}

function showConnection(status) {
  $('connection').textContent = CONNECTION_TEXT[status];
  $('connection').className = `connection ${status}`;
  if (status === 'replaced') {
    showDialog('Chat is open in another tab', [
      el('p', { textContent: 'Only one tab can be connected at a time.' }),
    ], [['Use it here', () => location.reload(), 'primary']]);
  }
}

async function startApp() {
  $('setup').hidden = true;
  $('app').hidden = false;
  renderMe();
  for (const contact of await store.allContacts()) state.contacts.set(contact.id, contact);
  for (const message of (await store.allMessages()).sort((a, b) => a.at - b.at)) {
    if (!state.chats.has(message.chat)) state.chats.set(message.chat, []);
    state.chats.get(message.chat).push(message);
  }
  try {
    state.config = await (await fetch('config')).json();
  } catch (error) {
    console.error(error); // offline: keep the defaults
  }
  $('demo-note').hidden = !state.config.demo;
  render();

  connection = new Connection({
    signNonce: (nonce) => ({ user: state.identity.id, sig: sign(state.identity, `qds-chat-login:${nonce}`) }),
    onFrame: handleFrame,
    onState: showConnection,
  });
  connection.connect();
  openInvite();
}

async function finishSetup(name) {
  state.identity = createIdentity();
  state.name = name;
  state.inviteCode = randomHex(8);
  await store.setSetting('identity', state.identity.seed);
  await store.setSetting('name', state.name);
  await store.setSetting('inviteCode', state.inviteCode);
  // Ask the browser not to clear our data when disk space runs low
  navigator.storage?.persist?.();
  await startApp();
}

function bindEvents() {
  $('setup-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const name = $('setup-name').value.trim();
    if (name && !state.identity) finishSetup(name);
  });
  $('restore').onclick = () => $('backup-file').click();
  $('backup-file').onchange = ({ target }) => target.files[0] && restoreBackup(target.files[0]);
  $('open-invite').onclick = showInvite;
  $('open-settings').onclick = showSettings;
  $('open-contact').onclick = showContact;
  $('back').onclick = () => { state.active = null; render(); };

  const draft = $('draft');
  const resize = () => {
    draft.style.height = 'auto';
    draft.style.height = `${draft.scrollHeight + 2}px`;
  };
  draft.addEventListener('input', resize);
  draft.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $('composer').requestSubmit();
    }
  });
  $('composer').addEventListener('submit', async (event) => {
    event.preventDefault();
    const body = draft.value.trim();
    if (!body) return;
    // The server counts characters the same way: by code point
    if ([...body].length > state.config.max_body_chars) {
      return toast(`Messages can be up to ${state.config.max_body_chars} characters.`);
    }
    draft.value = '';
    resize();
    await sendMessage(state.active, 'text', body);
    $('messages').scrollTop = $('messages').scrollHeight;
  });

  $('dialog').addEventListener('cancel', (event) => {
    if (connection?.state === 'replaced') event.preventDefault();
  });
  $('dialog-body').addEventListener('submit', (event) => event.preventDefault());
  document.addEventListener('visibilitychange', markRead);
  window.addEventListener('hashchange', () => state.identity && openInvite());
}

async function main() {
  bindEvents();
  const seed = await store.getSetting('identity');
  if (seed) {
    state.identity = identityFromSeed(seed);
    state.name = await store.getSetting('name');
    state.inviteCode = await store.getSetting('inviteCode');
    return startApp();
  }
  const invite = parseInvite(location.hash);
  if (invite && !invite.invalid) {
    $('setup-invite').textContent = `${invite.name} invited you to chat.`;
    $('setup-invite').hidden = false;
  }
  $('setup').hidden = false;
  $('setup-name').focus();
}

main().catch((error) => {
  console.error(error);
  toast('This browser blocked local storage, which the chat needs. Try a normal (not private) window.');
});
