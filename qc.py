"""
Quality control for generated copy.

The job this does: an LLM writing product copy will, sooner or later, assert a
capacity, a wattage or a certification that is not true of the product. For an
appliance that is a returns problem and a compliance problem, not a typo.

So nothing here trusts the model. Every numeric claim in a draft is matched back
against a Spec extracted from the merchant's own record. Anything that cannot be
traced is unsupported, and unsupported claims block the draft rather than
warning about it.

Severity:
    BLOCK   do not publish, no human can wave it through in bulk
    REVIEW  a person decides
    PASS    publishable
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from specs import Product, Spec, extract

BLOCK, REVIEW, PASS = "BLOCK", "REVIEW", "PASS"
_RANK = {PASS: 0, REVIEW: 1, BLOCK: 2}


@dataclass
class Finding:
    check: str
    severity: str
    detail: str
    evidence: str = ""


# Claims that need a certificate behind them, not a language model.
_REGULATED = re.compile(
    r"\b(UL[- ]?listed|ETL|Energy\s*Star|FDA[- ]approved|CE[- ]certified|CARB|"
    r"NSF|medical[- ]grade|hospital[- ]grade|BPA[- ]free|food[- ]safe)\b", re.I)

# Absolutes that invite a challenge and that no spec can support.
_ABSOLUTE = re.compile(
    r"\b(best|#1|number one|world'?s\s+\w+est|guaranteed|never\s+fails?|"
    r"100%\s+\w+|unbreakable|lifetime\s+warranty|fastest|quietest|most\s+\w+)\b", re.I)

# Health and efficacy language an appliance listing should not carry.
# No trailing \b here: these end in "%" or a digit, and \b after a non-word
# character silently never matches. That bug cost an afternoon.
_HEALTH = re.compile(
    r"(cures?|treats?|prevents?\s+(?:illness|disease)|kills?\s+\d{2}(?:\.\d+)?\s*%|"
    r"sterili[sz]es?|hypoallergenic|antibacterial|antimicrobial|"
    r"(?:removes?|eliminates?|kills?)\s+(?:\d+(?:\.\d+)?\s*%\s+of\s+)?bacteria)", re.I)


def _supported(value: float, unit: str, specs: list[Spec]) -> bool:
    for s in specs:
        if s.unit.lower() != unit.lower():
            continue
        # tolerate float noise only, never rounding of a different number
        if abs(s.value - value) < 1e-9:
            return True
    return False


def check_numeric_claims(draft: str, product: Product) -> list[Finding]:
    """Every number+unit in the draft must trace to a spec."""
    out: list[Finding] = []
    for claim in extract(draft, "draft"):
        if not _supported(claim.value, claim.unit, product.specs):
            out.append(Finding(
                "unsupported_claim", BLOCK,
                f"Draft asserts {claim.value:g} {claim.unit}, which is not in the product record.",
                claim.evidence))
    return out


def check_language(draft: str) -> list[Finding]:
    out: list[Finding] = []
    for rx, name, sev, why in (
        (_REGULATED, "regulated_claim", BLOCK,
         "Certification claim needs a certificate on file, not model output."),
        (_HEALTH, "health_claim", BLOCK,
         "Health or efficacy claim on an appliance listing."),
        (_ABSOLUTE, "absolute_claim", REVIEW,
         "Unprovable absolute. Legal usually wants these cut."),
    ):
        for m in rx.finditer(draft):
            out.append(Finding(name, sev, why, m.group(0)))
    return out


def check_duplication(draft: str, product: Product, catalog: list[Product],
                      threshold: float = 0.90) -> list[Finding]:
    """Near-identical copy on two different products.

    This is the defect already present in the live catalog: a 16-inch and a
    24-inch unit, $70 apart, shipping byte-identical descriptions.
    """
    out: list[Finding] = []
    norm = re.sub(r"\s+", " ", draft.lower()).strip()
    for other in catalog:
        if other.handle == product.handle or not other.body:
            continue
        ratio = SequenceMatcher(None, norm, re.sub(r"\s+", " ", other.body.lower())).ratio()
        if ratio >= threshold:
            out.append(Finding(
                "duplicate_copy", BLOCK,
                f"{ratio:.0%} identical to live copy on '{other.title}'. "
                "Two products cannot share one description.",
                other.handle))
    return out


def check_differentiation(draft: str, product: Product) -> list[Finding]:
    """If the title carries the differentiating spec, the copy must repeat it."""
    out: list[Finding] = []
    title_specs = [s for s in product.specs if s.source == "title"]
    for s in title_specs:
        if not _supported(s.value, s.unit, extract(draft, "draft")):
            out.append(Finding(
                "missing_differentiator", REVIEW,
                f"Title says {s.value:g} {s.unit} but the copy never mentions it. "
                "On a sized product line this is what the customer is choosing between.",
                s.evidence))
    return out


def check_shape(draft: str, lo: int = 180, hi: int = 900) -> list[Finding]:
    n = len(draft)
    if n < lo:
        return [Finding("too_short", REVIEW, f"{n} characters; thin for a product page.", "")]
    if n > hi:
        return [Finding("too_long", REVIEW, f"{n} characters; over the house limit.", "")]
    return []


def check_localization(source: str, translated: str) -> list[Finding]:
    """Numbers must survive translation untouched.

    Models quietly convert units, drop a decimal, or localize a separator. A
    2.5 cu ft fridge becoming 2,5 or 70 L is a wrong listing in that market.
    """
    grab = lambda t: sorted((c.value, c.unit) for c in extract(t, "x"))
    a, b = grab(source), grab(translated)
    if a != b:
        return [Finding(
            "localization_drift", BLOCK,
            f"Specs changed in translation. Source {a} became {b}.", "")]
    return []


@dataclass
class Report:
    product: str
    draft: str
    findings: list[Finding]

    @property
    def verdict(self) -> str:
        return max((f.severity for f in self.findings), key=lambda s: _RANK[s], default=PASS)

    @property
    def publishable(self) -> bool:
        return self.verdict == PASS


def review(draft: str, product: Product, catalog: list[Product],
           translated: str | None = None) -> Report:
    f = (check_numeric_claims(draft, product)
         + check_language(draft)
         + check_duplication(draft, product, catalog)
         + check_differentiation(draft, product)
         + check_shape(draft))
    if translated is not None:
        f += check_localization(draft, translated)
    return Report(product.title, draft, f)
