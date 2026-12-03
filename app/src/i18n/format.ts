import type {useFormatter} from 'next-intl';

export function listingText(text: string, translations: {he: string; el: string} | undefined, locale: string) {
  return locale === 'he' || locale === 'el' ? translations?.[locale] ?? text : text;
}

export function displayDate(format: ReturnType<typeof useFormatter>, value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  return format.dateTime(new Date(`${value}T00:00:00Z`), {dateStyle: 'medium'});
}
