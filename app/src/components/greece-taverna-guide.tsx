import {getTranslations} from 'next-intl/server';
import {sectionPath} from '../app/routes';
import type {Locale} from '../i18n/routing';
import type {GreeceVenue} from '../listing-types';

type GuideVenue = {
  en: string;
  he: string;
  listingId?: number;
  note?: 'oldIthakiLunch' | 'oldIthakiEvening' | 'toTefteri';
};

const oldIthaki = {en: 'Old Ithaki', he: 'אולד איטאקי'};
const groups: {key: 'israeliParty' | 'greekParty' | 'authentic'; venues: GuideVenue[]}[] = [
  {key: 'israeliParty', venues: [
    {en: 'Stou Thoma', he: 'סטו תומה', listingId: 57},
    {en: 'Pame Psiri', he: 'פאמה פסירי'},
    {en: 'Nissos', he: 'ניסוס'},
    {...oldIthaki, note: 'oldIthakiLunch'},
  ]},
  {key: 'greekParty', venues: [
    {en: 'Agioneri Peristeri', he: 'אגיונרי פריסטרי', listingId: 58},
    {en: 'Agioneri Panormou', he: 'אגיונרי פאנורמו'},
    {en: 'Aristotle - Piraeus', he: 'אריסטוטל'},
    {en: 'THEAMA', he: 'תאמה', listingId: 18},
    {en: 'Ammos Live', he: 'אמוס לייב', listingId: 38},
    {en: 'Mayor Kolonaki', he: 'מאיור קולונאקי'},
  ]},
  {key: 'authentic', venues: [
    {en: 'To Tefteri Tou Vyrona', he: 'טופטרי טו וירונה', note: 'toTefteri'},
    {...oldIthaki, note: 'oldIthakiEvening'},
    {en: 'Peran', he: 'פראן'},
    {en: 'Archdiacon', he: 'ארכידיאקון'},
    {en: 'Eliott', he: 'אליוט'},
  ]},
];

export async function GreeceTavernaGuide({locale, listings}: {locale: Locale; listings: GreeceVenue[]}) {
  const t = await getTranslations({locale});

  return <section aria-labelledby="taverna-guide">
    <h2 id="taverna-guide">{t('tavernaGuide.title')}</h2>
    <p className="summary">{t('tavernaGuide.intro')}</p>
    <div className="grid">
      {groups.map(({key, venues}) => <section key={key} className="card guide-card" aria-labelledby={`guide-${key}`}>
        <h3 id={`guide-${key}`}>{t(`tavernaGuide.${key}`)}</h3>
        <ul>
          {venues.map(venue => {
            const listing = listings.find(item => item.id === venue.listingId);
            const name = locale === 'he' ? <><bdi>{venue.he}</bdi> (<bdi>{venue.en}</bdi>)</> : <bdi>{venue.en}</bdi>;
            return <li key={venue.en}>
              {listing ? <>
                <a href={`${listing.type === 'Live Taverna' ? '' : sectionPath(locale, 'all')}#venue-${listing.id}`}>{name}</a>
                {' '}<span className={`status ${listing.status.toLowerCase()}`}>{t.has(`labels.${listing.status}`) ? t(`labels.${listing.status}`) : listing.status}</span>
              </> : name}
              {venue.note && <div>{t(`tavernaGuide.${venue.note}`)}</div>}
            </li>;
          })}
        </ul>
      </section>)}
    </div>
  </section>;
}
