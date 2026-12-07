import datetime as dt
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from update_israel_tavernas import (
    INSTRUCTIONS, apply_verified, expire_listings, instruction_list, select_discovery_city,
    main, show_search_queries, stale_listings,
)


class IsraelUpdaterTests(unittest.TestCase):
    def setUp(self):
        self.target = {
            "id": "il-live-tav-001", "venue_name_en": "Test Taverna", "venue_name_he": "טברנה",
            "city_en": "Jerusalem", "city_he": "ירושלים",
            "performers": {"current_names": [], "names_published": False},
            "verification": {"checked_at": "2026-11-30"},
        }
        self.directory = {
            "generated_at": "2026-11-30T06:00:00+02:00", "venues": [self.target],
            "upcoming_events": [{"event_id": "test-existing", "date": "2026-12-04",
                                 "event_name": "Existing Greek Show", "venue": "Other Hall", "city": "Haifa"}],
            "updater_configuration": {"stale_thresholds_days": {
                "named_event": 2, "recurring_schedule": 14, "venue_open_status": 30,
            }},
        }
        self.today = dt.date(2026, 12, 1)

    def apply(self, kind, row, *quotes, discovery_city="חיפה"):
        result = {key: [] for key in ("patches", "additions", "performers", "events", "warnings")}
        evidence = [{"host": f"source{i}.example", "url": f"https://source{i}.example/", "text": quote}
                    for i, quote in enumerate(quotes)]
        result[kind] = [{**row, "citations": [{"source": i, "quote": quote} for i, quote in enumerate(quotes)]}]
        return apply_verified(self.directory, self.target, result, evidence, self.today, discovery_city=discovery_city)

    def test_hebrew_search_prioritizes_known_branch_and_rotates_familiar_leads(self):
        target = {**self.target, "city_en": "Haifa", "city_he": "חיפה"}
        leads = instruction_list(INSTRUCTIONS.read_text(encoding="utf-8"), "Familiar show leads")
        self.assertIn("טברנה דליה מגדל", leads)
        first, second, _ = show_search_queries(target, None, [target], leads, self.today, "עכו")
        self.assertEqual(first, "טברנה חיפה הופעות 2026")
        self.assertIn(second.removesuffix(" הופעות 2026"), leads)
        self.assertNotEqual(second, show_search_queries(target, None, [target], leads, self.today + dt.timedelta(days=1), "עכו")[1])

    def test_stale_show_recheck_uses_hebrew_aliases_and_show_date(self):
        target = {**self.target, "city_en": "Haifa", "city_he": "חיפה"}
        due = {**self.directory["upcoming_events"][0], "venue": "Test Taverna"}
        _, second, third = show_search_queries(target, due, [target], ["טברנה דליה מגדל"], self.today, "עכו")
        self.assertEqual(second, "טברנה חיפה הופעה יוונית 04/12/2026")
        self.assertEqual(third, "עכו טברנה יוונית מוזיקה חיה הופעות קרובות")

    def test_discovery_rotates_through_haifa_and_existing_directory_cities(self):
        cities = instruction_list(INSTRUCTIONS.read_text(encoding="utf-8"), "Discovery cities")
        records = [{"city_he": "שער העמקים"}]
        cycle = [select_discovery_city(cities, records, self.today + dt.timedelta(days=offset))
                 for offset in range(len(cities) + 1)]
        self.assertIn("חיפה", cycle)
        self.assertIn("שער העמקים", cycle)
        self.assertEqual(len(cycle), len(set(cycle)))

    def test_social_discovery_reuses_city_query_and_supplies_search_snippet(self):
        self.directory.update(schema_version="3.0", upcoming_events=[])
        self.directory["updater_configuration"]["timezone"] = "Asia/Jerusalem"
        public_post = {"host": "instagram.com", "url": "https://www.instagram.com/p/example/",
                       "text": "Test Hall advertises a Greek show."}
        web = {"host": "example.test", "url": "https://example.test/", "text": "Local event guide."}
        empty = {key: [] for key in ("patches", "additions", "performers", "events", "warnings")}

        def social_search(query):
            return [public_post], {"query": query, "results": {"instagram.com": [public_post["url"]]}}

        with TemporaryDirectory() as directory:
            feed = Path(directory) / "feed.json"
            report = Path(directory) / "report.json"
            feed.write_text(json.dumps(self.directory), encoding="utf-8")
            with (
                patch.multiple("update_israel_tavernas", VENUES=feed, REPORT=report),
                patch("update_israel_tavernas.ZoneInfo", return_value=dt.timezone.utc),
                patch("update_israel_tavernas.search_web", return_value=[web]) as search,
                patch("update_israel_tavernas.search_social", side_effect=social_search) as social,
                patch("update_israel_tavernas.request_completion", return_value=empty) as complete,
            ):
                main()
            result = json.loads(report.read_text(encoding="utf-8"))
        query = search.call_args.args[0]
        social.assert_called_once_with(query)
        self.assertIn(result["discoveryCity"], query)
        self.assertIn(public_post["text"], complete.call_args.args[0])
        self.assertEqual(result["socialSearch"]["results"]["instagram.com"], [public_post["url"]])

    def test_addition_requires_corroborated_venue_in_discovery_city_not_branch_city(self):
        row = {
            "venue_name_he": "טברנת בדיקה", "venue_name_en": "Discovery Taverna",
            "city_he": "חיפה", "city_en": "Haifa", "source_post_date": "2026-11-29",
            "schedule_text_he": "מוזיקה יוונית חיה בכל שבת", "schedule_text_en": "Live Greek music every Saturday",
            "recurring_schedule": [{"days": ["Saturday"], "time_label": "20:00", "pattern": "weekly"}],
            "performers": {"booking_model": "table", "display_text_he": "נגנים חיים", "display_text_en": "Live musicians"},
        }
        dated = "29/11/2026: Discovery Taverna in Haifa hosts live Greek musicians every Saturday."
        second = "טברנת בדיקה: מוזיקה יוונית חיה בכל שבת ב-20:00"
        published, _ = self.apply("additions", row, dated, second, discovery_city="עכו")
        self.assertEqual(published, [])
        published, _ = self.apply("additions", row, dated, "Greek musicians play every Saturday at another venue.")
        self.assertEqual(published, [])
        published, _ = self.apply("additions", row, dated, second)
        self.assertEqual(published[0]["kind"], "additions")
        self.assertEqual(self.directory["venues"][-1]["city_he"], "חיפה")

    def test_performer_requires_dated_branch_evidence_and_expires_after_show(self):
        row = {"id": self.target["id"], "performer_name": "Test Singer",
               "event_date_or_explicit_recurring_day": "2026-12-05", "source_post_date": "2026-11-29"}
        lineup = f"{self.target['venue_name_en']}: Test Singer live on 5 בדצמבר 2026."
        published, _ = self.apply("performers", row, lineup, lineup + " Doors open early.")
        self.assertEqual(published, [])
        self.assertFalse(self.target["performers"]["names_published"])
        published, _ = self.apply("performers", row, f"Posted 29/11/2026. {lineup}", lineup)
        self.assertEqual(len(published), 1)
        performers = self.target["performers"]
        expire_listings(self.directory, dt.date(2026, 12, 5))
        self.assertEqual(performers["current_names"][0]["source_url"], "https://source0.example/")
        expire_listings(self.directory, dt.date(2026, 12, 6))
        self.assertEqual(performers["current_names"], [])
        self.assertIn("Test Singer", performers["previously_advertised_names"])
        self.assertFalse(performers["names_published"])

    def test_event_discovery_and_rescheduling_are_separate_from_venues(self):
        row = {"event_name": "Test Greek Show", "date": "2026-12-19", "time": "20:00",
               "venue": "Test Hall", "city": "Haifa", "event_type": "ticketed Greek concert",
               "artists": ["Test Singer"], "source_post_date": "2026-11-28",
               "translations": {"event_name": {"he": "מופע יווני", "el": "Ελληνική παράσταση"},
                                "time": {"he": "20:00", "el": "20:00"}}}
        venue_count = len(self.directory["venues"])
        event_count = len(self.directory["upcoming_events"])
        show = "Test Singer at Test Hall on 2026-12-19, 20:00"
        published, _ = self.apply("events", row, f"Posted 2026-11-28. {show}", f"Greek concert: {show}")
        self.assertEqual(len(published), 1)
        self.assertEqual(len(self.directory["venues"]), venue_count)
        self.assertEqual(len(self.directory["upcoming_events"]), event_count + 1)
        event = self.directory["upcoming_events"][-1]
        self.assertEqual(event["event_name"], row["event_name"])
        self.assertEqual(event["translations"], row["translations"])
        self.assertEqual(published[0]["citations"][0]["quote"], f"Posted 2026-11-28. {show}")
        changed = show.replace("2026-12-19", "2026-12-20")
        published, warnings = self.apply("events", {**row, "date": "2026-12-20"},
                                         f"Posted 2026-11-28. {changed}", f"Greek concert: {changed}")
        self.assertEqual(published, [])
        self.assertIn("possible event date change", warnings[0])

    def test_history_keeps_event_through_30_days(self):
        event = self.directory["upcoming_events"][0]
        date = dt.date.fromisoformat(event["date"])
        expire_listings(self.directory, date)
        self.assertIn(event, self.directory["upcoming_events"])
        expire_listings(self.directory, date + dt.timedelta(days=30))
        self.assertNotIn(event, self.directory["upcoming_events"])
        self.assertIn(event, self.directory["event_history"])
        expire_listings(self.directory, date + dt.timedelta(days=31))
        self.assertNotIn(event, self.directory["event_history"])

    def test_staleness_does_not_inherit_the_latest_feed_write_date(self):
        seed_date = self.directory["generated_at"]
        self.directory["seed_generated_at"] = seed_date
        self.directory["generated_at"] = "2026-12-14T06:00:00+02:00"
        self.target["verification"]["checked_at"] = "2026-11-30"
        stale = stale_listings(self.directory, dt.date(2026, 12, 14))
        self.assertEqual(len(stale["named_event"]), len(self.directory["upcoming_events"]))
        self.assertIn(self.target["id"], stale["recurring_schedule"])
        self.assertEqual(stale["venue_open_status"], [])
        self.assertIn(self.target["id"], stale_listings(self.directory, dt.date(2026, 12, 30))["venue_open_status"])
