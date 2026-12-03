import {defineRouting} from 'next-intl/routing';

export const routing = defineRouting({
  locales: ['en', 'he', 'el'],
  defaultLocale: 'en',
});

export type Locale = typeof routing.locales[number];

export const languageNames: Record<Locale, string> = {en: 'English', he: 'עברית', el: 'Ελληνικά'};
