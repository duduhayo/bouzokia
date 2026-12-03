import {hasLocale} from 'next-intl';
import {notFound} from 'next/navigation';
import Directory from '../../../components/directory';
import {routing} from '../../../i18n/routing';
import {sectionMetadata, sections} from '../../routes';

export const dynamicParams = false;

export function generateStaticParams() {
  return sections.map(section => ({section: section === 'all' ? [] : [section]}));
}

type Props = PageProps<'/[locale]/[[...section]]'>;

async function getRoute(params: Props['params']) {
  const {locale, section: segments = []} = await params;
  const section = sections.find(item => item === (segments[0] ?? 'all'));
  if (!hasLocale(routing.locales, locale) || !section || segments.length > 1) notFound();
  return {locale, section};
}

export async function generateMetadata({params}: Props) {
  const {locale, section} = await getRoute(params);
  return sectionMetadata(locale, section);
}

export default async function LocalizedDirectory({params}: Props) {
  return <Directory {...await getRoute(params)} />;
}
