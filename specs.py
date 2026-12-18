"""
Spec extraction with provenance.

Every spec carries the exact source string it came from. That provenance is what
makes the fact-check in qc.py possible: a claim is only "supported" if it can be
traced back to a spec that was itself read out of the merchant's own data.
"""
from __future__ import annotations
import re
import html
from dataclasses import dataclass, field, asdict
from typing import Iterable


def plain(markup: str | None) -> str:
    """Shopify body_html -> plain text."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(markup or ""))).strip()


@dataclass(frozen=True)
class Spec:
    name: str          # canonical field, e.g. "capacity_cu_ft"
    value: float
    unit: str          # canonical unit, e.g. "cu ft"
    source: str        # which field it was read from: "title" | "body" | "variant"
    evidence: str      # the exact substring it was read from

    def as_claim(self) -> tuple[float, str]:
        return (self.value, self.unit)


# Canonical units keep "L", "liter" and "litre" from looking like three facts.
_PATTERNS: list[tuple[str, str, str]] = [
    ("size_inch",        r"(\d+(?:\.\d+)?)\s*(?:-\s*)?(?:inch(?:es)?|in\b|\")",        "inch"),
    ("capacity_cu_ft",   r"(\d+(?:\.\d+)?)\s*cu\.?\s*(?:ft|feet)",                      "cu ft"),
    ("capacity_l",       r"(\d+(?:\.\d+)?)\s*(?:L\b|lit(?:er|re)s?)",                   "L"),
    ("capacity_qt",      r"(\d+(?:\.\d+)?)\s*(?:qt\b|quarts?)",                         "qt"),
    ("capacity_bottle",  r"(\d+)\s*[-\s]?bottles?",                                      "bottle"),
    ("ice_output_lb",    r"(\d+(?:\.\d+)?)\s*lbs?\s*(?:/|per\s*)?(?:24\s*h|day)?",       "lb"),
    ("power_w",          r"(\d{2,5})\s*(?:W\b|watts?)",                                  "W"),
    ("cooling_btu",      r"([\d,]{3,7})\s*BTU",                                          "BTU"),
    ("pressure_bar",     r"(\d{1,2})\s*bar\b",                                           "bar"),
    ("temp_f",           r"(\d{2,3})\s*(?:°\s*F|degrees?\s*F|F)\b",                      "F"),
    ("voltage_v",        r"(\d{2,3})\s*V\b",                                             "V"),
    ("noise_db",         r"(\d{2,3})\s*dB",                                              "dB"),
    ("zones",            r"(\d)\s*[-\s]?zones?\b",                                       "zone"),
]

_COMPILED = [(n, re.compile(p, re.I), u) for n, p, u in _PATTERNS]


def extract(text: str, source: str) -> list[Spec]:
    out: list[Spec] = []
    for name, rx, unit in _COMPILED:
        for m in rx.finditer(text or ""):
            raw = m.group(1).replace(",", "")
            try:
                val = float(raw)
            except ValueError:
                continue
            out.append(Spec(name, val, unit, source, m.group(0).strip()))
    return out


def dedupe(specs: Iterable[Spec]) -> list[Spec]:
    """Collapse identical (name, value, unit); prefer a title source over body."""
    rank = {"title": 0, "variant": 1, "body": 2}
    best: dict[tuple[str, float, str], Spec] = {}
    for s in specs:
        key = (s.name, s.value, s.unit)
        if key not in best or rank.get(s.source, 9) < rank.get(best[key].source, 9):
            best[key] = s
    return sorted(best.values(), key=lambda s: (s.name, s.value))


@dataclass
class Product:
    pid: int
    handle: str
    title: str
    vendor: str
    ptype: str
    body: str
    prices: list[float]
    specs: list[Spec] = field(default_factory=list)

    @property
    def conflicts(self) -> list[tuple[Spec, Spec]]:
        """Same spec field, different values, from different sources.

        A 16-inch unit whose body says 24 inch is a real contradiction. Two
        different values read out of the *same* field usually is not, so those
        are left alone.
        """
        out = []
        by_name: dict[str, list[Spec]] = {}
        for s in self.specs:
            by_name.setdefault(s.name, []).append(s)
        for group in by_name.values():
            titles = [s for s in group if s.source == "title"]
            bodies = [s for s in group if s.source == "body"]
            for t in titles:
                for b in bodies:
                    if t.value != b.value:
                        out.append((t, b))
        return out

    def to_dict(self) -> dict:
        d = asdict(self)
        d["specs"] = [asdict(s) for s in self.specs]
        d["conflicts"] = [[asdict(a), asdict(b)] for a, b in self.conflicts]
        return d


def load(records: list[dict]) -> list[Product]:
    products: list[Product] = []
    for r in records:
        body = plain(r.get("body_html"))
        prices = []
        for v in r.get("variants", []):
            try:
                prices.append(float(v.get("price")))
            except (TypeError, ValueError):
                pass
        p = Product(
            pid=r.get("id", 0),
            handle=r.get("handle", ""),
            title=r.get("title", ""),
            vendor=r.get("vendor", ""),
            ptype=r.get("product_type", ""),
            body=body,
            prices=prices,
        )
        p.specs = dedupe(extract(p.title, "title") + extract(body, "body"))
        products.append(p)
    return products
