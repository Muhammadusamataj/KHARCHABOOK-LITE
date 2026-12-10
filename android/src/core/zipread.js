// Read only some files from a ZIP, without loading the whole ZIP into memory (Android 1.0.17).
// The signed update ZIP holds every released APK (about 430 MB in 1.0.16). Loading it whole and unpacking every
// file could make the app run out of memory; this reads the ZIP's table of contents from the end of the file, then
// reads and unpacks only the entries that are asked for. Works on a File/Blob (anything with .size and .slice()).
import { inflateSync } from 'fflate';

const NOT_UPDATE = 'This file is not a Diwan-e-Hisaab Android update package.';
const bytes = async (blob, start, end) => new Uint8Array(await blob.slice(start, end).arrayBuffer());

export async function readZipEntries(blob, wanted) {
  const size = blob.size;
  const tailLen = Math.min(size, 22 + 65535);               // end record (22 bytes) + the longest possible comment
  const tail = await bytes(blob, size - tailLen, size), tv = new DataView(tail.buffer);
  let end = -1;
  for (let i = tailLen - 22; i >= 0; i--) if (tv.getUint32(i, true) === 0x06054b50) { end = i; break; }
  if (end < 0) throw new Error(NOT_UPDATE);
  const count = tv.getUint16(end + 10, true), dirSize = tv.getUint32(end + 12, true), dirStart = tv.getUint32(end + 16, true);
  if (count === 0xffff || dirStart === 0xffffffff || dirStart + dirSize > size) throw new Error(NOT_UPDATE);
  const dir = await bytes(blob, dirStart, dirStart + dirSize), dv = new DataView(dir.buffer), text = new TextDecoder();
  const out = {};
  for (let i = 0, p = 0; i < count; i++) {
    if (p + 46 > dir.length || dv.getUint32(p, true) !== 0x02014b50) throw new Error(NOT_UPDATE);
    const method = dv.getUint16(p + 10, true), packed = dv.getUint32(p + 20, true), plain = dv.getUint32(p + 24, true);
    const nameLen = dv.getUint16(p + 28, true), extraLen = dv.getUint16(p + 30, true), noteLen = dv.getUint16(p + 32, true);
    const local = dv.getUint32(p + 42, true), name = text.decode(dir.subarray(p + 46, p + 46 + nameLen));
    p += 46 + nameLen + extraLen + noteLen;
    if (name.endsWith('/') || !wanted(name)) continue;
    if (packed === 0xffffffff || plain === 0xffffffff || local === 0xffffffff) throw new Error(NOT_UPDATE);
    const head = await bytes(blob, local, local + 30), hv = new DataView(head.buffer);
    if (hv.getUint32(0, true) !== 0x04034b50) throw new Error(NOT_UPDATE);
    const start = local + 30 + hv.getUint16(26, true) + hv.getUint16(28, true);
    const raw = await bytes(blob, start, start + packed);
    if (method === 0) out[name] = raw;
    else if (method === 8) out[name] = inflateSync(raw, { out: new Uint8Array(plain) });
    else throw new Error(NOT_UPDATE);
    if (out[name].length !== plain) throw new Error(NOT_UPDATE);
  }
  return out;
}

// The entry whose name is `file` itself or ends with "/file" (the update ZIP keeps everything in one folder).
export const zipName = file => name => name === file || name.endsWith('/' + file);
