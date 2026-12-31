// The browser database: identity, contacts and chat history (IndexedDB).

const request = (r) => new Promise((resolve, reject) => {
  r.onsuccess = () => resolve(r.result);
  r.onerror = () => reject(r.error);
});

const opening = indexedDB.open('qds-chat', 1);
opening.onupgradeneeded = () => {
  const db = opening.result;
  db.createObjectStore('settings');
  db.createObjectStore('contacts', { keyPath: 'id' });
  db.createObjectStore('messages', { keyPath: 'id' }).createIndex('chat', 'chat');
};
const ready = request(opening);

async function store(name, mode = 'readonly') {
  return (await ready).transaction(name, mode).objectStore(name);
}

export const getSetting = async (key) => request((await store('settings')).get(key));
export const setSetting = async (key, value) => request((await store('settings', 'readwrite')).put(value, key));

export const allContacts = async () => request((await store('contacts')).getAll());
export const putContact = async (contact) => request((await store('contacts', 'readwrite')).put(contact));

export const getMessage = async (id) => request((await store('messages')).get(id));
export const allMessages = async () => request((await store('messages')).getAll());
export const putMessage = async (message) => request((await store('messages', 'readwrite')).put(message));

/** Delete a contact and the whole conversation with them. */
export async function removeContact(id) {
  const keys = await request((await store('messages')).index('chat').getAllKeys(id));
  const messages = await store('messages', 'readwrite');
  await Promise.all(keys.map((key) => request(messages.delete(key))));
  await request((await store('contacts', 'readwrite')).delete(id));
}

export async function exportAll() {
  const [identity, name, inviteCode] = await Promise.all(['identity', 'name', 'inviteCode'].map(getSetting));
  return {
    format: 'qds-chat-backup-1',
    settings: { identity, name, inviteCode },
    contacts: await allContacts(),
    messages: await allMessages(),
  };
}

export async function importAll(backup) {
  const tx = (await ready).transaction(['settings', 'contacts', 'messages'], 'readwrite');
  const done = new Promise((resolve, reject) => {
    tx.oncomplete = resolve;
    tx.onerror = tx.onabort = () => reject(tx.error);
  });
  for (const [key, value] of Object.entries(backup.settings)) tx.objectStore('settings').put(value, key);
  for (const contact of backup.contacts) tx.objectStore('contacts').put(contact);
  for (const message of backup.messages) tx.objectStore('messages').put(message);
  await done;
}
