import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

from run import ROOT, run
from triage import check_draft, mask, triage


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "data/client-inbox.json").read_text(encoding="utf-8"))
        self.rows = {r["id"]: r for r in triage(self.data)}

    def test_inbox(self):
        drafts = "m05 m09 m10 m12 m14 m17 m19 m22 m24".split()
        self.assertEqual(list(self.rows), [m["id"] for m in self.data["inbox"]])
        for key, row in self.rows.items():
            lane = "draft" if key in drafts else "not_support" if key in ("m06", "m16") else "person"
            self.assertEqual(row["lane"], lane, key)
            self.assertTrue(row["reason"] and row["next_step"])
            self.assertEqual(bool(row["draft"]), lane == "draft" and key != "m12", key)
            if row["draft"] and key not in ("m10", "m14"):
                record = next(t for t in self.data["open_tickets_export"]["tickets"] if t["ticket"] == row["ticket"])
                day = date.fromisoformat(record["visit_date"])
                self.assertIn(day.strftime("%A, %d %b %Y"), row["draft"])
                self.assertIn(record["slot"], row["draft"])

    def test_ticket_or_order_prevents_not_support(self):
        for body in ("Is the partnership warranty valid? SR-40087 not cooling",
                     "payment reminder came to me as customer SR-40087, invoice overdue",
                     "Partnership warranty for KH-77821",
                     "Invoice overdue for KH-77960"):
            self.data["inbox"] = [dict(self.data["inbox"][0], subject="", body=body)]
            self.assertEqual(triage(self.data)[0]["lane"], "person", body)

    def test_hinglish_safety(self):
        for body in ("AC se dhuan nikal raha hai", "current lag raha hai",
                     "aag lag gayi", "jalne ki smell"):
            self.data["inbox"] = [dict(self.data["inbox"][0], subject="", body=body)]
            row = triage(self.data)[0]
            self.assertEqual((row["lane"], row["priority"], row["reason"]),
                             ("person", "urgent", "Possible safety hazard."), body)

    def test_drafts(self):
        self.assertEqual(self.rows["m05"]["draft"],
                         "Hello,\n\nYour service visit for ticket SR-40087 (Split AC) is scheduled for "
                         "Saturday, 12 Dec 2026, 14:00-17:00.\n\nKelvin Home Appliances support")
        self.assertIn("Hello,\n\nWe’re waiting for a part for ticket SR-40102 (Chimney).", self.rows["m10"]["draft"])
        self.assertIn("Namaste,\n\nAapki service visit ticket SR-40133 (Microwave)", self.rows["m24"]["draft"])
        wrong = self.rows["m14"]["draft"]
        self.assertTrue(wrong.startswith("Hello,\n\n"))
        self.assertIn('"SR-" followed by five digits', wrong)
        self.assertNotRegex(wrong, r"\d")
        with self.assertRaises(ValueError):
            check_draft(wrong + " Split AC", None)

    def test_sensitive_numbers(self):
        msg = self.data["inbox"][4]
        self.data["inbox"] = [msg]
        for sep in ("", " ", "-", "."):
            msg["body"] = "SR-40087 " + sep.join(("4521", "8890", "1234"))
            row = triage(self.data)[0]
            self.assertEqual(row["body"], "SR-40087 [ID removed]")
            self.assertEqual((row["lane"], row["priority"]), ("person", "high"))
            for prefix in ("", "+91", "91", "0"):
                number = sep.join(filter(None, (prefix, "90000", "11223")))
                self.assertEqual(mask("SR-40087 " + number + " SR40102"),
                                 "SR-40087 [phone removed] SR40102", number)
        self.assertIn("The phone number is in the original email (m03).", self.rows["m03"]["next_step"])

    def test_cancellation(self):
        msg = self.data["inbox"][12]
        self.data["inbox"] = [msg]
        for day, priority in [(10, "normal"), (11, "high"), (12, "high"), (13, "normal")]:
            msg["received"] = f"2026-12-{day}T11:40:00+05:30"
            row = triage(self.data)[0]
            self.assertEqual((row["lane"], row["priority"]), ("person", priority))

    def test_escalations(self):
        for key in ("m03", "m08", "m11", "m20"):
            self.assertIsNone(self.rows[key]["draft"])
            self.assertEqual(self.rows[key]["priority"], "high" if key == "m08" else "urgent")
        self.assertIn("closed", self.rows["m03"]["reason"])
        for key in ("m01", "m07", "m15"):
            row = self.rows[key]
            self.assertEqual((row["case_id"], row["lane"], row["priority"]), ("m15", "person", "urgent"))
            self.assertEqual(row["handled_with"], None if key == "m15" else "m15")
        self.assertEqual(self.rows["m12"]["handled_with"], "m22")
        self.assertTrue(self.rows["m22"]["draft"].startswith("Hello,\n\nSorry for the wait."))

    def test_unseen(self):
        msg = self.data["inbox"][4]
        self.data["inbox"] = [msg]
        for body, lane, priority in [
            ("SR40087 status please", "draft", "normal"),
            ("SR40087 status please, it is sparking", "person", "urgent"),
            ("SR-40087 can you explain this?", "person", "normal"),
            ("SR-40087 status please, also change my address", "person", "normal"),
            ("SR-40087 and SR-40102 status please", "person", "normal"),
            ("SR-40087 123456789012", "person", "high"),
        ]:
            msg["body"] = body
            row = triage(self.data)[0]
            self.assertEqual((row["lane"], row["priority"]), (lane, priority), body)
        msg["body"] = "SR40087 status please"
        msg["received"] = "2026-12-13T00:01:00+05:30"
        self.assertIn("passed", triage(self.data)[0]["reason"])

    def test_earlier_risk_blocks_case_even_out_of_order(self):
        self.data["inbox"].reverse()
        next(m for m in self.data["inbox"] if m["id"] == "m12")["body"] += " Smoke!"
        case = [r for r in triage(self.data) if r["case_id"] == "m22"]
        self.assertEqual(len(case), 2)
        for row in case:
            self.assertEqual((row["lane"], row["priority"], row["draft"]), ("person", "urgent", None))

    def test_guard(self):
        row = self.rows["m05"]
        for fact, replacement in [("SR-40087", "SR-40102"), ("Split AC", "Chimney"),
                                  ("12 Dec", "19 Dec"), ("14:00", "15:00")]:
            with self.assertRaises(ValueError):
                check_draft(row["draft"].replace(fact, replacement), row["record"])
        for wrong in ("2026-12-10", "Friday, 11 Dec 2026", "15:00-17:00"):
            with self.assertRaises(ValueError):
                check_draft(row["draft"] + " " + wrong, row["record"])

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            out = Path(folder)
            source = out / "in.json"
            self.data["inbox"][0]["subject"] += "</script><script>bad() 123456789012"
            self.data["inbox"][0]["body"] += " SR-40112 98765 43210"
            source.write_text(json.dumps(self.data), encoding="utf-8")
            run(source, out)
            page = (out / "queue.html").read_text(encoding="utf-8")
            payload = (out / "results.json").read_text(encoding="utf-8")
            self.assertNotIn("</script><script>bad()", page)
            self.assertIn(payload.strip().replace("<", r"\u003c"), page)
            for output in (page, payload):
                self.assertNotRegex(re.sub(r"\D", "", output), r"9000011223|452188901234|123456789012|98765|43210")
