// Read-only Windows financial snapshots (issue #79).
// This module never computes money. It stores an authenticated snapshot beside the existing
// sync meta and returns a clearly marked stale copy when Windows cannot be reached.
const PREFIX = 'insights.v1.';
const VIEWS = ['hisab', 'udhaar', 'parties', 'projects', 'stages', 'weekly'];
const DAY = 24 * 60 * 60 * 1000;

const keyFor = (view, body = {}) => PREFIX + view + (Object.keys(body).length ? ':' + JSON.stringify(body) : '');

function decorate(record, { stale = false, error = '' } = {}) {
  const saved = record.fetched_at || '';
  const age = saved ? Date.now() - new Date(saved).getTime() : Infinity;
  const tooOld = Number.isFinite(age) && age > DAY;
  return {
    ...record,
    cached: true,
    offline: Boolean(stale),
    stale: Boolean(stale || tooOld),
    too_old: tooOld,
    last_synced: saved,
    error: error || record.error || '',
  };
}

function empty(view, body, error) {
  return {
    format: 1, view, data: null, body, generated_at: '', as_of: '',
    source: null, fetched_at: '', cached: false, offline: true, stale: true,
    too_old: false, last_synced: '', error: error || 'No Windows snapshot saved on this phone yet.',
  };
}

export async function refreshSnapshot(store, engine, view, body = {}) {
  if (!VIEWS.includes(view) && view !== 'party_detail') throw new Error('Unknown insights view.');
  const out = await engine.call('insights_snapshot', { view, ...body }, { timeout: 60000 });
  if (!out || out.format !== 1 || out.view !== view || !out.data) throw new Error('Windows sent an unrecognised financial snapshot.');
  const record = { ...out, body, fetched_at: new Date().toISOString() };
  await store.setMeta(keyFor(view, body), record);
  return decorate(record);
}

export async function readSnapshot(store, engine, view, { body = {}, refresh = false } = {}) {
  const key = keyFor(view, body);
  if (refresh) {
    try { return await refreshSnapshot(store, engine, view, body); }
    catch (error) {
      const cached = await store.meta(key);
      return cached ? decorate(cached, { stale: true, error: error.message || String(error) })
        : empty(view, body, error.message || String(error));
    }
  }
  const cached = await store.meta(key);
  return cached ? decorate(cached) : empty(view, body);
}

export async function refreshAllSnapshots(store, engine) {
  const errors = [];
  for (const view of VIEWS) {
    try { await refreshSnapshot(store, engine, view); }
    catch (error) { errors.push(view + ': ' + (error.message || String(error))); }
  }
  return errors;
}

export async function hasSnapshot(store, view, body = {}) {
  return Boolean(await store.meta(keyFor(view, body)));
}

export const INSIGHT_VIEWS = VIEWS;
