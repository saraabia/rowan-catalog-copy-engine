# Rowan catalog copy engine

A spec-grounded product copy pipeline with an automated fact-check, built and run
against Rowan Appliance's live Shopify catalog.

**[Open the interactive audit →](https://saraabia.github.io/rowan-catalog-copy-engine/)**

All 47 products were pulled from the public catalog on 18 December 2026. Every number
and description below is from the real listings.

---

## Why this exists

An LLM writing appliance copy will eventually assert a capacity, a wattage or a
certification that is not true of the product. For a fridge that is a returns problem
and a compliance problem, not a typo.

So nothing here trusts the model. Specs are extracted from the merchant's own record
with the exact source substring attached, the prompt is given only those specs, and
then every numeric claim in the draft is matched back against them. Anything that
cannot be traced is unsupported, and unsupported claims **block** the draft rather
than warning about it.

Grounding the prompt is the first line of defence. It is not enough on its own,
because a prompt is a request and a check is not.

---

## What the audit found

45 sellable products, after excluding two warranty SKUs.

| | |
|---|---|
| Products with no machine-readable spec in their copy | **8** |
| Title states a spec the description never repeats | **14** |
| Near-duplicate description pairs (≥90%) | **2** |
| Vendor strings for what the careers page calls five brands | **7** |

### The clearest defect

Two R.W.FLAME electric stove fireplaces, $70 apart, ship **byte-identical**
descriptions. Size is the only thing separating them, and the copy never states a
size. It calls both of them compact.

```
R.W.FLAME 16-inch Electric Stove Fireplace   $149.99
R.W.FLAME 24-inch Electric Stove Fireplace   $219.99

Both: "Inspired by Baroque architecture, it features a realistic 3D flame effect,
compact portability, and efficient heating. The durable steel construction ensures
lasting performance while adding warmth and elegance to any space."
```

A second pair, two ZAFRO air conditioners $190 apart, is 96% identical.

### Running the same checks on the copy that is live today

| | Live copy | Pipeline output |
|---|---|---|
| Pass | 33 | **45** |
| Needs a human | 4 | 0 |
| Blocked | 8 | 0 |

The eight blocks are four duplicate-description findings and four claims that need a
certificate behind them: `BPA-free` on two ZAFRO humidifiers, `ETL` on an R.W.FLAME
heater. Those may well be accurate. The point is that nothing in the record proves
it, so a model should never be the thing that asserts them.

---

## The checks

| Check | Severity | What it is for |
|---|---|---|
| `unsupported_claim` | BLOCK | Every number and unit must trace to a spec read out of the record. 2.5 cu ft does not licence "nearly 3 cu ft". Rounding is not support. |
| `regulated_claim` | BLOCK | UL, ETL, Energy Star, FDA, CE, NSF, BPA-free. These come from a compliance record. |
| `health_claim` | BLOCK | Kills 99.9% of bacteria, hypoallergenic, sterilises. A regulatory problem, not a style one. |
| `duplicate_copy` | BLOCK | ≥90% similar to another product's live description. |
| `localization_drift` | BLOCK | Specs must survive translation untouched. 2.5 cu ft becoming 70 L is a wrong listing in that market. |
| `missing_differentiator` | REVIEW | Title states a size the copy never repeats. On a sized line that figure is the whole purchase decision. |
| `absolute_claim` | REVIEW | Best, quietest, guaranteed, 100%. |
| `too_short` / `too_long` | REVIEW | Outside the 180–900 character house range. |

---

## Running it

Standard library only. No dependencies, no API key, no network.

```bash
python3 audit.py              # audit the live catalog and dry-run the pipeline
python3 audit.py --demo       # plant each failure mode and watch the checks catch it
python3 -m unittest test_pipeline -v   # 21 tests
```

`--demo` output, abbreviated:

```
--- planted: a capacity the record does not contain
    verdict BLOCK
      [BLOCK] unsupported_claim: Draft asserts 99 lb, which is not in the product record.  <<99 lb>>

--- planted: a certification nobody verified
    verdict BLOCK
      [BLOCK] regulated_claim: Certification claim needs a certificate on file, not model output.  <<UL-listed>>

--- planted: unit drift in translation
    verdict BLOCK
      [BLOCK] localization_drift: Specs changed in translation.

--- the pipeline's own output on the same product
    verdict PASS
```

---

## Layout

```
specs.py           spec extraction with provenance; every Spec keeps the substring it came from
generate.py        grounded prompt builder + a deterministic reference generator
qc.py              the eight checks, returning PASS / REVIEW / BLOCK with evidence attached
audit.py           runs it over the live catalog; --demo plants failures
test_pipeline.py   21 tests
catalog.json       the live catalog as pulled, so results are reproducible
```

`generate.build_prompt` targets any chat completions API (OpenAI, Claude, Gemini,
DeepSeek). `generate.call_model` is the production path. The reference generator runs
the same path with no key so the pipeline and its tests work in CI, and so the checks
have a known-good baseline to be measured against.

The test that matters is `test_reference_draft_never_fails_its_own_fact_check`: it
asserts across all 45 live products that the generator cannot invent a number.

---

## What this is not

Built on the public catalog only. It has no access to real spec sheets, compliance
records or PIM data, so the eight products with no readable spec can only be fixed
from inside.

The reference generator is a baseline, not the writer. A real deployment calls a
model through the same grounded prompt and the same checks.

The duplicate and certification findings are mechanical results, not legal advice.
`BPA-free` and `ETL` may be entirely accurate; the point is only that the record does
not show it.

---

Built by Sara Abia · [saraabia.com](https://saraabia.com)
# Rowan catalog copy engine

A spec-grounded product copy pipeline with an automated fact-check, built and run
against Rowan Appliance's live Shopify catalog.

**[Open the interactive audit →](https://saraabia.github.io/rowan-catalog-copy-engine/)**

All 47 products were pulled from the public catalog on 18 December 2026. Every number
and description below is from the real listings.

---

## Why this exists

An LLM writing appliance copy will eventually assert a capacity, a wattage or a
certification that is not true of the product. For a fridge that is a returns problem
and a compliance problem, not a typo.

So nothing here trusts the model. Specs are extracted from the merchant's own record
with the exact source substring attached, the prompt is given only those specs, and
then every numeric claim in the draft is matched back against them. Anything that
cannot be traced is unsupported, and unsupported claims **block** the draft rather
than warning about it.

Grounding the prompt is the first line of defence. It is not enough on its own,
because a prompt is a request and a check is not.

---

## What the audit found

45 sellable products, after excluding two warranty SKUs.

| | |
|---|---|
| Products with no machine-readable spec in their copy | **8** |
| Title states a spec the description never repeats | **14** |
| Near-duplicate description pairs (≥90%) | **2** |
| Vendor strings for what the careers page calls five brands | **7** |

### The clearest defect

Two R.W.FLAME electric stove fireplaces, $70 apart, ship **byte-identical**
descriptions. Size is the only thing separating them, and the copy never states a
size. It calls both of them compact.

```
R.W.FLAME 16-inch Electric Stove Fireplace   $149.99
R.W.FLAME 24-inch Electric Stove Fireplace   $219.99

Both: "Inspired by Baroque architecture, it features a realistic 3D flame effect,
compact portability, and efficient heating. The durable steel construction ensures
lasting performance while adding warmth and elegance to any space."
```

A second pair, two ZAFRO air conditioners $190 apart, is 96% identical.

### Running the same checks on the copy that is live today

| | Live copy | Pipeline output |
|---|---|---|
| Pass | 33 | **45** |
| Needs a human | 4 | 0 |
| Blocked | 8 | 0 |

The eight blocks are four duplicate-description findings and four claims that need a
certificate behind them: `BPA-free` on two ZAFRO humidifiers, `ETL` on an R.W.FLAME
heater. Those may well be accurate. The point is that nothing in the record proves
it, so a model should never be the thing that asserts them.

---

## The checks

| Check | Severity | What it is for |
|---|---|---|
| `unsupported_claim` | BLOCK | Every number and unit must trace to a spec read out of the record. 2.5 cu ft does not licence "nearly 3 cu ft". Rounding is not support. |
| `regulated_claim` | BLOCK | UL, ETL, Energy Star, FDA, CE, NSF, BPA-free. These come from a compliance record. |
| `health_claim` | BLOCK | Kills 99.9% of bacteria, hypoallergenic, sterilises. A regulatory problem, not a style one. |
| `duplicate_copy` | BLOCK | ≥90% similar to another product's live description. |
| `localization_drift` | BLOCK | Specs must survive translation untouched. 2.5 cu ft becoming 70 L is a wrong listing in that market. |
| `missing_differentiator` | REVIEW | Title states a size the copy never repeats. On a sized line that figure is the whole purchase decision. |
| `absolute_claim` | REVIEW | Best, quietest, guaranteed, 100%. |
| `too_short` / `too_long` | REVIEW | Outside the 180–900 character house range. |

---

## Running it

Standard library only. No dependencies, no API key, no network.

```bash
python3 audit.py              # audit the live catalog and dry-run the pipeline
python3 audit.py --demo       # plant each failure mode and watch the checks catch it
python3 -m unittest test_pipeline -v   # 21 tests
```

`--demo` output, abbreviated:

```
--- planted: a capacity the record does not contain
    verdict BLOCK
      [BLOCK] unsupported_claim: Draft asserts 99 lb, which is not in the product record.  <<99 lb>>

--- planted: a certification nobody verified
    verdict BLOCK
      [BLOCK] regulated_claim: Certification claim needs a certificate on file, not model output.  <<UL-listed>>

--- planted: unit drift in translation
    verdict BLOCK
      [BLOCK] localization_drift: Specs changed in translation.

--- the pipeline's own output on the same product
    verdict PASS
```

---

## Layout

```
specs.py           spec extraction with provenance; every Spec keeps the substring it came from
generate.py        grounded prompt builder + a deterministic reference generator
qc.py              the eight checks, returning PASS / REVIEW / BLOCK with evidence attached
audit.py           runs it over the live catalog; --demo plants failures
test_pipeline.py   21 tests
catalog.json       the live catalog as pulled, so results are reproducible
```

`generate.build_prompt` targets any chat completions API (OpenAI, Claude, Gemini,
DeepSeek). `generate.call_model` is the production path. The reference generator runs
the same path with no key so the pipeline and its tests work in CI, and so the checks
have a known-good baseline to be measured against.

The test that matters is `test_reference_draft_never_fails_its_own_fact_check`: it
asserts across all 45 live products that the generator cannot invent a number.

---

## What this is not

Built on the public catalog only. It has no access to real spec sheets, compliance
records or PIM data, so the eight products with no readable spec can only be fixed
from inside.

The reference generator is a baseline, not the writer. A real deployment calls a
model through the same grounded prompt and the same checks.

The duplicate and certification findings are mechanical results, not legal advice.
`BPA-free` and `ETL` may be entirely accurate; the point is only that the record does
not show it.

---

Built by Sara Abia · [saraabia.com](https://saraabia.com)
# Rowan catalog copy engine

A spec-grounded product copy pipeline with an automated fact-check, built and run
against Rowan Appliance's live Shopify catalog.

**[Open the interactive audit →](https://claude.ai/artifact/BmDctJipf2duzZSjc5q8Jj)**

All 47 products were pulled from the public catalog on 18 December 2026. Every number
and description below is from the real listings.

---

## Why this exists

An LLM writing appliance copy will eventually assert a capacity, a wattage or a
certification that is not true of the product. For a fridge that is a returns problem
and a compliance problem, not a typo.

So nothing here trusts the model. Specs are extracted from the merchant's own record
with the exact source substring attached, the prompt is given only those specs, and
then every numeric claim in the draft is matched back against them. Anything that
cannot be traced is unsupported, and unsupported claims **block** the draft rather
than warning about it.

Grounding the prompt is the first line of defence. It is not enough on its own,
because a prompt is a request and a check is not.

---

## What the audit found

45 sellable products, after excluding two warranty SKUs.

| | |
|---|---|
| Products with no machine-readable spec in their copy | **8** |
| Title states a spec the description never repeats | **14** |
| Near-duplicate description pairs (≥90%) | **2** |
| Vendor strings for what the careers page calls five brands | **7** |

### The clearest defect

Two R.W.FLAME electric stove fireplaces, $70 apart, ship **byte-identical**
descriptions. Size is the only thing separating them, and the copy never states a
size. It calls both of them compact.

```
R.W.FLAME 16-inch Electric Stove Fireplace   $149.99
R.W.FLAME 24-inch Electric Stove Fireplace   $219.99

Both: "Inspired by Baroque architecture, it features a realistic 3D flame effect,
compact portability, and efficient heating. The durable steel construction ensures
lasting performance while adding warmth and elegance to any space."
```

A second pair, two ZAFRO air conditioners $190 apart, is 96% identical.

### Running the same checks on the copy that is live today

| | Live copy | Pipeline output |
|---|---|---|
| Pass | 33 | **45** |
| Needs a human | 4 | 0 |
| Blocked | 8 | 0 |

The eight blocks are four duplicate-description findings and four claims that need a
certificate behind them: `BPA-free` on two ZAFRO humidifiers, `ETL` on an R.W.FLAME
heater. Those may well be accurate. The point is that nothing in the record proves
it, so a model should never be the thing that asserts them.

---

## The checks

| Check | Severity | What it is for |
|---|---|---|
| `unsupported_claim` | BLOCK | Every number and unit must trace to a spec read out of the record. 2.5 cu ft does not licence "nearly 3 cu ft". Rounding is not support. |
| `regulated_claim` | BLOCK | UL, ETL, Energy Star, FDA, CE, NSF, BPA-free. These come from a compliance record. |
| `health_claim` | BLOCK | Kills 99.9% of bacteria, hypoallergenic, sterilises. A regulatory problem, not a style one. |
| `duplicate_copy` | BLOCK | ≥90% similar to another product's live description. |
| `localization_drift` | BLOCK | Specs must survive translation untouched. 2.5 cu ft becoming 70 L is a wrong listing in that market. |
| `missing_differentiator` | REVIEW | Title states a size the copy never repeats. On a sized line that figure is the whole purchase decision. |
| `absolute_claim` | REVIEW | Best, quietest, guaranteed, 100%. |
| `too_short` / `too_long` | REVIEW | Outside the 180–900 character house range. |

---

## Running it

Standard library only. No dependencies, no API key, no network.

```bash
python3 audit.py              # audit the live catalog and dry-run the pipeline
python3 audit.py --demo       # plant each failure mode and watch the checks catch it
python3 -m unittest test_pipeline -v   # 21 tests
```

`--demo` output, abbreviated:

```
--- planted: a capacity the record does not contain
    verdict BLOCK
      [BLOCK] unsupported_claim: Draft asserts 99 lb, which is not in the product record.  <<99 lb>>

--- planted: a certification nobody verified
    verdict BLOCK
      [BLOCK] regulated_claim: Certification claim needs a certificate on file, not model output.  <<UL-listed>>

--- planted: unit drift in translation
    verdict BLOCK
      [BLOCK] localization_drift: Specs changed in translation.

--- the pipeline's own output on the same product
    verdict PASS
```

---

## Layout

```
specs.py           spec extraction with provenance; every Spec keeps the substring it came from
generate.py        grounded prompt builder + a deterministic reference generator
qc.py              the eight checks, returning PASS / REVIEW / BLOCK with evidence attached
audit.py           runs it over the live catalog; --demo plants failures
test_pipeline.py   21 tests
catalog.json       the live catalog as pulled, so results are reproducible
```

`generate.build_prompt` targets any chat completions API (OpenAI, Claude, Gemini,
DeepSeek). `generate.call_model` is the production path. The reference generator runs
the same path with no key so the pipeline and its tests work in CI, and so the checks
have a known-good baseline to be measured against.

The test that matters is `test_reference_draft_never_fails_its_own_fact_check`: it
asserts across all 45 live products that the generator cannot invent a number.

---

## What this is not

Built on the public catalog only. It has no access to real spec sheets, compliance
records or PIM data, so the eight products with no readable spec can only be fixed
from inside.

The reference generator is a baseline, not the writer. A real deployment calls a
model through the same grounded prompt and the same checks.

The duplicate and certification findings are mechanical results, not legal advice.
`BPA-free` and `ETL` may be entirely accurate; the point is only that the record does
not show it.

---

Built by Sara Abia · [saraabia.com](https://saraabia.com)
