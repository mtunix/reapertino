// The page: films, comparison, track icons, keyboard, the two looks. SYMBOLS, RULES, GLUE, ENDINGS
// and KEYS come from data.js, which site/make.py writes.
'use strict';

const COLORS = ['#e8a420', '#78be34', '#1cb096', '#3e7ce8', '#a054d6', '#d64696'];

const find = (selector) => document.querySelector(selector);
const findAll = (selector) => [...document.querySelectorAll(selector)];

// marks the pressed one of a row of buttons for people who hear the page
function setPressed(buttons, isPressed) {
  for (const button of buttons) button.setAttribute('aria-pressed', isPressed(button));
}

function makeButton(text) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = text;
  return button;
}

// ---------------- Films ----------------
// They play only while they can be seen, and never when somebody asked for less motion

{
  const films = findAll('.film');
  const firstFilm = find('.hero .film');
  const pauseButton = find('.pause');
  let halted = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const showState = () => {
    pauseButton.classList.toggle('off', firstFilm.paused);
    const label = firstFilm.paused ? 'Play the film' : 'Pause the film';
    pauseButton.setAttribute('aria-label', label);
  };

  const observer = new IntersectionObserver((entries) => {
    for (const { isIntersecting, target } of entries) {
      if (isIntersecting && !halted) target.play().catch(() => {});
      else target.pause();
    }
  }, { threshold: 0.15 });
  for (const film of films) observer.observe(film);

  firstFilm.addEventListener('play', showState);
  firstFilm.addEventListener('pause', showState);
  showState();

  pauseButton.addEventListener('click', () => {
    halted = !firstFilm.paused;
    if (halted) films.forEach((film) => film.pause());
    else firstFilm.play();
  });
}

// ---------------- Before and after ----------------

{
  const box = find('.compare');
  const slider = box.querySelector('input');
  const showPosition = () => box.style.setProperty('--x', slider.value + '%');
  slider.addEventListener('input', showPosition);
  showPosition();
}

// ---------------- The icon for a track name ----------------
// The same rules as scripts/reapertino_track_names.lua

const iconForName = (() => {
  const PLAIN_LETTERS = { ä: 'ae', ö: 'oe', ü: 'ue', ß: 'ss', æ: 'ae', ø: 'oe' };

  // only a-z, digits and spaces. "?" stands for a letter of another script
  const plain = (text) => text
    .normalize('NFC')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .toLowerCase()
    .replace(/[äöüßæø]/g, (letter) => PLAIN_LETTERS[letter])
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/\p{L}/gu, (letter) => (letter < '\u0080' ? letter : '?'))
    .replace(/[^a-z\d?]/g, ' ');

  const toWords = (text) => plain(text).replace(/\d+/g, ' $& ').match(/[a-z\d?]+/g) || [];

  // people also write umlauts without their dots
  const withoutDots = (text) => text.replace(/ä/g, 'a').replace(/ö/g, 'o').replace(/ü/g, 'u');

  const rules = new Map(); // words -> [icon, level]. A lower level is stronger
  let longestRule = 1; // in words
  RULES.forEach((level, levelNumber) => {
    for (const [icon, list] of level) {
      for (const entry of list.split(',')) {
        for (const spelling of [entry.trim(), withoutDots(entry.trim())]) {
          const words = toWords(spelling);
          longestRule = Math.max(longestRule, words.length);
          rules.set(words.join(' '), [icon, levelNumber]);
        }
      }
    }
  });

  const glue = new Set(GLUE);
  const endings = new Set();
  for (const ending of ENDINGS) {
    endings.add(toWords(ending)[0]);
    endings.add(toWords(ending.replace('ö', 'o'))[0]);
  }

  // the word as the rules know it, also without the s of a plural. null: not known
  const known = (word) => {
    if (rules.has(word)) return word;
    const isPlural = word.length > 3 && /[a-z]s$/.test(word);
    return isPlural && rules.has(word.slice(0, -1)) ? word.slice(0, -1) : null;
  };

  // "leadvocal" -> ["lead", "vocal"], [] when no part is known
  const splitWord = (word) => {
    if (word.length > 40) return [];
    for (let i = 3; i <= word.length - 2; i++) {
      const first = word.slice(0, i);
      const second = word.slice(i);
      const knownFirst = known(first);
      const knownSecond = second.length > 2 ? known(second) : null;
      const firstFits = knownFirst || glue.has(first);
      const secondFits = knownSecond || glue.has(second);
      if (firstFits && secondFits && (knownFirst || knownSecond)) {
        return [knownFirst || first, knownSecond || second];
      }
    }
    for (const ending of endings) {
      if (word.length > ending.length + 2 && word.endsWith(ending)) return [ending];
    }
    return [];
  };

  const read = (text) => {
    const words = [];
    for (const word of toWords(text)) {
      const parts = known(word) || glue.has(word) ? [] : splitWord(word);
      words.push(...(parts.length ? parts : [word]));
    }
    // the longest rule at each place. Of rules with the same level the last one wins
    let best = null;
    let bestLevel = Infinity;
    let i = 0;
    while (i < words.length) {
      let used = 1;
      for (let count = Math.min(longestRule, words.length - i); count > 0; count--) {
        const rule = rules.get(known(words.slice(i, i + count).join(' ')) || '');
        if (rule) {
          used = count;
          const [icon, level] = rule;
          if (level <= bestLevel) [best, bestLevel] = [icon, level];
          break;
        }
      }
      i += used;
    }
    return best;
  };

  // what stands in brackets counts only when the rest says nothing
  return (name) => read(name.replace(/\([^()]*\)|\[[^\]]*\]/g, ' ')) || read(name);
})();

