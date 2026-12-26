'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const COLORS = ['#e8a420', '#78be34', '#1cb096', '#3e7ce8', '#a054d6', '#d64696'];
const still = matchMedia('(prefers-reduced-motion: reduce)');

// films play only while they can be seen, and never when somebody asked for less motion
{
  const stop = $('.pause'), first = $('.hero .film'); let halted = still.matches;
  const sign = () => { stop.classList.toggle('off', first.paused); stop.setAttribute('aria-label', first.paused ? 'Play the film' : 'Pause the film'); };
  const see = new IntersectionObserver(list => { for (const e of list) { if (e.isIntersecting && !halted) e.target.play().catch(() => {}); else e.target.pause(); } }, {threshold: .15});
  $$('.film').forEach(f => see.observe(f));
  first.addEventListener('play', sign); first.addEventListener('pause', sign); sign();
  stop.addEventListener('click', () => { halted = !first.paused; $$('.film').forEach(f => halted ? f.pause() : f === first && f.play()); });
}

// before and after
{
  const box = $('.compare'), range = box.querySelector('input');
  const set = () => box.style.setProperty('--x', range.value + '%');
  range.addEventListener('input', set); set();
}

// track icons: the same rules as scripts/reapertino_track_names.lua
const match = (() => {
  const LETTER = {'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss', 'æ': 'ae', 'ø': 'oe'};
  const plain = s => s.normalize('NFC').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase().replace(/[äöüßæø]/g, c => LETTER[c]).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\p{L}/gu, c => c < '\u0080' ? c : '?').replace(/[^a-z\d?]/g, ' ');
  const words = s => plain(s).replace(/\d+/g, ' $& ').match(/[a-z\d?]+/g) || [];
  const entry = new Map(), glue = new Set(GLUE), ends = new Set(); let longest = 1;
  RULES.forEach((rules, level) => rules.forEach(([key, list]) => list.split(',').forEach(e => {
    for (const v of [e.trim(), e.trim().replace(/ä/g, 'a').replace(/ö/g, 'o').replace(/ü/g, 'u')]) { const w = words(v); longest = Math.max(longest, w.length); entry.set(w.join(' '), [key, level]); }
  })));
  ENDINGS.forEach(e => { ends.add(words(e)[0]); ends.add(words(e.replace('ö', 'o'))[0]); });
  const known = w => { if (entry.has(w)) return w; const s = w.length > 3 && /[a-z]s$/.test(w) && w.slice(0, -1); return s && entry.has(s) ? s : null; };
  const split = w => {
    if (w.length > 40) return [];
    for (let i = 3; i <= w.length - 2; i++) {
      const a = w.slice(0, i), b = w.slice(i), ka = known(a), kb = b.length > 2 ? known(b) : null;
      if ((ka || glue.has(a)) && (kb || glue.has(b)) && (ka || kb)) return [ka || a, kb || b];
    }
    for (const e of ends) if (w.length > e.length + 2 && w.endsWith(e)) return [e];
    return [];
  };
  const read = s => {
    const w = []; for (const x of words(s)) { if (known(x) || glue.has(x)) w.push(x); else { const p = split(x); w.push(...(p.length ? p : [x])); } }
    let best = null, level = 9;
    for (let i = 0; i < w.length;) {
      let n = 1;
      for (let k = Math.min(longest, w.length - i); k > 0; k--) { const e = entry.get(known(w.slice(i, i + k).join(' ')) || ''); if (e) { n = k; if (e[1] <= level) [best, level] = e; break; } }
      i += n;
    }
    return best;
  };
  return name => read(name.replace(/\([^()]*\)|\[[^\]]*\]/g, ' ')) || read(name);
})();
{
  const at = i => `--mx:${i % 8 / 7 * 100}%;--my:${Math.floor(i / 8) / (Math.ceil(SYMBOLS.length / 8) - 1) * 100}%`, color = i => COLORS[Math.floor(i / SYMBOLS.length * COLORS.length)];
  const name = $('#name'), sym = $('#sym'), says = $('#says'), wall = $('#wall'), tries = $('#tries');
  SYMBOLS.forEach(([key, title], i) => {
    const b = document.createElement('button'), s = document.createElement('i'), li = document.createElement('li');
    b.type = 'button'; b.title = title; b.setAttribute('aria-label', title); s.className = 'sym'; s.style = at(i) + ';--t:' + color(i); b.append(s); li.append(b); wall.append(li);
    b.addEventListener('click', () => { name.value = RULES.flat().find(r => r[0] === key)[1].split(',')[0].replace(/\b[a-z]/g, c => c.toUpperCase()); show(); });
  });
  const show = () => {
    const k = match(name.value), i = SYMBOLS.findIndex(s => s[0] === k);
    [...wall.querySelectorAll('button')].forEach((b, n) => b.classList.toggle('on', n === i));
    sym.classList.toggle('none', i < 0); if (i >= 0) sym.style = at(i);
    $('.track').style.setProperty('--t', i < 0 ? '#77777d' : color(i)); says.textContent = i < 0 ? (name.value.trim() ? 'No icon for this one' : 'Type a name') : SYMBOLS[i][1];
  };
  for (const n of ['Kick In', '808', 'Rhodes', 'GTR L', 'Strings Legato', 'Gesang', 'Vocal Reverb', 'Saxophone']) { const b = document.createElement('button'); b.type = 'button'; b.textContent = n; b.addEventListener('click', () => { name.value = n; show(); }); tries.append(b); }
  name.addEventListener('input', show); show();
}

