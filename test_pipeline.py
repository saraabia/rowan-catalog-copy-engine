"""
Tests for the grounding and QC layer.

Run: python3 -m unittest test_pipeline -v
"""
import json
import unittest

from specs import load, extract, dedupe, Spec, Product
import qc
from generate import reference_draft, build_prompt, spec_sheet


def product(title="Test 2.5 Cu.Ft Mini Fridge", body="A 2.5 cu ft fridge rated at 85 W.",
            vendor="Antarctic Star", ptype="Mini Fridge", handle="t"):
    p = Product(pid=1, handle=handle, title=title, vendor=vendor, ptype=ptype,
                body=body, prices=[99.0])
    p.specs = dedupe(extract(title, "title") + extract(body, "body"))
    return p


class TestExtraction(unittest.TestCase):
    def test_reads_units_and_values(self):
        s = {(x.name, x.value, x.unit) for x in extract("2.5 cu ft, 85 W, 20 bar", "body")}
        self.assertIn(("capacity_cu_ft", 2.5, "cu ft"), s)
        self.assertIn(("power_w", 85.0, "W"), s)
        self.assertIn(("pressure_bar", 20.0, "bar"), s)

    def test_canonicalises_litres(self):
        for text in ("3L tank", "3 liter tank", "3 litres"):
            vals = [x for x in extract(text, "body") if x.name == "capacity_l"]
            self.assertEqual(vals[0].unit, "L", text)

    def test_strips_thousands_separator(self):
        v = [x for x in extract("12,000 BTU", "body") if x.name == "cooling_btu"]
        self.assertEqual(v[0].value, 12000.0)

    def test_keeps_provenance(self):
        p = product()
        self.assertTrue(all(s.evidence for s in p.specs))
        self.assertTrue(any(s.source == "title" for s in p.specs))

    def test_title_prefered_over_body_on_dedupe(self):
        merged = dedupe([Spec("power_w", 85, "W", "body", "85 W"),
                         Spec("power_w", 85, "W", "title", "85 W")])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].source, "title")

    def test_conflict_detected_across_sources(self):
        p = product(title="16-inch Fireplace", body="This 24 inch unit is portable.")
        self.assertTrue(p.conflicts)

    def test_no_false_conflict_when_sources_agree(self):
        p = product(title="44 lb/day Ice Maker", body="Makes 44 lb of ice a day.")
        self.assertFalse(p.conflicts)


class TestFactCheck(unittest.TestCase):
    def setUp(self):
        self.p = product()
        self.catalog = [self.p]

    def test_blocks_a_number_not_in_the_record(self):
        r = qc.review("A roomy 9.9 cu ft fridge for any kitchen, built to last and easy "
                      "to clean, with plenty of space for a week of food and drinks.",
                      self.p, self.catalog)
        self.assertEqual(r.verdict, qc.BLOCK)
        self.assertTrue(any(f.check == "unsupported_claim" for f in r.findings))

    def test_allows_a_number_that_is_in_the_record(self):
        findings = qc.check_numeric_claims("Offers 2.5 cu ft of space and 85 W.", self.p)
        self.assertEqual(findings, [])

    def test_rounding_is_not_support(self):
        """2.5 in the record does not licence '3 cu ft' in the copy."""
        f = qc.check_numeric_claims("Nearly 3 cu ft of space.", self.p)
        self.assertTrue(any(x.check == "unsupported_claim" for x in f))

    def test_blocks_certification_claims(self):
        for claim in ("UL-listed", "Energy Star", "ETL", "BPA-free", "NSF"):
            f = qc.check_language(f"This {claim} unit is great.")
            self.assertTrue(any(x.check == "regulated_claim" for x in f), claim)

    def test_blocks_health_claims(self):
        f = qc.check_language("It kills 99.9% of bacteria.")
        self.assertTrue(any(x.check == "health_claim" and x.severity == qc.BLOCK for x in f))

    def test_absolutes_are_review_not_block(self):
        f = qc.check_language("The best fridge you can buy.")
        self.assertTrue(any(x.check == "absolute_claim" and x.severity == qc.REVIEW for x in f))

    def test_duplicate_copy_blocks(self):
        twin = product(title="Other Fridge", body="A 2.5 cu ft fridge rated at 85 W.", handle="other")
        f = qc.check_duplication("A 2.5 cu ft fridge rated at 85 W.", self.p, [self.p, twin])
        self.assertTrue(any(x.check == "duplicate_copy" for x in f))

    def test_missing_title_spec_is_flagged(self):
        f = qc.check_differentiation("A compact fridge with no numbers at all.", self.p)
        self.assertTrue(any(x.check == "missing_differentiator" for x in f))

    def test_localization_drift_blocks_unit_conversion(self):
        f = qc.check_localization("Holds 2.5 cu ft.", "Contient 70 L.")
        self.assertTrue(any(x.check == "localization_drift" for x in f))

    def test_localization_passes_when_numbers_survive(self):
        self.assertEqual(qc.check_localization("Holds 2.5 cu ft.", "Contient 2.5 cu ft."), [])


class TestGenerator(unittest.TestCase):
    def test_reference_draft_never_fails_its_own_fact_check(self):
        """The property that matters: the generator cannot invent a number."""
        with open("catalog.json") as fh:
            cat = load(json.load(fh))
        real = [p for p in cat if p.ptype or p.specs]
        bad = []
        for p in real:
            r = qc.review(reference_draft(p), p, real)
            bad += [f for f in r.findings if f.check == "unsupported_claim"]
        self.assertEqual(bad, [], f"generator invented {len(bad)} claim(s)")

    def test_prompt_carries_the_spec_sheet_and_the_rules(self):
        msgs = build_prompt(product())
        self.assertIn("ONLY facts from the SPEC SHEET", msgs[0]["content"])
        self.assertIn("2.5 cu ft", msgs[1]["content"])

    def test_prompt_warns_when_record_has_no_specs(self):
        p = product(title="Mystery Box", body="It is nice.")
        self.assertIn("NONE on file", spec_sheet(p))

    def test_locale_prompt_pins_the_numerals(self):
        msgs = build_prompt(product(), locale="fr")
        self.assertIn("Do not convert units", msgs[1]["content"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
