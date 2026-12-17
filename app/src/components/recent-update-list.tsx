'use client';

import {useSyncExternalStore} from 'react';
import {useFormatter, useTranslations} from 'next-intl';
import {displayDate} from '../i18n/format';
import {recentChanges, updateToday, type UpdateChange} from '../update-history';

export type NamedUpdate = UpdateChange & {name: string};

function subscribe(onChange: () => void) {
  const timer = setInterval(onChange, 60_000);
  return () => clearInterval(timer);
}

export function RecentUpdateList({entries, buildDate}: {entries: NamedUpdate[]; buildDate: string}) {
  const t = useTranslations();
  const format = useFormatter();
  const today = useSyncExternalStore(subscribe, updateToday, () => buildDate);
  const recent = recentChanges(entries, today);
  return recent.length ? <ul className="update-list">
    {recent.map(({id, name, label, date}) => <li key={`${date}-${id}-${label}`}>
      <bdi>{name}</bdi> <span className="tag">{t(label)}</span>
      <time dateTime={date}>{displayDate(format, date)}</time>
    </li>)}
  </ul> : <p className="update-empty">{t('noVerifiedUpdates')}</p>;
}
