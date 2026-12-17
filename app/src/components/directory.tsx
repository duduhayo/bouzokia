import {getFormatter, getTranslations} from 'next-intl/server';
import clubs from '../../../venues.json';
import tavernas from '../../../greece-tavernas.json';
import israel from '../../../israel-tavernas.json';
import {GreeceListings} from './greece-listings';
import {resolveTavernaGroups} from '../greece-taverna-groups';
import {IsraelListings} from './israel-listings';
import {LatestUpdates} from './latest-updates';
import {languageNames, routing, type Locale} from '../i18n/routing';
import {sectionLabels, sectionPath, sections, type Section} from '../app/routes';
import {displayDate} from '../i18n/format';

const greece = [...clubs.venues, ...tavernas.venues].sort((a, b) => a.id - b.id);
const tavernaGroups = resolveTavernaGroups(greece);
const updated = clubs.updated > tavernas.updated ? clubs.updated : tavernas.updated;

function jerusalemToday() {
  return new Intl.DateTimeFormat('sv-SE', {timeZone: 'Asia/Jerusalem', dateStyle: 'short'}).format(new Date());
}

export default async function Directory({locale, section}: {locale: Locale; section: Section}) {
  const t = await getTranslations({locale});
  const format = await getFormatter({locale});
  const isIsrael = section === 'israel';
  const showsTavernas = section === 'tavernas';
  const isUpdates = section === 'updates';
  const showsGreece = !isIsrael && !isUpdates;

  return <>
    <header className="wrap">
      <nav className="language-picker" aria-label={t('language')}>
        {routing.locales.map(lang =>
          <a key={lang} className="view-button" href={sectionPath(lang, section)}
            lang={lang} hrefLang={lang} aria-current={lang === locale ? 'true' : undefined}>{languageNames[lang]}</a>
        )}
      </nav>
      {showsGreece && <span className="tag">{t('updated', {date: displayDate(format, updated), total: greece.length})}</span>}
      <h1>{isUpdates ? t('updates') : isIsrael ? t('israelTitle') : <>{t('heading')}<br /><bdi>2026–2027</bdi></>}</h1>
      <p className="lead">{t(isUpdates ? 'updatesIntro' : isIsrael ? 'israelIntro' : 'intro')}</p>
      {showsGreece && <div className="alert"><b>{t('important')}</b> {t('alert')}</div>}
      <nav className="venue-views" aria-label={t('views')}>
        {sections.map(key =>
          <a key={key} className="view-button" href={sectionPath(locale, key)}
            aria-current={key === section ? 'page' : undefined}>{t(sectionLabels[key])}</a>
        )}
      </nav>
    </header>
    <main className="wrap">
      {isUpdates ? <LatestUpdates locale={locale} /> : isIsrael
        ? <IsraelListings directory={israel} today={jerusalemToday()} />
        : <GreeceListings listings={showsTavernas ? tavernas.venues : greece} groups={showsTavernas ? tavernaGroups : undefined} />}
    </main>
    <footer className="footer"><div className="wrap">{t('footer')}</div></footer>
  </>;
}
