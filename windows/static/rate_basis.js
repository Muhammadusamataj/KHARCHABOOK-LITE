// Rate basis is a positive whole quantity. Monetary results round half up to rupees.
function readBasis(value) {
  if (value == null || value === '') return null;
  if (!/^\d+$/.test(String(value)) || Number(value) < 1 || Number(value) > 1e12)
    throw new Error('Rate basis must be a whole quantity from 1 to 1,000,000,000,000.');
  return Number(value);
}
function ratio(value) {
  const m = /^(\d+)(?:\.(\d+))?(?:e([+-]?\d+))?$/i.exec(String(Number(value)));
  if (!m) throw new Error('Enter a valid quantity and rate.');
  const scale = (m[2] || '').length - Number(m[3] || 0);
  const n = BigInt(m[1] + (m[2] || ''));
  return scale < 0 ? [n * 10n ** BigInt(-scale), 1n] : [n, 10n ** BigInt(scale)];
}
function purchaseGross(qty, rate, basis) {
  const [q, qs] = ratio(qty), [r, rs] = ratio(rate);
  const den = qs * rs * BigInt(readBasis(basis) ?? 1);
  const value = Number((2n*q*r + den) / (2n*den));
  if (!Number.isSafeInteger(value)) throw new Error('Calculated amount is outside the supported range.');
  return value;
}
function reviewAmount(qty, rate, basis, amount, accepted, format) {
  const gross = rate == null ? amount : purchaseGross(qty, rate, basis);
  if (Math.max(gross, amount) < 10000000) return true;
  const key = JSON.stringify([qty, rate, basis ?? 1, amount]);
  if (accepted.has(key)) return true;
  const detail = rate == null ? '' : `Quantity ${qty.toLocaleString()} × ${format(rate)} per ${(basis ?? 1).toLocaleString()} = ${format(gross)}. `;
  if (!window.confirm(detail + `Amount to save: ${format(amount)}. Confirm the quantity, rate basis and amount?`)) return false;
  accepted.add(key);
  return true;
}

window.KBRateBasis = {readBasis, purchaseGross, reviewAmount};
