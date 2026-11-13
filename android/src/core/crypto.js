// Sealed transport helpers (AES-256-GCM). Works in the Android WebView and in Node (tests).
const te = new TextEncoder(), td = new TextDecoder();
export const b64 = bytes => { let s = ''; const c = 0x8000; for (let i = 0; i < bytes.length; i += c) s += String.fromCharCode.apply(null, bytes.subarray(i, i + c)); return btoa(s); };
export const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
export const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
export const randomBytes = n => crypto.getRandomValues(new Uint8Array(n));
export const newId = () => hex(randomBytes(16));
export const sha256Hex = async bytes => hex(await crypto.subtle.digest('SHA-256', bytes));
const key = raw => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);

export async function seal(rawKey, obj, aad) {
  const iv = randomBytes(12);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: te.encode(aad) }, await key(rawKey), te.encode(JSON.stringify(obj))));
  return { n: b64(iv), c: b64(ct) };
}
export async function unseal(rawKey, env, aad) {
  const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: unb64(env.n), additionalData: te.encode(aad) }, await key(rawKey), unb64(env.c));
  return JSON.parse(td.decode(pt));
}
