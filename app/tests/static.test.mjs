import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

const exported = path => readFileSync(new URL(`../out/${path}`, import.meta.url), 'utf8');
const page = path => exported(`${path}index.html`).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
const feed = path => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), 'utf8'));
const cardCount = html => (html.match(/<article class="card">/g) ?? []).length;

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

test('deployment origin is used in the crawlable sitemap', {skip: !(process.env.SITE_URL || process.env.RENDER_EXTERNAL_URL)}, () => {
  const origin = process.env.SITE_URL || process.env.RENDER_EXTERNAL_URL;
  const sitemap = exported('sitemap.xml');
  assert.ok(exported('robots.txt').includes(`Sitemap: ${new URL('/sitemap.xml', origin).href}`));
  assert.equal((sitemap.match(/<loc>/g) ?? []).length, 9);
  assert.ok(sitemap.includes(new URL('/he/israel/', origin).href));
});
