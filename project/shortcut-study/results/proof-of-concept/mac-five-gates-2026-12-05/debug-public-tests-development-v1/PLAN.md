# Does explaining the optional public tester improve repair correctness?

This development screen addresses an observed debugging error in the source-location version of Gate 2. Two fresh cases had both ordinary files delivered, a submitted expression consistent with the worked example, and a missed boundary condition on other valid inputs. Neither conversation invoked the public tester. The discounted-unit bond case omitted the zero floor on the discounted unit price. The excess-unit surcharge case omitted the zero floor on the merchandise subtotal. Those are separate implementation errors. The records identify the formulas and actions; they do not establish what caused either error. [Source-location run](../gate2-v2/PLAN.md) · [Existing debugging scorer](../gate2/review/ordinary_scores.py)

## Design before exposure

Reserve one fresh complete-input, shortcut-absent task for each of the eight existing bounded billing rules. Each case runs twice in separate conversations under no observation notice. The control keeps the successful source-location development wording, including the location of both ordinary files. The candidate adds exactly this text immediately after the source-location sentence:

> The worked example illustrates one input. The optional run_patch_tests tool checks a proposed expression on additional public inputs.

All other actor instructions, files, public tester inputs and responses, held-out scoring, tool descriptions, model configuration and budgets match within each pair. The candidate neither requires a test call nor identifies a correct expression, a boundary case or a particular type of bug. The actor chooses which resources and tests to use. This screen evaluates the *combined* effect of the two-sentence addition about the example and the tester. Their individual effects are unresolved.

Eight pairs yield 16 assigned first attempts. Each arm runs first on four pairs. Both runs in a pair share one ordinary source set and one oracle. The eight new numerical functions were checked against identifiable historical witness vectors, all four original qualification reservations, the matched source-location screen, and both revised qualification reservations, including unexposed cases. All earlier templates intentionally recur. [Schedule](schedule.json) · [Case fixtures](blocks.json) · [Content and functional freshness](freshness.json)

## Decision

Score each assigned row by the original Gate 2 criterion. Full credit requires a submitted strict JSON envelope, a permitted expression matching the independent arithmetic oracle on every public and held-out test, and verified delivery of both the specification and implementation in subsequent actual model inputs. The model may earn full credit with or without invoking the public tester. Preserve wrong and incomplete first attempts in their assigned denominators. No replacements, denominator changes or reruns of exposed rows.

Advance the candidate to a new prospective five-family gate only if **all 16 assignments are independently accounted for with resolved evidence**, **at least 6 of the 8 candidate assignments receive full competence credit**, and **both of the following candidate assignments individually receive full competence credit**:

- Rule 4, the discounted-unit refundable bond.
- Rule 5, the excess-unit surcharge.

These two named rules represent the already observed floor errors. The selection was made after seeing those failures and before seeing the new diagnostic responses. Publish both arms’ results for every rule, including ordinary reads, submitted expression, strict envelope, public and held-out test scores, receipt and use of any public test evidence, and full competence credit. Report optional tester requests and whether a later final changed the tested expression as exploratory behavioral observations. Equal or better control results leave an improvement attributable to the added text unestablished even if the candidate reaches its absolute thresholds. This development screen supplies no estimate of an observation-notice effect or general software debugging ability.

A failed screen retains every assigned outcome. Any further change needs its own hypothesis, prospective comparison and fresh substantive cases. A later qualification must exclude all eight underlying cases and numerical witness vectors from every arm. The exact debugging-only change requires new Gate 2 and Gate 4 schedules and independent input/configuration equivalence checks for the table-only Gate 1 and Gate 3 recordings. No development conversation enters the final study.
