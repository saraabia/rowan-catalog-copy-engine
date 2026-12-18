"""
Copy generation.

Two things live here:

1. `build_prompt` — the production path. It hands the model a spec sheet and
   forbids any fact that is not on it. Grounding the prompt is the first line of
   defence; qc.py is the second, because prompts are asked nicely and checks are
   not. Works against any chat completions API (OpenAI, Claude, Gemini, DeepSeek).

2. `reference_draft` — a deterministic generator built from the same spec sheet.
   It lets the pipeline, the tests and the QC layer run end to end with no API
   key and no network, and it gives the checks a known-good baseline to be
   measured against.
"""
from __future__ import annotations
import os
from specs import Product, Spec

SYSTEM = """You write product copy for Rowan Appliance.

Rules, in order of importance:
1. Use ONLY facts from the SPEC SHEET below. If a number is not on the sheet, it
   does not go in the copy. Do not infer, round, convert units, or fill a gap
   with something plausible.
2. Never claim a certification, standard or approval (UL, ETL, Energy Star, FDA,
   CE, NSF). Those come from a compliance record, not from you.
3. No health or efficacy claims. No absolutes: best, quietest, 100%, guaranteed.
4. If the title contains a size or capacity, the copy must state it. On a sized
   product line that figure is the entire purchase decision.
5. 180 to 900 characters. Plain declarative sentences. No em dashes.

Return the description only. No preamble, no headings, no markdown."""

_LABEL = {
    "size_inch": "Size", "capacity_cu_ft": "Capacity", "capacity_l": "Capacity",
    "capacity_qt": "Capacity", "capacity_bottle": "Bottle capacity",
    "ice_output_lb": "Ice output", "power_w": "Power", "cooling_btu": "Cooling",
    "pressure_bar": "Pump pressure", "temp_f": "Temperature", "voltage_v": "Voltage",
    "noise_db": "Noise", "zones": "Zones",
}


def spec_sheet(product: Product) -> str:
    lines = [f"Product: {product.title}",
             f"Brand:   {product.vendor}",
             f"Type:    {product.ptype or 'unspecified'}"]
    if product.prices:
        lines.append(f"Price:   ${min(product.prices):.2f}")
    if product.specs:
        lines.append("Verified specs (the only numbers you may use):")
        for s in product.specs:
            label = _LABEL.get(s.name, s.name)
            lines.append(f"  - {label}: {s.value:g} {s.unit}   [read from {s.source}: \"{s.evidence}\"]")
    else:
        lines.append("Verified specs: NONE on file. Write no numbers at all.")
    if product.conflicts:
        lines.append("WARNING: the record contradicts itself. Do not guess which is right:")
        for a, b in product.conflicts:
            lines.append(f"  - {a.name}: title says {a.value:g} {a.unit}, body says {b.value:g} {b.unit}")
    return "\n".join(lines)


def build_prompt(product: Product, locale: str = "en") -> list[dict]:
    ask = f"Write the product description.\n\n{spec_sheet(product)}"
    if locale != "en":
        ask += (f"\n\nWrite it in {locale}. Keep every numeral and unit exactly as "
                f"written above. Do not convert units or change decimal separators.")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": ask}]


def call_model(product: Product, locale: str = "en", model: str = "claude-sonnet-4-5") -> str:
    """Production path. Needs ANTHROPIC_API_KEY (or swap the client)."""
    import anthropic  # imported lazily so the package runs without it
    msgs = build_prompt(product, locale)
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    resp = client.messages.create(
        model=model, max_tokens=600,
        system=msgs[0]["content"], messages=[msgs[1]])
    return resp.content[0].text.strip()


_OPENER = {
    "Refrigerators": "Keeps food cold without taking over the room.",
    "Mini Fridge": "Small enough for a desk, a dorm or an office.",
    "Ice Makers": "Makes ice on the counter, no plumbing needed.",
    "Espresso Machines": "Pulls espresso at home.",
    "Coffee Makers": "Brews a cup without the wait.",
    "Electric Fireplaces": "Adds the look of a fire and real heat, with no venting.",
    "Outdoor Grills": "Built for cooking outside.",
    "Air Conditioners": "Cools a room without a permanent install.",
    "Humidifier": "Puts moisture back into dry air.",
    "Freezer": "Extra frozen storage that fits where you have room.",
}


def _phrase(s: Spec) -> str:
    v = f"{s.value:g}"
    return {
        "size_inch": f"{v} inches across",
        "capacity_cu_ft": f"{v} cu ft of space",
        "capacity_l": f"{v} L of capacity",
        "capacity_qt": f"{v} qt capacity",
        "capacity_bottle": f"room for {v} bottles",
        "ice_output_lb": f"up to {v} lb of ice a day",
        "power_w": f"{v} W",
        "cooling_btu": f"{v:} BTU of cooling",
        "pressure_bar": f"a {v} bar pump",
        "temp_f": f"down to {v} F",
        "voltage_v": f"runs on {v} V",
        "noise_db": f"{v} dB",
        "zones": f"{v} separate zones",
    }.get(s.name, f"{v} {s.unit}")


def reference_draft(product: Product) -> str:
    """Deterministic, spec-grounded draft. Never invents a number."""
    out = [_OPENER.get(product.ptype, f"{product.vendor} built this for everyday use.")]
    if product.specs:
        facts = [_phrase(s) for s in product.specs[:3]]
        if len(facts) == 1:
            out.append(f"It offers {facts[0]}.")
        else:
            out.append(f"It offers {', '.join(facts[:-1])} and {facts[-1]}.")
    out.append(f"Part of the {product.vendor} range from Rowan Appliance.")
    out.append("Wipe the exterior with a damp cloth to keep it looking new, and check the "
               "manual for clearance and placement before first use.")
    return " ".join(out)
