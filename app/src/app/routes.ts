import type {Metadata} from 'next';
import {getTranslations} from 'next-intl/server';
import {routing, type Locale} from '../i18n/routing';

export const sections = ['all', 'tavernas', 'israel', 'updates'] as const;
export type Section = typeof sections[number];
export const sectionLabels = {all: 'allVenues', tavernas: 'liveTavernas', israel: 'israelTavernas', updates: 'updates'};

export function sectionPath(locale: Locale, section: Section) {
  return `/${locale}/${section === 'all' ? '' : `${section}/`}`;
}

export const siteUrl = process.env.SITE_URL || process.env.RENDER_EXTERNAL_URL;

export async function sectionMetadata(locale: Locale, section: Section): Promise<Metadata> {
  const t = await getTranslations({locale});
  const languages = Object.fromEntries(routing.locales.map(lang => [lang, sectionPath(lang, section)]));
  return {
    title: `${t(sectionLabels[section])} | ${t('title')}`,
    description: t(section === 'updates' ? 'updatesIntro' : section === 'israel' ? 'israelIntro' : 'intro'),
    ...(siteUrl ? {metadataBase: new URL(siteUrl)} : {}),
    alternates: {
      canonical: sectionPath(locale, section),
      languages: {...languages, 'x-default': languages.en},
    },
  };
}
