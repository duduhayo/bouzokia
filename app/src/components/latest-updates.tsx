import {getFormatter, getTranslations} from 'next-intl/server';
import clubs from '../../../venues.json';
import tavernas from '../../../greece-tavernas.json';
import israel from '../../../israel-tavernas.json';
import clubsReport from '../../../last-update.json';
import tavernasReport from '../../../last-greece-tavernas-update.json';
import israelReport from '../../../last-israel-tavernas-update.json';
import history from '../../../recent-updates.json';
import {sectionLabels, sectionPath} from '../app/routes';
import {displayDate, listingText} from '../i18n/format';
import type {Locale} from '../i18n/routing';
import type {IsraelDirectory} from '../listing-types';
import {parseUpdateHistory, recentChanges, reportChanges, updateToday, type UpdateChange} from '../update-history';
import {RecentUpdateList, type NamedUpdate} from './recent-update-list';

function listingName(change: UpdateChange, directory: IsraelDirectory, locale: Locale) {
  const {section, id, label} = change;
  if (section !== 'israel') {
    const feed = section === 'all' ? clubs : tavernas;
    return feed.venues.find(venue => venue.id === id)?.venue;
  }
  if (label === 'updateShow') {
    const event = directory.upcoming_events.find(item => item.event_id === id)
      ?? directory.event_history?.find(item => item.event_id === id);
    if (event) return listingText(event.event_name, event.translations?.event_name, locale);
    return undefined;
  }
  const venue = directory.venues.find(item => item.id === id);
  return locale === 'he' ? venue?.venue_name_he : venue?.venue_name_en;
}

export async function LatestUpdates({locale}: {locale: Locale}) {
  const t = await getTranslations({locale});
  const format = await getFormatter({locale});
  const today = updateToday();
  const changes = recentChanges([
    ...parseUpdateHistory(history),
    ...reportChanges('all', clubsReport),
    ...reportChanges('tavernas', tavernasReport),
    ...reportChanges('israel', israelReport),
  ], today);
  const entries = changes.flatMap((change): NamedUpdate[] => {
    const name = listingName(change, israel, locale);
    if (!name) {
      console.warn(`Published ${change.section} update references missing listing ${change.id}`);
      return [];
    }
    return [{...change, name}];
  });
  const feeds = [
    {section: 'all', title: 'updateBouzoukia', date: clubsReport.updated},
    {section: 'tavernas', title: 'liveTavernas', date: tavernasReport.updated},
    {section: 'israel', title: 'israelTavernas', date: israelReport.checked},
  ] as const;

  return <div className="grid">
    {feeds.map(({section, title, date}) =>
      <section key={section} className="card update-card" aria-labelledby={`update-${section}`}>
        <h2 id={`update-${section}`}>{t(title)}</h2>
        <p className="update-date">{t('lastChecked')} <time dateTime={date}>{displayDate(format, date)}</time></p>
        <RecentUpdateList entries={entries.filter(entry => entry.section === section)} buildDate={today} />
        <a className="source-link" href={sectionPath(locale, section)}>{t('browseListings', {section: t(sectionLabels[section])})}</a>
      </section>
    )}
  </div>;
}
