// parsePairing() copied verbatim from the oldest Android source snapshot (git show b81b649:android/src/core/sync.js).
// tailscale_pairing.mjs runs it on Windows 2.8.4's 6-field pairing code to prove older phones ignore p[5].
import { unb64 } from '../../src/core/crypto.js';

export function parsePairing(text) {
  const p = String(text || '').trim().split('|');
  if (p.length < 4 || p[0] !== 'kbpair1' || !/^[0-9a-f]{8,64}$/.test(p[1]) || !/^[\d.]+:\d+$/.test(p[2])) throw new Error('This is not a KharchaBook pairing code.');
  let key; try { key = unb64(p[3]); } catch (e) { key = null; }
  if (!key || key.length !== 32) throw new Error('This is not a KharchaBook pairing code.');
  return { server_id: p[1], base: 'http://' + p[2], key, name: p[4] || 'Computer' };
}
