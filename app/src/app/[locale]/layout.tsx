import {hasLocale, NextIntlClientProvider} from 'next-intl';
import {notFound} from 'next/navigation';
import {routing} from '../../i18n/routing';
import '../globals.css';

export const dynamicParams = false;

export function generateStaticParams() {
  return routing.locales.map(locale => ({locale}));
}

export default async function LocaleLayout({params, children}: LayoutProps<'/[locale]'>) {
  const {locale} = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  return <html lang={locale} dir={locale === 'he' ? 'rtl' : 'ltr'}>
    <body><NextIntlClientProvider>{children}</NextIntlClientProvider></body>
  </html>;
}