// ---------------- Track icons ----------------

{
  const EXAMPLES = [
    'Kick In', '808', 'Rhodes', 'GTR L', 'Strings Legato', 'Gesang', 'Vocal Reverb', 'Saxophone',
  ];
  const NO_ICON_COLOR = '#77777d';
  const COLUMNS = 8; // of img/icons.webp
  const ROWS = Math.ceil(SYMBOLS.length / COLUMNS);

  const nameField = find('#name');
  const symbol = find('#sym');
  const caption = find('#says');
  const wall = find('#wall');
  const examples = find('#tries');

  const place = (i) => {
    const x = (i % COLUMNS) / (COLUMNS - 1) * 100;
    const y = Math.floor(i / COLUMNS) / (ROWS - 1) * 100;
    return `--mx:${x}%;--my:${y}%`;
  };
  const color = (i) => COLORS[Math.floor(i / SYMBOLS.length * COLORS.length)];

  const show = () => {
    const icon = iconForName(nameField.value);
    const i = SYMBOLS.findIndex(([key]) => key === icon);
    const found = i >= 0;
    wall.querySelectorAll('button').forEach((button, n) => button.classList.toggle('on', n === i));
    symbol.classList.toggle('none', !found);
    if (found) symbol.style = place(i);
    find('.track').style.setProperty('--t', found ? color(i) : NO_ICON_COLOR);
    if (found) caption.textContent = SYMBOLS[i][1];
    else caption.textContent = nameField.value.trim() ? 'No icon for this one' : 'Type a name';
  };

  const tryName = (name) => {
    nameField.value = name;
    show();
  };

  // the first word that leads to an icon, "Electric Guitar"
  const exampleFor = (icon) => {
    const [, list] = RULES.flat().find(([key]) => key === icon);
    return list.split(',')[0].replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
  };

  SYMBOLS.forEach(([icon, title], i) => {
    const button = makeButton('');
    button.title = title;
    button.setAttribute('aria-label', title);
    const picture = document.createElement('i');
    picture.className = 'sym';
    picture.style = `${place(i)};--t:${color(i)}`;
    button.append(picture);
    button.addEventListener('click', () => tryName(exampleFor(icon)));
    const item = document.createElement('li');
    item.append(button);
    wall.append(item);
  });

  for (const name of EXAMPLES) {
    const button = makeButton(name);
    button.addEventListener('click', () => tryName(name));
    examples.append(button);
  }

  nameField.addEventListener('input', show);
  show();
}

