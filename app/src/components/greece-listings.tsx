'use client';

import {useState} from 'react';
import {useFormatter, useLocale, useTranslations} from 'next-intl';
import {displayDate, listingText} from '../i18n/format';
import type {GreeceVenue} from '../listing-types';
import {Filter, Search, SourceLink} from './listing-controls';

const days = ['All', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const cities = ['Athens', 'Thessaloniki'];
const types = ['Bouzoukia / Live Stage', 'Club / Music Hall', 'Live Music / Rebetiko', 'Live Taverna'];
const statuses = ['Open', 'Upcoming', 'Changed', 'Paused', 'Temporarily closed', 'Expected', 'Closed', 'Needs confirmation'];

export function GreeceListings({listings, tavernas}: {listings: GreeceVenue[]; tavernas: boolean}) {
  const [query, setQuery] = useState('');
  const [day, setDay] = useState('All');
  const [city, setCity] = useState('');
  const [type, setType] = useState('');
  const [status, setStatus] = useState('');
  const t = useTranslations();
  const label = (value: string) => t.has(`labels.${value}`) ? t(`labels.${value}`) : value;
  const q = query.trim().toLowerCase();
  const matches = listings.filter(v =>
    (day === 'All' || v.days.includes(day)) && (!city || v.city === city) &&
    (!status || v.status === status) && (!type || v.type === type) &&
    [v.venue, v.artists, v.area, v.city, label(v.city), v.translations?.artists?.he,
      v.translations?.artists?.el, v.translations?.area?.he, v.translations?.area?.el].join(' ').toLowerCase().includes(q));

  return <>
    <div className="filters">
      <Search label={t('searchGreece')} value={query} onChange={setQuery} />
      <Filter label={t('city')} all={label('All cities')} values={cities} value={city} onChange={setCity} translate={label} />
      {!tavernas && <Filter label={t('venueType')} all={label('All types')} values={types}
        value={type} onChange={setType} translate={label} />}
      <Filter label={t('status')} all={label('All statuses')} values={statuses} value={status} onChange={setStatus} translate={label} />
      <div className="days">
        {days.map(value => <button key={value} type="button" className={value === day ? 'on' : undefined}
          aria-pressed={value === day} onClick={() => setDay(value)}>{label(value)}</button>)}
      </div>
    </div>
    <p className="summary" role="status">{t(tavernas ? 'tavernasSummary' : 'greeceSummary', {
      shown: matches.length, total: listings.length
    })}</p>
    <div className="grid">
      {matches.length ? matches.map(venue => <GreeceCard key={venue.id} venue={venue} label={label} />)
        : <p>{t(tavernas && !listings.length ? 'noTavernas' : 'noListings')}</p>}
    </div>
  </>;
}

function GreeceCard({venue: v, label}: {venue: GreeceVenue; label: (value: string) => string}) {
  const [imageFailed, setImageFailed] = useState(false);
  const locale = useLocale();
  const t = useTranslations();
  const format = useFormatter();
  return <article className="card" id={`venue-${v.id}`}>
    <div className="cover">
      {v.image && !imageFailed && <img src={v.image} alt={t('imageAlt', {venue: v.venue})}
        loading="lazy" onError={() => setImageFailed(true)} />}
      <div className="cover-title">{label(v.city)} · <bdi>{listingText(v.area, v.translations?.area, locale)}</bdi></div>
    </div>
    <div className="body">
      <div className="top">
        <div><h2 dir="auto">{v.venue}</h2><div className="area">{label(v.type)}</div></div>
        <span className={`status ${v.status.toLowerCase()}`}>{label(v.status)}</span>
      </div>
      <p className="artists" dir="auto">{listingText(v.artists, v.translations?.artists, locale)}</p>
      <div className="meta">
        <div><small>{t('days')}</small><b>{v.days.map(label).join(', ')}</b></div>
        <div><small>{t('price')}</small><b><bdi>{listingText(v.price, v.translations?.price, locale)}</bdi></b></div>
      </div>
      {v.note && <p className="note" dir="auto">{v.note}</p>}
      <div className="confidence"><bdi>{v.confidence}</bdi> · {t('checked', {date: displayDate(format, v.checked || '2026-11-29')})}</div>
      <SourceLink url={v.sourceUrl}>{t('source')}: <bdi>{v.sourceName || t('viewListing')}</bdi></SourceLink>
    </div>
  </article>;
}
