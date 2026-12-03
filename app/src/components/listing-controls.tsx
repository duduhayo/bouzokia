import type {ReactNode} from 'react';

type InputProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
};

type FilterProps = InputProps & {
  all: string;
  values: string[];
  translate: (value: string) => string;
};

export function Filter({label, all, values, value, onChange, translate}: FilterProps) {
  return <select className="sel" aria-label={label} value={value} onChange={event => onChange(event.target.value)}>
    <option value="">{all}</option>
    {values.map(option => <option key={option} value={option}>{translate(option)}</option>)}
  </select>;
}

export function Search({label, value, onChange}: InputProps) {
  return <input type="search" aria-label={label} placeholder={label} value={value}
    onChange={event => onChange(event.target.value)} />;
}

export function SourceLink({url, children}: {url?: string; children: ReactNode}) {
  if (!url || !/^https?:\/\//i.test(url)) return null;
  return <a className="source-link" href={url} target="_blank" rel="noopener">{children} ↗</a>;
}