// ---------------- The keyboard ----------------

{
  const ROWS = [
    [...'1234567890'],
    [...'QWERTYUIOP'],
    [...'ASDFGHJKL', ';', "'"],
    [...'ZXCVBNM', ',', '.', '/'],
    ['Space', 'Enter'],
  ];
  // the key that is shown when the last one does nothing with this modifier
  const FIRST_KEY = { '': 'X', Ctrl: 'T', Shift: 'R' };

  const board = find('#board');
  const description = find('#does');
  const modifierButtons = findAll('[data-l]');
  const buttons = {}; // key -> its button
  let modifier = '';
  let lastKey = 'X';
  let inView = false;

  // shows what a key does. False when it does nothing
  const press = (key) => {
    const action = KEYS[modifier][key];
    if (!action) return false;
    lastKey = key;
    for (const name in buttons) buttons[name].classList.toggle('on', name === key);
    const caps = (modifier ? [modifier, key] : [key]).map((text) => {
      const cap = document.createElement('kbd');
      cap.textContent = text;
      return cap;
    });
    description.replaceChildren(...caps, document.createTextNode(action));
    return true;
  };

  const setModifier = (name) => {
    modifier = name;
    setPressed(modifierButtons, (button) => button.dataset.l === name);
    for (const key in buttons) {
      const button = buttons[key];
      const action = KEYS[name][key];
      const chord = name ? `${name} ${key}` : key;
      button.classList.toggle('has', !!action);
      button.disabled = !action;
      button.title = action || '';
      button.setAttribute('aria-label', action ? `${chord}: ${action}` : key);
    }
    if (!press(lastKey)) press(FIRST_KEY[name]);
  };

  let count = 0;
  for (const keys of ROWS) {
    const row = document.createElement('div');
    row.className = 'row';
    for (const key of keys) {
      const button = makeButton(key);
      button.className = key.length > 1 ? key.toLowerCase() : '';
      button.style.setProperty('--k', COLORS[count % COLORS.length]);
      button.addEventListener('click', () => press(key));
      buttons[key] = button;
      row.append(button);
      count++;
    }
    board.append(row);
  }

  for (const button of modifierButtons) {
    button.addEventListener('click', () => setModifier(button.dataset.l));
  }

  new IntersectionObserver((entries) => {
    inView = entries[0].isIntersecting;
  }, { threshold: 0.3 }).observe(board);

  // letters only while the keyboard is in view; Space, Enter and everything with Ctrl or Command
  // stay with the browser
  addEventListener('keydown', (event) => {
    if (!inView || event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
    if (event.target.closest?.('input')) return;
    const isLetter = /^Key[A-Z]$/.test(event.code) && event.key.length === 1;
    const key = isLetter ? event.key.toUpperCase() : event.key;
    if (!buttons[key] || key.length > 1) return;
    const pressed = event.shiftKey ? 'Shift' : '';
    if (pressed !== modifier && KEYS[pressed][key]) {
      lastKey = key;
      setModifier(pressed);
    } else {
      press(key);
    }
  });

  setModifier('');
}

// ---------------- The two looks ----------------

{
  const TEXTS = {
    dark: 'After Logic 13: deep greys, round buttons, bold icons.',
    classic: 'After Logic 11 and 12: a light control bar, softer greys, the older keys.',
  };
  const buttons = findAll('[data-look]');
  for (const button of buttons) {
    button.addEventListener('click', () => {
      const { look } = button.dataset;
      setPressed(buttons, (other) => other === button);
      find('.looks').classList.toggle('c', look === 'classic');
      find('#lookText').textContent = TEXTS[look];
    });
  }
}

// ---------------- The button Copy ----------------

find('#copy').addEventListener('click', async (event) => {
  const button = event.currentTarget;
  const command = find('#cmd');
  try {
    await navigator.clipboard.writeText(command.textContent);
    button.textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren(command);
    button.textContent = 'Selected';
  }
  setTimeout(() => {
    button.textContent = 'Copy';
  }, 1800);
});
