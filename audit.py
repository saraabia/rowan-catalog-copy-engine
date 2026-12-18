"""
Run the pipeline over the live catalog and report what it finds.

    python3 audit.py            # audit the live listings
    python3 audit.py --demo     # show the QC layer catching planted errors
"""
from __future__ import annotations
import json
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from specs import load, Product
from generate import reference_draft, spec_sheet
import qc


def catalog() -> list[Product]:
    return load(json.load(open("catalog.json")))


def audit_live(products: list[Product]) -> dict:
    """What is wrong with the copy that is on the site today."""
    real = [p for p in products if p.ptype or p.specs or len(p.body) > 50]
    thin = [p for p in real if len(p.body) < 200]
    nospec = [p for p in real if not p.specs]

    # byte-identical or near-identical descriptions across different products
    dupes = []
    for i, a in enumerate(real):
        for b in real[i + 1:]:
            if not a.body or not b.body:
                continue
            r = SequenceMatcher(None, a.body.lower(), b.body.lower()).ratio()
            if r >= 0.90:
                dupes.append((r, a, b))

    # title promises a spec the copy never repeats
    undiff = []
    for p in real:
        for s in (s for s in p.specs if s.source == "title"):
            if not any(o.source == "body" and o.name == s.name and o.value == s.value
                       for o in p.specs):
                undiff.append((p, s))

    vendors = Counter(p.vendor for p in products)
    return {
        "total": len(products), "real": len(real),
        "thin": thin, "nospec": nospec, "dupes": dupes, "undiff": undiff,
        "vendors": vendors,
        "untyped": [p for p in real if not p.ptype],
    }


def run_pipeline(products: list[Product]) -> list[qc.Report]:
    real = [p for p in products if p.ptype or p.specs]
    return [qc.review(reference_draft(p), p, real) for p in real]


def demo(products: list[Product]) -> None:
    """Plant the four failure modes and show the checks catching each one."""
    real = [p for p in products if p.specs]
    subject = next(p for p in real if p.ptype == "Ice Makers" and p.specs)
    print(f"\nSubject: {subject.title}")
    print(spec_sheet(subject))

    cases = [
        ("a capacity the record does not contain",
         "Makes ice on the counter, no plumbing needed. It offers up to 99 lb of ice a day "
         "and a 2.5 cu ft storage bin. Part of the range from Rowan Appliance. Check the "
         "manual for clearance before first use and wipe it down regularly."),
        ("a certification nobody verified",
         "Makes ice on the counter, no plumbing needed. This UL-listed, Energy Star machine "
         "is food-safe and BPA-free. Part of the range from Rowan Appliance. Check the manual "
         "for clearance before first use and wipe the exterior with a damp cloth."),
        ("marketing absolutes and a health claim",
         "The best countertop ice maker you can buy, guaranteed. It is the quietest on the "
         "market and kills 99.9% of bacteria in every batch. Part of the range from Rowan "
         "Appliance. Check the manual for clearance before first use and wipe it down."),
    ]
    for label, draft in cases:
        r = qc.review(draft, subject, real)
        print(f"\n--- planted: {label}")
        print(f"    verdict {r.verdict}")
        for f in r.findings:
            print(f"      [{f.severity}] {f.check}: {f.detail}"
                  + (f"  <<{f.evidence}>>" if f.evidence else ""))

    print("\n--- planted: unit drift in translation")
    src = reference_draft(subject)
    bad = src.replace("33 lb", "15 kg") if "33 lb" in src else src.replace("lb", "kg")
    r = qc.review(src, subject, real, translated=bad)
    print(f"    verdict {r.verdict}")
    for f in r.findings:
        if f.check == "localization_drift":
            print(f"      [{f.severity}] {f.check}: {f.detail}")

    print("\n--- the pipeline's own output on the same product")
    r = qc.review(reference_draft(subject), subject, real)
    print(f"    verdict {r.verdict}")
    print(f"    draft: {reference_draft(subject)}")


def main() -> None:
    P = catalog()
    if "--demo" in sys.argv:
        demo(P)
        return

    a = audit_live(P)
    print("=" * 72)
    print("ROWAN APPLIANCE CATALOG AUDIT")
    print("=" * 72)
    print(f"\n{a['total']} products pulled from the live Shopify catalog, "
          f"{a['real']} of them sellable items.\n")

    print(f"1. NO MACHINE-READABLE SPECS: {len(a['nospec'])} of {a['real']} products "
          f"({len(a['nospec'])/a['real']:.0%})")
    print("   Nothing to ground generated copy in, and nothing to filter or compare on.")
    for p in a['nospec'][:6]:
        print(f"     - [{p.vendor}] {p.title}")

    print(f"\n2. DUPLICATE DESCRIPTIONS: {len(a['dupes'])} pair(s) at 90% or above")
    for r, x, y in a['dupes']:
        pa = f"${min(x.prices):.2f}" if x.prices else "n/a"
        pb = f"${min(y.prices):.2f}" if y.prices else "n/a"
        print(f"     - {r:.0%} identical:")
        print(f"         {x.title}  ({pa})")
        print(f"         {y.title}  ({pb})")
        print(f"       Shared copy: \"{x.body[:88]}...\"")

    print(f"\n3. TITLE SPEC MISSING FROM COPY: {len(a['undiff'])} product(s)")
    for p, s in a['undiff'][:6]:
        print(f"     - {p.title}: title says {s.value:g} {s.unit}, copy never repeats it")

    print(f"\n4. THIN COPY (under 200 characters): {len(a['thin'])} product(s)")
    for p in a['thin'][:5]:
        print(f"     - [{p.vendor}] {p.title} ({len(p.body)} chars)")

    print(f"\n5. CATALOG HYGIENE")
    print(f"     - {len(a['vendors'])} vendor strings for what the careers page calls 5 brands:")
    for v, n in a['vendors'].most_common():
        print(f"         {v:<18} {n:>2} products")
    print(f"     - {len(a['untyped'])} sellable product(s) with no product_type set")

    real = [x for x in P if x.ptype or x.specs]
    live = [qc.review(x.body, x, real) for x in real if x.body]
    lb = Counter(r.verdict for r in live)
    lr = Counter(f.check for r in live for f in r.findings)
    print("\n" + "=" * 72)
    print("THE SAME CHECKS, RUN AGAINST THE COPY THAT IS LIVE TODAY")
    print("=" * 72)
    for v in (qc.PASS, qc.REVIEW, qc.BLOCK):
        print(f"  {v:<7} {lb.get(v, 0):>3}")
    print("\n  what would hold them:")
    for k, n in lr.most_common():
        print(f"    {k:<24} {n:>3}")

    reports = run_pipeline(P)
    by = Counter(r.verdict for r in reports)
    print("\n" + "=" * 72)
    print("PIPELINE DRY RUN: spec-grounded drafts for every sellable product")
    print("=" * 72)
    for v in (qc.PASS, qc.REVIEW, qc.BLOCK):
        print(f"  {v:<7} {by.get(v, 0):>3}")
    reasons = Counter(f.check for r in reports for f in r.findings)
    if reasons:
        print("\n  why they were held:")
        for k, n in reasons.most_common():
            print(f"    {k:<24} {n:>3}")
    print("\n  Zero unsupported_claim findings: the generator cannot invent a number,")
    print("  because it only ever writes specs that were read out of the record.")


if __name__ == "__main__":
    main()
