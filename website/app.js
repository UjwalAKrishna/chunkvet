import { createPlayer } from './terminal-player.js?v=2';

const COPIED_MS = 2000;
const TILT_DEG = 3;
const PULL = 0.12;

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const finePointer = matchMedia('(pointer: fine)');

async function writeClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // The clipboard API is missing outside secure contexts and can be refused by the browser.
    return false;
  }
}

function setUpCopyButtons() {
  const status = document.getElementById('copy-status');
  for (const button of document.querySelectorAll('button.copy')) {
    const source = document.getElementById(button.dataset.copyFrom ?? 'install-command');
    let timer;
    button.addEventListener('click', async () => {
      const copied = await writeClipboard(button.dataset.copy ?? source.textContent);
      if (!copied) getSelection().selectAllChildren(source);
      button.textContent = copied ? 'Copied' : 'Selected';
      status.textContent = copied ? 'Copied to the clipboard' : 'Text selected, copy it with your keyboard';
      clearTimeout(timer);
      timer = setTimeout(() => {
        button.textContent = 'Copy';
        status.textContent = '';
      }, COPIED_MS);
    });
    button.hidden = false;
  }
}

async function setUpTerminal() {
  const target = document.getElementById('terminal');
  try {
    const response = await fetch('demo-data.json?v=2');
    if (!response.ok) throw new Error(`demo-data.json: HTTP ${response.status}`);
    createPlayer(target, { data: await response.json(), autoplay: true });
  } catch (error) {
    console.error(error);
    target.textContent = 'The replay could not be loaded. The video further down shows the same output.';
  }
}

/** Without this every install option is listed under its own heading. */
function setUpTabs() {
  const container = document.querySelector('.tabs');
  const list = container.querySelector('.tablist');
  const tabs = [...list.querySelectorAll('button')];
  const select = (chosen) => {
    for (const tab of tabs) {
      const active = tab === chosen;
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
      document.getElementById(tab.dataset.panel).hidden = !active;
    }
  };
  list.setAttribute('role', 'tablist');
  for (const tab of tabs) {
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-controls', tab.dataset.panel);
    const panel = document.getElementById(tab.dataset.panel);
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', tab.id);
    tab.addEventListener('click', () => select(tab));
  }
  list.addEventListener('keydown', (event) => {
    const current = tabs.indexOf(document.activeElement);
    const target = { ArrowRight: current + 1, ArrowLeft: current - 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (current < 0 || target === undefined) return;
    event.preventDefault();
    const next = tabs[(target + tabs.length) % tabs.length];
    select(next);
    next.focus();
  });
  container.classList.add('tabbed');
  list.hidden = false;
  select(tabs[0]);
}

function setUpScrollEffects() {
  const nav = document.querySelector('.nav');
  const bar = document.querySelector('.progress');
  let queued = false;
  const update = () => {
    queued = false;
    const range = document.documentElement.scrollHeight - innerHeight;
    bar.style.setProperty('transform', `scaleX(${range > 0 ? scrollY / range : 0})`);
    nav.classList.toggle('scrolled', scrollY > 16);
  };
  const queue = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(update);
  };
  addEventListener('scroll', queue, { passive: true });
  addEventListener('resize', queue);
  update();
  document.addEventListener('visibilitychange', () => {
    document.documentElement.classList.toggle('paused', document.hidden);
  });
}

/** Hide only what is still below the screen, so nothing already visible flashes. */
function setUpReveal() {
  if (reducedMotion.matches) return;
  const observer = new IntersectionObserver(
    (entries) => {
      entries
        .filter((entry) => entry.isIntersecting)
        .forEach(({ target }, order) => {
          target.style.setProperty('--i', String(order % 4));
          target.classList.add('in');
          target.classList.remove('wait');
          observer.unobserve(target);
        });
    },
    { rootMargin: '0px 0px -8% 0px' },
  );
  for (const item of document.querySelectorAll('.rv')) {
    if (item.getBoundingClientRect().top < innerHeight) continue;
    item.classList.add('wait');
    observer.observe(item);
  }
}

/** The sheet is shown already cut; this joins it up and cuts it again once it scrolls into view. */
function setUpCutter() {
  if (reducedMotion.matches) return;
  const cutter = document.getElementById('cutter');
  const replay = document.getElementById('replay-cut');
  replay.addEventListener('click', () => {
    cutter.classList.remove('run');
    cutter.classList.add('armed');
    // Reading the layout applies the joined state before the transitions start.
    void cutter.offsetWidth;
    cutter.classList.add('run');
  });
  replay.hidden = false;
  if (cutter.getBoundingClientRect().top < innerHeight) return;
  cutter.classList.add('armed');
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      cutter.classList.add('run');
    },
    { threshold: 0.45 },
  );
  observer.observe(cutter);
}

function setUpPointerEffects() {
  if (reducedMotion.matches || !finePointer.matches) return;
  const set = (element, values) => {
    for (const [name, value] of Object.entries(values)) element.style.setProperty(name, value);
  };
  const follow = (element, onMove, rest) => {
    element.addEventListener('pointermove', (event) => {
      const box = element.getBoundingClientRect();
      set(element, onMove(event.clientX - box.left, event.clientY - box.top, box));
    });
    if (rest) element.addEventListener('pointerleave', () => set(element, rest));
  };

  for (const card of document.querySelectorAll('.card')) {
    follow(card, (x, y) => ({ '--mx': `${x}px`, '--my': `${y}px` }));
  }
  for (const button of document.querySelectorAll('a.button')) {
    follow(
      button,
      (x, y, box) => ({ '--dx': `${(x - box.width / 2) * PULL}px`, '--dy': `${(y - box.height / 2) * PULL}px` }),
      { '--dx': '0px', '--dy': '0px' },
    );
  }
  follow(
    document.querySelector('.stage'),
    (x, y, box) => ({
      '--rx': `${(0.5 - y / box.height) * TILT_DEG}deg`,
      '--ry': `${(x / box.width - 0.5) * TILT_DEG}deg`,
    }),
    { '--rx': '0deg', '--ry': '0deg' },
  );
}

setUpCopyButtons();
setUpTabs();
setUpScrollEffects();
setUpReveal();
setUpCutter();
setUpPointerEffects();
setUpTerminal();
