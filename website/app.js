import { createPlayer } from './terminal-player.js';

const COPIED_MS = 2000;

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
    const response = await fetch('demo-data.json');
    if (!response.ok) throw new Error(`demo-data.json: HTTP ${response.status}`);
    createPlayer(target, { data: await response.json(), autoplay: true });
  } catch (error) {
    console.error(error);
    target.textContent = 'The replay could not be loaded. The video above shows the same output.';
  }
}

setUpCopyButtons();
setUpTerminal();
