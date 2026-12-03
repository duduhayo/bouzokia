import type {ReactNode} from 'react';
import {NextIntlClientProvider} from 'next-intl';
import '../globals.css';

export default function HomeLayout({children}: {children: ReactNode}) {
  return <html lang="en" dir="ltr"><body><NextIntlClientProvider>{children}</NextIntlClientProvider></body></html>;
}
