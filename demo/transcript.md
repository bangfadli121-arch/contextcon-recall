# Recall demo transcript (generated)

```

$ recall init
--- session 1: init ---
memory store ready at /home/hatch/workspace/contextcon/demo/store (project 'demo-shop')

$ recall session-start s1-add-cart
--- session 1: start (empty memory) ---
== session brief: project 'demo-shop' ==
memories: 0 total (0 promoted to collective), 0 recalls so far
meko: live

$ recall remember decision Cart totals are computed server-side, never trust the client total --tags cart,security,pricing
--- session 1: architecture decision ---
saved memory #1 (decision)

$ recall bug checkout 500 when cart has 0 items guard empty cart before calling the payment API --files shop/checkout.py
--- session 1: bug + fix ---
bug+fix saved as #2

$ recall remember preference Fadli prefers Indonesian in user-facing messages, English in code comments --tags language,ux
--- session 1: user preference ---
saved memory #3 (preference)

$ recall decide Use SQLite for the demo shop database --why single file, zero setup, enough for <10k rows --alternatives Postgres (overkill for the demo)
--- session 1: decision with trace ---
decision saved as #4 (based on memories [2])

$ recall promote 1
--- session 1: promote the cart decision to collective memory ---
promoted #1 to collective memory

$ recall session-end cart rules + checkout bug documented
--- session 1: end ---
session ended.

$ recall session-start s2-fix-checkout-again
--- session 2: start — MUST show session-1 memories ---
== session brief: project 'demo-shop' ==
memories: 4 total (1 promoted to collective), 1 recalls so far
by kind: bug=1, decision=2, preference=1
-- recent decisions --
[#4] Use SQLite for the demo shop database | why: single file, zero setup, enough for <10k rows | considered: Postgres (overkill for the demo)
[#1] Cart totals are computed server-side, never trust the client total
-- known bugs + fixes --
[#2] BUG: checkout 500 when cart has 0 items | FIX: guard empty cart before calling the payment API | files: shop/checkout.py
-- preferences --
[#3] Fadli prefers Indonesian in user-facing messages, English in code comments
-- collective learnings (shared) --
[#1] Cart totals are computed server-side, never trust the client total
meko: live

$ recall ask how do we handle checkout errors and cart totals?
--- session 2: ask — MUST cite session-1 memories ---
== context brief for: how do we handle checkout errors and cart totals? ==
[#1 | decision | recalled 1x] Cart totals are computed server-side, never trust the client total
[#2 | bug | recalled 2x] BUG: checkout 500 when cart has 0 items | FIX: guard empty cart before calling the payment API | files: shop/checkout.py
--
Basis: 2 memories cited above. If this brief is wrong, correct it and save the correction with `remember`.

== checks ==
[PASS] brief shows cart decision
[PASS] brief shows checkout bug+fix
[PASS] brief shows preference
[PASS] brief shows collective learning
[PASS] ask cites cart decision
[PASS] ask cites bug fix
[PASS] ask cites memory ids

RESULT: ALL CHECKS PASSED
```
