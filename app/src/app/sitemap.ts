import type {MetadataRoute} from 'next';
import {routing} from '../i18n/routing';
import {sections, sectionPath, siteUrl} from './routes';

export const dynamic = 'force-static';

export default function sitemap(): MetadataRoute.Sitemap {
  if (!siteUrl) return [];
  return routing.locales.flatMap(locale => sections.map(section => ({
    url: new URL(sectionPath(locale, section), siteUrl).href,
  })));
}