// the keyboard
{
  const ROWS = [[...'1234567890'], [...'QWERTYUIOP'], [...'ASDFGHJKL', ';', "'"], [...'ZXCVBNM', ',', '.', '/'], ['Space', 'Enter']];
  const board = $('#board'), does = $('#does'), keys = {}; let layer = '', last = 'X', near = false;
  for (const row of ROWS) {
    const d = document.createElement('div'); d.className = 'row';
    for (const k of row) { const b = document.createElement('button'); b.type = 'button'; b.textContent = k; b.className = k.length > 1 ? k.toLowerCase() : ''; b.style.setProperty('--k', COLORS[Object.keys(keys).length % 6]); b.addEventListener('click', () => press(k)); keys[k] = b; d.append(b); }
    board.append(d);
  }
  const press = k => {
    if (!KEYS[layer][k]) return false;
    last = k; for (const n in keys) keys[n].classList.toggle('on', n === k);
    does.replaceChildren(...[...(layer ? [layer] : []), k].map(t => { const e = document.createElement('kbd'); e.textContent = t; return e; }), document.createTextNode(KEYS[layer][k])); return true;
  };
  const paint = l => {
    layer = l; $$('[data-l]').forEach(b => b.setAttribute('aria-pressed', b.dataset.l === l));
    for (const k in keys) { const f = KEYS[l][k]; keys[k].classList.toggle('has', !!f); keys[k].disabled = !f; keys[k].title = f || ''; keys[k].setAttribute('aria-label', f ? `${l ? l + ' ' : ''}${k}: ${f}` : k); }
    press(last) || press({'': 'X', Ctrl: 'T', Shift: 'R'}[l]);
  };
  $$('[data-l]').forEach(b => b.addEventListener('click', () => paint(b.dataset.l)));
  new IntersectionObserver(e => { near = e[0].isIntersecting; }, {threshold: .3}).observe(board);
  addEventListener('keydown', e => {          // letters only while the keyboard is in view; Space, Enter and everything with Ctrl or Command stay with the browser
    if (!near || e.ctrlKey || e.metaKey || e.altKey || e.repeat || e.target.closest?.('input')) return;
    const k = /^Key[A-Z]$/.test(e.code) && e.key.length === 1 ? e.key.toUpperCase() : e.key; if (!keys[k] || k.length > 1) return;
    const l = e.shiftKey ? 'Shift' : ''; if (l !== layer && KEYS[l][k]) { last = k; paint(l); } else press(k);
  });
  paint('');
}

// the two looks
{
  const TEXT = {dark: 'After Logic 13: deep greys, round buttons, bold icons.', classic: 'After Logic 11 and 12: a light control bar, softer greys, the older keys.'};
  $$('[data-look]').forEach(b => b.addEventListener('click', () => {
    $$('[data-look]').forEach(x => x.setAttribute('aria-pressed', x === b)); $('.looks').classList.toggle('c', b.dataset.look === 'classic'); $('#lookText').textContent = TEXT[b.dataset.look];
  }));
}

$('#copy').addEventListener('click', async e => {
  const b = e.currentTarget;
  try { await navigator.clipboard.writeText($('#cmd').textContent); b.textContent = 'Copied'; }
  catch { getSelection().selectAllChildren($('#cmd')); b.textContent = 'Selected'; }
  setTimeout(() => { b.textContent = 'Copy'; }, 1800);
});
