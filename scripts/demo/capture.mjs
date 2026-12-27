// Run the real CLI on examples/ and save what it printed to website/demo-data.json.
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { runCommand, writeDemoData } from './capture-helpers.mjs';

const fromRepo = (relative) => fileURLToPath(new URL(`../../${relative}`, import.meta.url));

// The virtual environment if there is one, otherwise Python from PATH. PYTHON overrides both.
const python =
  process.env.PYTHON ??
  [fromRepo('.venv/Scripts/python.exe'), fromRepo('.venv/bin/python')].find((file) => existsSync(file)) ??
  'python';

/** Run chunkvet inside examples/. Every example has known damage, so exit code 1 is expected. */
async function chunkvet(args) {
  const result = await runCommand(python, ['-m', 'chunkvet', ...args], { cwd: fromRepo('examples') });
  if (result.code !== 1 || result.stderr) {
    throw new Error(`chunkvet ${args.join(' ')}: expected exit code 1, got ${result.code}\n${result.output}`);
  }
  return { ...result, stdout: result.stdout.replaceAll('\r\n', '\n') };
}

const plain = (line) => line.replace(/\x1b\[[\d;]*m/g, '');

/** Cut a report before the "Worst boundaries" heading and before each later numbered boundary. */
function sections(report) {
  const parts = [[]];
  for (const line of report.trimEnd().split('\n')) {
    const text = plain(line);
    if (text.startsWith('Worst boundaries') || /^ *([2-9]|\d{2,})\. /.test(text)) parts.push([]);
    parts.at(-1).push(line);
  }
  return parts.map((lines) => `${lines.join('\n')}\n`);
}

/** The whole report, unedited, with a reading pause between its sections. */
function reportSteps(report, pauses) {
  const parts = sections(report);
  if (parts.length !== pauses.length + 1) throw new Error(`Expected ${pauses.length + 1} sections, got ${parts.length}`);
  return parts.flatMap((text, i) => [
    ...(i ? [{ type: 'pause', ms: pauses[i - 1] }] : []),
    { type: 'output', text },
  ]);
}

const chunks = await chunkvet(['chunks.jsonl', '--top', '2']);
const docs = await chunkvet(['./docs', '--chunk-size', '400', '--top', '1']);
const json = await chunkvet(['chunks.jsonl', '--json']);

// Same text as `jq .summary`, without needing jq on the machine that captures.
const summary = JSON.stringify(JSON.parse(json.stdout).summary, null, 2);

// The social card shows the split table: from its rule line to its last row.
const lines = chunks.stdout.split('\n');
const cardStart = lines.findIndex((line) => plain(line).includes('CV001 split-table  table continues'));
const cardEnd = lines.findLastIndex((line) => plain(line).trimStart().startsWith('|'));
if (cardStart < 0 || cardEnd < cardStart) throw new Error('The split table is missing from the report.');

await writeDemoData(fromRepo('website/demo-data.json'), {
  product: 'chunkvet',
  tagline: 'Lint your RAG chunks before you embed them.',
  install: 'uvx chunkvet <path>',
  url: 'https://chunkvet.pages.dev',
  accent: '#f59e0b',
  og: { text: lines.slice(cardStart, cardEnd + 1).join('\n') },
  scenes: [
    {
      title: 'Lint a chunks file',
      caption: 'chunkvet finds the tables and code blocks that your text splitter cut in half.',
      hold: 5000,
      steps: [
        { type: 'command', text: 'uvx chunkvet chunks.jsonl --top 2' },
        ...reportSteps(chunks.stdout, [3000, 4500]),
      ],
    },
    {
      title: 'Preview a splitter on your docs',
      caption: 'Point it at a docs folder to see what a simple size-based splitter does to it.',
      hold: 5000,
      steps: [
        { type: 'command', text: 'uvx chunkvet ./docs --chunk-size 400 --top 1' },
        ...reportSteps(docs.stdout, [2500]),
      ],
    },
    {
      title: 'Fail the build in CI',
      caption: 'The JSON report is for scripts, and exit code 1 fails the CI job.',
      hold: 4000,
      steps: [
        { type: 'command', text: 'uvx chunkvet chunks.jsonl --json | jq .summary' },
        { type: 'output', text: `${summary}\n` },
        { type: 'pause', ms: 2500 },
        // A pipe reports the exit code of jq, so the exit code is shown on a run of its own.
        { type: 'command', text: 'uvx chunkvet chunks.jsonl --json > report.json; echo "exit code $?"' },
        { type: 'output', text: `exit code ${json.code}\n` },
      ],
    },
  ],
});
