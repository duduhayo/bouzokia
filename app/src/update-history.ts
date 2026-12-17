export type UpdateSection = 'all' | 'tavernas' | 'israel';

const israelLabels = {
  patches: 'updateChanged',
  additions: 'updateAdded',
  performers: 'updatePerformer',
  events: 'updateShow',
} as const;

export type UpdateChange = {
  section: UpdateSection;
  date: string;
  id: string | number;
  label: typeof israelLabels[keyof typeof israelLabels];
};

type Report = {updated: string; addedIds: number[]; changedIds: number[]}
  | {checked: string; published: {id: string; kind: string}[]};

function isUpdateChange(value: unknown): value is UpdateChange {
  if (!value || typeof value !== 'object' ||
      !('section' in value && 'date' in value && 'id' in value && 'label' in value)) return false;
  const {section, date, id, label} = value;
  return (section === 'all' || section === 'tavernas' || section === 'israel') &&
    typeof date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(date) &&
    (typeof id === 'string' || typeof id === 'number') &&
    (label === 'updateAdded' || label === 'updateChanged' || label === 'updatePerformer' || label === 'updateShow');
}

export function parseUpdateHistory(value: unknown): UpdateChange[] {
  if (!Array.isArray(value) || !value.every(isUpdateChange)) throw new Error('Invalid recent-updates.json');
  return value;
}

export function reportChanges(section: UpdateSection, report: Report): UpdateChange[] {
  if ('published' in report) {
    return report.published.map(({id, kind}) => {
      if (!Object.hasOwn(israelLabels, kind)) throw new Error(`Unknown Israel update kind: ${kind}`);
      return {section, id, date: report.checked, label: israelLabels[kind as keyof typeof israelLabels]};
    });
  }
  const added = new Set(report.addedIds);
  return [...new Set([...added, ...report.changedIds])].map(id => ({
    section, id, date: report.updated, label: added.has(id) ? 'updateAdded' : 'updateChanged',
  }));
}

export function updateToday(now = new Date()) {
  return new Intl.DateTimeFormat('sv-SE', {timeZone: 'Asia/Jerusalem', dateStyle: 'short'}).format(now);
}

export function recentChanges<T extends UpdateChange>(changes: T[], today: string) {
  const start = new Date(`${today}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - 2);
  const cutoff = start.toISOString().slice(0, 10);
  const recent = new Map<string, T>();
  for (const change of changes) {
    if (change.date >= cutoff && change.date <= today) {
      recent.set(JSON.stringify([change.date, change.section, change.id, change.label]), change);
    }
  }
  return [...recent.values()].sort((a, b) => b.date.localeCompare(a.date));
}
