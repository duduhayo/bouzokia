import {getFormatter, getTranslations} from 'next-intl/server';
import clubs from '../../../venues.json';
import tavernas from '../../../greece-tavernas.json';
import israel from '../../../israel-tavernas.json';
import clubsReport from '../../../last-update.json';
import tavernasReport from '../../../last-greece-tavernas-update.json';
import israelReport from '../../../last-israel-tavernas-update.json';
import {sectionLabels, sectionPath} from '../app/routes';
import {displayDate, listingText} from '../i18n/format';
import type {Locale} from '../i18n/routing';
import type {IsraelDirectory} from '../listing-types';

type UpdateLabel = 'updateAdded' | 'updateChanged' | 'updatePerformer' | 'updateShow';
type UpdateEntry = {id: string | number; name: string; label: UpdateLabel};

function greeceUpdates(venues: {id: number; venue: string}[], report: {addedIds: number[]; changedIds: number[]}) {
  const names = new Map(venues.map(venue => [venue.id, venue.venue]));
  const added = new Set(report.addedIds);
  return [...new Set([...added, ...report.changedIds])].flatMap((id): UpdateEntry[] => {
    const name = names.get(id);
    if (!name) {
      console.warn(`Published Greek update references missing listing ${id}`);
      return [];
    }
    return [{id, name, label: added.has(id) ? 'updateAdded' : 'updateChanged'}];
  });
}

const israelLabels = {
  patches: 'updateChanged',
  additions: 'updateAdded',
  performers: 'updatePerformer',
  events: 'updateShow',
} as const satisfies Record<string, UpdateLabel>;

function israelUpdates(directory: IsraelDirectory, published: {id: string; kind: string}[], locale: Locale) {
  return published.flatMap(({id, kind}): UpdateEntry[] => {
    switch (kind) {
      case 'patches':
      case 'additions':
      case 'performers': {
        const venue = directory.venues.find(item => item.id === id);
        if (venue) return [{id, name: locale === 'he' ? venue.venue_name_he : venue.venue_name_en, label: israelLabels[kind]}];
        break;
      }
      case 'events': {
        const event = directory.upcoming_events.find(item => item.event_id === id);
        if (event) return [{id, name: listingText(event.event_name, event.translations?.event_name, locale), label: israelLabels[kind]}];
        break;
      }
    }
    console.warn(`Published Israel update has no matching ${kind} listing: ${id}`);
    return [];
  });
}

export async function LatestUpdates({locale}: {locale: Locale}) {
  const t = await getTranslations({locale});
  const format = await getFormatter({locale});
  const feeds = [
    {section: 'all', title: 'updateBouzoukia', date: clubsReport.updated, entries: greeceUpdates(clubs.venues, clubsReport)},
    {section: 'tavernas', title: 'liveTavernas', date: tavernasReport.updated, entries: greeceUpdates(tavernas.venues, tavernasReport)},
    {section: 'israel', title: 'israelTavernas', date: israelReport.checked, entries: israelUpdates(israel, israelReport.published, locale)},
  ] as const;

  return <div className="grid">
    {feeds.map(({section, title, date, entries}) =>
      <section key={section} className="card update-card" aria-labelledby={`update-${section}`}>
        <h2 id={`update-${section}`}>{t(title)}</h2>
        <p className="update-date">{t('lastChecked')} <time dateTime={date}>{displayDate(format, date)}</time></p>
        {entries.length ? <ul className="update-list">
          {entries.map(({id, name, label}) => <li key={`${id}-${label}`}>
            <bdi>{name}</bdi> <span className="tag">{t(label)}</span>
          </li>)}
        </ul> : <p className="update-empty">{t('noVerifiedUpdates')}</p>}
        <a className="source-link" href={sectionPath(locale, section)}>{t('browseListings', {section: t(sectionLabels[section])})}</a>
      </section>
    )}
  </div>;
}
