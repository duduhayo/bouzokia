export type ListingTranslations<Field extends string> = Partial<Record<Field, {he: string; el: string}>>;

export interface GreeceVenue {
  id: number;
  venue: string;
  city: string;
  area: string;
  type: string;
  status: string;
  artists: string;
  days: string[];
  price: string;
  confidence: string;
  image?: string;
  note?: string;
  checked?: string;
  sourceName?: string;
  sourceUrl?: string;
  translations?: ListingTranslations<'area' | 'artists' | 'price'>;
}

export interface Performer {
  performer_name: string;
  event_date_or_explicit_recurring_day: string;
  valid_through: string;
}

export interface IsraelVenue {
  id: string;
  venue_name_en: string;
  venue_name_he: string;
  city_en: string;
  city_he: string;
  schedule_text_en: string;
  schedule_text_he: string;
  schedule_text_el?: string;
  performers: {
    current_names: Performer[];
    previously_advertised_names?: string[];
    display_text_en: string;
    display_text_he: string;
    display_text_el?: string;
  };
  source_urls: string[];
}

export interface IsraelDirectory {
  generated_at: string;
  venues: IsraelVenue[];
  event_history?: IsraelDirectory['upcoming_events'];
  upcoming_events: {
    event_id: string;
    event_name: string;
    venue: string;
    city: string;
    date: string;
    time: string;
    status: string;
    artists: string[];
    price_notes?: string;
    source_url: string;
    translations?: ListingTranslations<'event_name' | 'time'>;
  }[];
}
