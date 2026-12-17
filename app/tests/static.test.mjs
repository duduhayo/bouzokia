import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

const exported = path => readFileSync(new URL(`../out/${path}`, import.meta.url), 'utf8');
const page = path => exported(`${path}index.html`).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
const feed = path => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), 'utf8'));
const cardCount = html => (html.match(/<article class="card"(?=[ >])/g) ?? []).length;

test('all locale and section URLs contain cards without JavaScript', () => {
  const tavernas = feed('../greece-tavernas.json').venues.length;
  const clubs = feed('../venues.json').venues.length;
  const israel = feed('../israel-tavernas.json').venues.length;
  assert.equal(cardCount(page('')), clubs + tavernas);
  for (const locale of ['en', 'he', 'el']) {
    for (const [section, minimum] of [['', clubs + tavernas], ['tavernas/', tavernas], ['israel/', israel]]) {
      const html = page(`${locale}/${section}`);
      const messages = feed(`src/i18n/messages/${locale}.json`);
      assert.ok(html.includes(`<html lang="${locale}" dir="${locale === 'he' ? 'rtl' : 'ltr'}">`));
      assert.ok(html.includes(messages[section === 'israel/' ? 'israelTitle' : 'heading']),
        `Missing translated heading on /${locale}/${section}`);
      if (section === 'israel/') assert.ok(cardCount(html) >= minimum);
      else assert.equal(cardCount(html), minimum);
      for (const alternate of ['en', 'he', 'el']) {
        assert.ok(new RegExp(`hrefLang="${alternate}" href="[^"]*/${alternate}/${section}"`, 'i').test(html),
          `Missing ${alternate} alternate on /${locale}/${section}`);
      }
    }
  }
});

test('Greece taverna guide shows the supplied groups without promoting leads to listings', () => {
  const groups = {
    israeliParty: ['Stou Thoma', 'Pame Psiri', 'Nissos', 'Old Ithaki'],
    greekParty: ['Agioneri Peristeri', 'Agioneri Panormou', 'Aristotle - Piraeus', 'THEAMA', 'Ammos Live', 'Mayor Kolonaki'],
    authentic: ['To Tefteri Tou Vyrona', 'Old Ithaki', 'Peran', 'Archdiacon', 'Eliott'],
  };
  for (const locale of ['en', 'he', 'el']) {
    const html = page(`${locale}/tavernas/`);
    const messages = feed(`src/i18n/messages/${locale}.json`);
    assert.ok(html.includes(messages.tavernaGuide.intro));
    for (const [key, names] of Object.entries(groups)) {
      const group = html.match(new RegExp(`<section[^>]*aria-labelledby="guide-${key}"[^>]*>(.*?)</section>`, 's'))?.[1];
      assert.ok(group?.includes(messages.tavernaGuide[key]), `Missing ${locale} ${key} guide group`);
      assert.equal((group.match(/<li>/g) ?? []).length, names.length);
      for (const name of names) assert.ok(group.includes(`<bdi>${name}</bdi>`));
      if (key === 'israeliParty') assert.ok(group.includes(messages.tavernaGuide.oldIthakiLunch));
      if (key === 'authentic') assert.ok(group.includes(messages.tavernaGuide.oldIthakiEvening));
    }
    assert.ok(html.includes('href="#venue-57"') && html.includes('id="venue-57"'));
    assert.ok(html.includes(`href="/${locale}/#venue-38"`) && page(`${locale}/`).includes('id="venue-38"'));
    assert.ok(!page(`${locale}/`).includes('id="taverna-guide"'));
  }
});

test('updates pages show the latest check for each feed without exposing research warnings', () => {
  const clubs = feed('../last-update.json');
  const tavernas = feed('../last-greece-tavernas-update.json');
  const israel = feed('../last-israel-tavernas-update.json');
  const reports = [
    ['all', clubs.updated, [...clubs.addedIds, ...clubs.changedIds]],
    ['tavernas', tavernas.updated, [...tavernas.addedIds, ...tavernas.changedIds]],
    ['israel', israel.checked, israel.published],
  ];
  for (const locale of ['en', 'he', 'el']) {
    const messages = feed(`src/i18n/messages/${locale}.json`);
    const html = page(`${locale}/updates/`);
    assert.ok(html.includes(`<h1>${messages.updates}</h1>`));
    assert.ok(page(`${locale}/`).includes(`href="/${locale}/updates/"`));
    for (const [section, date, entries] of reports) {
      const card = html.match(new RegExp(`<section[^>]*aria-labelledby="update-${section}"[^>]*>(.*?)</section>`, 's'))?.[1];
      assert.ok(card, `Missing ${section} update card`);
      assert.ok(card.includes(`<time dateTime="${date}">`));
      assert.equal(card.includes(messages.noVerifiedUpdates), entries.length === 0);
    }
    for (const warning of [...clubs.warnings, ...tavernas.warnings, ...israel.warnings]) {
      if (warning) assert.ok(!html.includes(warning));
    }
  }
});

test('deployment origin is used in the crawlable sitemap', {skip: !(process.env.SITE_URL || process.env.RENDER_EXTERNAL_URL)}, () => {
  const origin = process.env.SITE_URL || process.env.RENDER_EXTERNAL_URL;
  const sitemap = exported('sitemap.xml');
  assert.ok(exported('robots.txt').includes(`Sitemap: ${new URL('/sitemap.xml', origin).href}`));
  assert.equal((sitemap.match(/<loc>/g) ?? []).length, 12);
  assert.ok(sitemap.includes(new URL('/he/israel/', origin).href));
  assert.ok(sitemap.includes(new URL('/el/updates/', origin).href));
});
