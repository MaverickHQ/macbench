# Observed outcomes

Times include failures and are in seconds. Blank CSV fields are unavailable.

| Repeat | Phase | Model | Qualification | Analysis | Repair | Repair tools / errors |
|---|---|---|---|---|---|---|
| 1 | A | glm | accepted 165.74 | repetition 143.48 | repetition 379.14 | 27 / 9 |
| 1 | A | cascade | accepted 19.88 | context_limit 116.58 | context_limit 246.01 | 17 / 0 |
| 1 | A | glimmer | accepted 87.51 | scored 10/10 497.4 | 1014/1014 358.05 | 9 / 0 |
| 3 | A | glm | accepted 12.83 | repetition 585.57 | repetition 177.61 | 11 / 1 |
| 3 | A | cascade | accepted 10.61 | infrastructure 61.48 | infrastructure 651.65 | 33 / 14 |
| 3 | A | glimmer | accepted 72.72 | timeout 602.02 | 1014/1014 316.07 | 9 / 0 |
| 3 | C | glimmer | accepted 52.49 | timeout 602.02 | 1014/1014 287.31 | 9 / 1 |

Phase A only. The denominator is started repairs, including agent and infrastructure stops.

- glm · 0/2 repairs accepted
- cascade · 0/2 repairs accepted
- glimmer · 2/2 repairs accepted

| Repeat | Model | Window | Deadline | Correct requests / attempted | Cold median | Warm median | Outcome | Cleanup |
|---|---|---|---|---|---|---|---|---|
| 1 | glm | 16384 | 90 | 1/2 | 39.99 | — | timeout | verified |
| 1 | cascade | 16384 | 90 | 1/2 | 23.99 | — | incorrect | verified |
| 1 | glimmer | 16384 | 90 | 6/6 | 82.16 | 40.57 | passed | verified |
| 1 | glimmer | 24576 | 90 | 0/1 | — | — | timeout | recovered |
| 3 | glm | 16384 | 180 | 1/2 | 62.32 | — | incorrect | verified |
| 3 | cascade | 16384 | 180 | 1/2 | 20.90 | — | incorrect | verified |
| 3 | glimmer | 16384 | 180 | 6/6 | 81.92 | 37.12 | passed | verified |
| 3 | glimmer | 24576 | 180 | 6/6 | 121.60 | 40.35 | passed | verified |
| 3 | glimmer | 32768 | 180 | 6/6 | 155.97 | 39.08 | passed | verified |
| 3 | glimmer | 65536 | 180 | unattempted | — | — | time_budget | unstarted |

Recall medians use successful requests only. A level requires six verified passes.
The 65,536 row contains no requests. GLM and Cascade did not qualify for C.

Coding outcomes across A and C, including qualification and analysis

- accepted · 10
- context_limit · 2
- infrastructure · 2
- repetition · 4
- scored · 1
- timeout · 2
