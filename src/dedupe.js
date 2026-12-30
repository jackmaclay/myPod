'use strict';
// "Do we already have this song?" Scans the iPod folder, the Mac library and any other folders, and answers by title + artist
// (not file name), so a song is never downloaded twice and never stored twice. The same song in two places is cloned, not copied.
const fs = require('fs');
const path = require('path');
const { AUDIO } = require('./sldl');

const LOSSLESS = /\.(flac|wav|aif|aiff|alac)$/i;
// The same rules are in tools/match.py (the iPod writer): change both together.
const SLACK = 10; // seconds: further apart than this is a different recording
// Words in brackets or after " - " that do not make it a different recording. Anything else (live, remix, part 2...) does.
const HARMLESS = /^((\d{4} )?(digital(ly)? )?remaster(ed)?( version)?( \d{4})?|(single|album|original)( (version|mix))?|(mono|stereo)( (version|mix))?|(feat|ft|featuring|with|from) .*|bonus track|explicit|clean|official( music)? (audio|video))$/;
const fold = (s) => String(s || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').normalize('NFC').toLowerCase().replace(/['’`]/g, '');
const words = (s) => s.replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim();

// "Imagine - Remastered 2010" -> "imagine", but "Imagine (Live)" -> "imagine live".
function baseTitle(title) {
  let s = fold(title); const extra = [];
  s = s.replace(/\(([^)]*)\)|\[([^\]]*)\]/g, (_m, a, b) => { extra.push(a || b || ''); return ' '; });
  const [main, ...rest] = s.split(/\s[-–—]\s/);
  const parts = [words(main.replace(/\s(feat|ft|featuring)\b.*$/, ' ')), ...[...extra, ...rest].map(words).filter((w) => w && !HARMLESS.test(w))];
  return parts.filter(Boolean).join(' ') || words(fold(title));
}
const firstArtist = (artist) => words(fold(artist).trim().split(/\s*[,;&/]\s*|\s+(?:and|feat\.?|ft\.?|featuring|x)\s+/)[0]).replace(/^the /, '');
const keyOf = (title, artist) => `${baseTitle(title)}|${firstArtist(artist)}`;
const sameLength = (a, b) => !a || !b || Math.abs(a - b) <= SLACK;

// Title and artist from the file name when there are no tags: "01 - Candy.mp3", "Candy - Paolo Nutini.mp3".
function fromName(file) {
  const b = path.basename(file, path.extname(file));
  if (/ - /.test(b)) { const i = b.lastIndexOf(' - '); const a = b.slice(i + 3); const t = b.slice(0, i).replace(/^\d+[\s.\-]+/, ''); return { title: t, artist: a }; }
  return { title: b.replace(/^\d+[\s.\-]+/, ''), artist: '' };
}

let mm = null;
async function readTags(file) {
  try {
    mm = mm || (await import('music-metadata'));
    const r = await mm.parseFile(file, { duration: false, skipCovers: true });
    const seconds = Math.round((r.format && r.format.duration) || 0);
    if (r.common.title) return { title: r.common.title, artist: r.common.artist || (r.common.artists || [])[0] || '', seconds };
    return { ...fromName(file), seconds };
  } catch { /* unreadable or no tags: fall back to the name */ }
  return fromName(file);
}

// Everything the iPod wants to know about a song: title, artist, album, genre, year, track number.
async function readTagsFull(file) {
  try {
    mm = mm || (await import('music-metadata'));
    const r = await mm.parseFile(file, { duration: false, skipCovers: true }); const c = r.common;
    if (c.title) return { title: c.title, artist: c.artist || (c.artists || [])[0] || '', album: c.album || '', genre: (c.genre || [])[0] || '', year: c.year || 0, track: (c.track && c.track.no) || 0 };
  } catch { /* fall back to the name */ }
  return { ...fromName(file), album: '', genre: '', year: 0, track: 0 };
}

function walk(dir, out = []) {
  let names = [];
  try { names = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  for (const e of names) {
    if (e.name.startsWith('.')) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out); else if (AUDIO.test(e.name)) out.push(p);
  }
  return out;
}

function sidecar(folder) {
  try { return JSON.parse(fs.readFileSync(path.join(folder, '.tags.json'), 'utf8')); } catch { return {}; }
}

// The Spotify names and lengths myPod saved beside its files: { 'file name without extension': { title, artist, seconds } }.
function sidecar(folder) {
  try { return JSON.parse(fs.readFileSync(path.join(folder, '.tags.json'), 'utf8')); } catch { return {}; }
}
const savedFor = (file) => sidecar(path.dirname(file))[path.basename(file, path.extname(file))] || null;

// Index of every song in `dirs`. opts.tags=false uses file names only (fast, for tests).
async function buildIndex(dirs, opts = {}) {
  const map = new Map(); // key -> [{ file, lossless, seconds }]
  const ipod = new Map(); // key -> [seconds], the songs the chosen iPod had when it was last mounted
  if (opts.catalog && opts.catalog.tracks) for (const t of opts.catalog.tracks) { const k = keyOf(t.title, t.artist); ipod.set(k, [...(ipod.get(k) || []), t.seconds || 0]); }
  // Same title and artist, or a file or iPod song with no artist and the same title.
  const lookup = (from, title, artist) => { const t = baseTitle(title); if (!t) return []; const a = firstArtist(artist); return from.get(`${t}|${a}`) || (a && from.get(`${t}|`)) || []; };
  const index = {
    map,
    onIpod(title, artist, seconds = 0) { return lookup(ipod, title, artist).some((s) => sameLength(s, seconds)); },
    ipodCount: () => ipod.size,
    add(file, title, artist, seconds = 0) {
      if (!baseTitle(title)) return;
      const k = keyOf(title, artist);
      const list = map.get(k) || []; if (!list.some((x) => x.file === file)) list.push({ file, lossless: LOSSLESS.test(file), seconds }); map.set(k, list);
    },
    // wantLossless: only a lossless file satisfies the request. seconds: the wanted length, so another recording is not taken for it.
    find(title, artist, wantLossless = false, seconds = 0) {
      const hits = lookup(map, title, artist).filter((x) => sameLength(x.seconds, seconds) && (!wantLossless || x.lossless));
      const pick = hits.sort((x, y) => Number(x.lossless) - Number(y.lossless))[0]; // MP3 preferred when MP3 is wanted
      return pick ? pick.file : null;
    },
    // A file counts under its own tags and under the Spotify name saved beside it: uploaders' tags are often different.
    async addFile(file) {
      const tags = opts.tags === false ? fromName(file) : await readTags(file); const saved = savedFor(file);
      const seconds = (saved && saved.seconds) || tags.seconds || 0;
      index.add(file, tags.title, tags.artist, seconds);
      if (saved && saved.title) index.add(file, saved.title, saved.artist, seconds);
    },
    size: () => map.size,
  };
  for (const dir of dirs.filter(Boolean)) for (const f of walk(dir)) await index.addFile(f);
  return index;
}

module.exports = { buildIndex, keyOf, sameLength, savedFor, baseTitle, firstArtist, fromName, readTagsFull, LOSSLESS };
