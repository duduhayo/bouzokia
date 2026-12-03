'use client';

import {useState} from 'react';
import {useFormatter, useLocale, useTranslations} from 'next-intl';
import {displayDate, listingText} from '../i18n/format';
import type {IsraelDirectory, IsraelVenue, Performer} from '../listing-types';
import {Filter, Search, SourceLink} from './listing-controls';

export function IsraelListings({directory, today}: {directory: IsraelDirectory; today: string}) {
  const [query, setQuery] = useState('');
  const [city, setCity] = useState('');
  const {venues, upcoming_events, generated_at} = directory;
  const locale = useLocale();
  const t = useTranslations();
  const format = useFormatter();
  const q = query.trim().toLowerCase();
  const find = (fields: (string | undefined)[]) => fields.join(' ').toLowerCase().includes(q);
  const events = upcoming_events.filter(event => event.status === 'scheduled' && event.date >= today);
  const cityNames = new Map(venues.map(venue => [venue.city_en, venue.city_he]));
  const cityLabel = (city: string) => locale === 'he' ? cityNames.get(city) || city : city;
  const cityOptions = [...new Set([...cityNames.keys(), ...events.map(event => event.city)])].sort();
  const matches = venues.map(venue => ({
    venue, lineup: venue.performers.current_names.filter(entry => entry.valid_through >= today)
  })).filter(({venue, lineup}) => (!city || venue.city_en === city) &&
    find([venue.venue_name_en, venue.venue_name_he, venue.city_en, venue.city_he,
      ...lineup.map(entry => entry.performer_name)]));
  const shows = events.filter(event => (!city || event.city === city) &&
    find([event.event_name, event.translations?.event_name?.he, event.translations?.event_name?.el,
      event.venue, event.city, cityNames.get(event.city), ...event.artists]));

  return <>
    <div className="filters">
      <Search label={t('searchIsrael')} value={query} onChange={setQuery} />
      <Filter label={t('israelCity')} all={t('labels.All cities')} values={cityOptions}
        value={city} onChange={setCity} translate={cityLabel} />
    </div>
    <p className="summary" role="status">{t('israelSummary', {
      shown: matches.length, total: venues.length, events: shows.length, date: displayDate(format, generated_at.slice(0, 10))
    })}</p>
    <h2>{t('israelVenues')}</h2>
    <div className="grid">
      {matches.length ? matches.map(({venue, lineup}) =>
        <IsraelCard key={venue.id} venue={venue} lineup={lineup} />) : <p>{t('noIsrael')}</p>}
    </div>
    <h2>{t('israelEvents')}</h2>
    <div className="grid">
      {shows.length ? shows.map(event => <article key={event.event_id} className="card">
        <h3><bdi>{listingText(event.event_name, event.translations?.event_name, locale)}</bdi></h3>
        <p className="area"><bdi>{event.venue}</bdi> · <bdi>{cityLabel(event.city)}</bdi></p>
        <p><strong>{t('when')}</strong> <time dateTime={event.date}><bdi>{displayDate(format, event.date)}</bdi></time> · <bdi>{listingText(event.time, event.translations?.time, locale)}</bdi></p>
        <p><strong>{t('performers')}</strong> <bdi>{event.artists.join(', ')}</bdi></p>
        {event.price_notes && <p dir="auto">{event.price_notes}</p>}
        <SourceLink url={event.source_url}>{t('showDetails')}</SourceLink>
      </article>) : <p>{t('noEvents')}</p>}
    </div>
  </>;
}

function IsraelCard({venue, lineup}: {venue: IsraelVenue; lineup: Performer[]}) {
  const locale = useLocale();
  const t = useTranslations();
  const format = useFormatter();
  const performers = venue.performers;
  const bilingual = (english: string, hebrew: string) => locale === 'he'
    ? <><bdi lang="he">{hebrew}</bdi> <bdi lang="en">{english}</bdi></>
    : <><bdi lang="en">{english}</bdi> <bdi lang="he">{hebrew}</bdi></>;
  const description = (english: string, hebrew: string, greek?: string) =>
    <bdi lang={locale === 'he' || (locale === 'el' && greek) ? locale : 'en'}>
      {locale === 'he' ? hebrew : locale === 'el' ? greek ?? english : english}
    </bdi>;

  return <article className="card">
    <h3>{bilingual(venue.venue_name_en, venue.venue_name_he)}</h3>
    <p className="area">{bilingual(venue.city_en, venue.city_he)}</p>
    <p><strong>{t('liveShows')}</strong> {description(venue.schedule_text_en, venue.schedule_text_he, venue.schedule_text_el)}</p>
    {lineup.length ? <p><strong>{t('announced')}</strong> <bdi>{lineup.map(entry =>
      `${entry.performer_name} (${displayDate(format, entry.event_date_or_explicit_recurring_day)})`).join(', ')}</bdi></p>
      : <p>{(performers.previously_advertised_names?.length ?? 0) > 0 && <><strong>{t('performerNotes')}</strong>{' '}</>}
        {description(performers.display_text_en, performers.display_text_he, performers.display_text_el)}</p>}
    {venue.source_urls.map((url, index) => <SourceLink key={url} url={url}>{t('source')} {index + 1}</SourceLink>)}
  </article>;
}
