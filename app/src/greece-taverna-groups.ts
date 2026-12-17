import type {GreeceVenue} from './listing-types';

type GuideVenue = {
  en: string;
  he: string;
  listingId?: number;
  note?: 'oldIthakiLunch' | 'oldIthakiEvening' | 'toTefteri';
};

const oldIthaki = {en: 'Old Ithaki', he: 'אולד איטאקי'};
const groups: {key: 'israeliParty' | 'greekParty' | 'authentic'; venues: GuideVenue[]}[] = [
  {key: 'israeliParty', venues: [
    {en: 'Stou Thoma', he: 'סטו תומה', listingId: 57},
    {en: 'Pame Psiri', he: 'פאמה פסירי'},
    {en: 'Nissos', he: 'ניסוס'},
    {...oldIthaki, note: 'oldIthakiLunch'},
  ]},
  {key: 'greekParty', venues: [
    {en: 'Agioneri Peristeri', he: 'אגיונרי פריסטרי', listingId: 58},
    {en: 'Agioneri Panormou', he: 'אגיונרי פאנורמו'},
    {en: 'Aristotle - Piraeus', he: 'אריסטוטל'},
    {en: 'THEAMA', he: 'תאמה', listingId: 18},
    {en: 'Ammos Live', he: 'אמוס לייב', listingId: 38},
    {en: 'Mayor Kolonaki', he: 'מאיור קולונאקי'},
  ]},
  {key: 'authentic', venues: [
    {en: 'To Tefteri Tou Vyrona', he: 'טופטרי טו וירונה', note: 'toTefteri'},
    {...oldIthaki, note: 'oldIthakiEvening'},
    {en: 'Peran', he: 'פראן'},
    {en: 'Archdiacon', he: 'ארכידיאקון'},
    {en: 'Eliott', he: 'אליוט'},
  ]},
];

export function resolveTavernaGroups(listings: GreeceVenue[]) {
  return groups.map(({key, venues}) => ({
    key,
    venues: venues.map(venue => ({...venue, listing: listings.find(item => item.id === venue.listingId)})),
  }));
}

export type TavernaGroups = ReturnType<typeof resolveTavernaGroups>;
