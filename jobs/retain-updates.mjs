import {existsSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {parseUpdateHistory, recentChanges, reportChanges, updateToday} from '../app/src/update-history.ts';

const results = process.argv[2];
if (!results) throw new Error('Expected the directory containing the daily agent artifacts');

const historyFile = 'recent-updates.json';
const read = path => JSON.parse(readFileSync(path, 'utf8'));
const feeds = [
  ['all', 'bouzoukia', 'last-update.json'],
  ['tavernas', 'greece-tavernas', 'last-greece-tavernas-update.json'],
  ['israel', 'israel-tavernas', 'last-israel-tavernas-update.json'],
];
const changes = feeds.flatMap(([section, agent, report]) => {
  const folder = join(results, `venue-agent-${agent}`);
  const previous = reportChanges(section, read(report));
  return existsSync(folder) ? [...previous, ...reportChanges(section, read(join(folder, report)))] : previous;
});

const history = parseUpdateHistory(read(historyFile));
writeFileSync(historyFile, JSON.stringify(recentChanges([...history, ...changes], updateToday()), null, 2) + '\n');
