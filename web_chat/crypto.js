// Keys, signatures and invite links. A user's ID is their Ed25519 public key.
// tweetnacl is used because browsers disable WebCrypto on plain http:// LAN pages.

const nacl = window.nacl;
const utf8 = new TextEncoder();

export const toBase64 = (bytes) => btoa(String.fromCharCode(...bytes));
const fromBase64 = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
const toUrl = (text) => text.replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
const fromUrl = (text) => fromBase64(text.replaceAll('-', '+').replaceAll('_', '/'));

export const randomHex = (bytes) =>
  [...nacl.randomBytes(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');

export function createIdentity() {
  const seed = nacl.randomBytes(32);
  return identityFromSeed(toBase64(seed));
}

/** Throws if the seed is not a valid key. */
export function identityFromSeed(seed) {
  const pair = nacl.sign.keyPair.fromSeed(fromBase64(seed));
  return { seed, id: toUrl(toBase64(pair.publicKey)), secretKey: pair.secretKey };
}

export const sign = (identity, text) =>
  toBase64(nacl.sign.detached(utf8.encode(text), identity.secretKey));

export function verify(userId, text, signature) {
  try {
    return nacl.sign.detached.verify(utf8.encode(text), fromBase64(signature), fromUrl(userId));
  } catch {
    return false; // malformed key or signature
  }
}

/** Short code two people can compare to be sure they have each other's real key. */
export function safetyCode(userId) {
  const hash = nacl.hash(utf8.encode(userId));
  return [...hash.slice(0, 12)].map((byte) => String(byte).padStart(3, '0')).join(' ');
}

export function inviteLink(base, identity, name, code) {
  // The part after # is never sent to the server
  return `${base}#${new URLSearchParams({ invite: identity.id, name, code })}`;
}

export function parseInvite(hash) {
  const params = new URLSearchParams(hash.replace(/^#/, ''));
  const id = params.get('invite');
  if (id === null) return null;
  const name = (params.get('name') ?? '').trim().slice(0, 40);
  const code = params.get('code') ?? '';
  const valid = /^[A-Za-z0-9_-]{43}$/.test(id) && name && /^[0-9a-f]{16}$/.test(code);
  return valid ? { id, name, code } : { invalid: true };
}
