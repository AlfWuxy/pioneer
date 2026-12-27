# Reading the outputs

## What the program estimates

An article contributes at most one nomination to a presence measure. A second action can change the inventory while leaving the article count unchanged. This is why the API reports both. In [R11-E.3](guidance.md), [R11-E.3.1](revision.md), [R11-E.3.2](evidence.md) and [R11-E.3.3](grounding.md), use `decisions.resident` and `decisions.any` for the two audience scopes. The top-level status still describes residents.

For E.3.3, report how many nominations depend solely on an inherited context cue with no recorded verb. Inspect the `review_basis` field before interpreting a `Check`. A machine that cannot recover the relation can defer a clear passage. Count these deferrals separately from human uncertainty. Re-read the full text to decide both the intended behavior and any change in eligibility.

| Modern code | Interpretation | Counts in R11-E.1 resident presence |
| --- | --- | --- |
| A | Direction to a resident to take or avoid an action | Yes |
| S | Service with a beneficiary and usable access evidence | Yes |
| U | Evidence unresolved | Retained for review |
| R0 | Resource mention without sufficient access or audience evidence | No |
| P | Public participation, volunteering or donation guidance | Stored separately |
| X | Other or excluded item | No |

R11-E.3 also identifies some provider activity as `B`. It contributes to neither measure.

The historical V2 and V3 matchers return `candidate` spans. Their binary gates and scope differ from the modern codes. For R11-E.1 a valid deadline alone can provide access to a service if it belongs to that service. A publication date or an unrelated time does not establish access.

`primary` is the machine nomination bit. It is zero for both Check and No. Preserve `status` for denominators. A Yes can still have unresolved evidence elsewhere. `n_actions` counts positive mentions. `n_steps` counts machine groupings within an article. The original identification logic groups using action, object, actor, direction, program and condition. R10 also includes the core ID. R11-E.1 normalizes whitespace and separates public and resident groupings. In R11-E.3, `n_actions` counts resident mentions and `n_steps` is null when a complete machine grouping is unavailable. A program grouping cannot establish that two descriptions have the same meaning.

## Where things appear

Offsets refer to Unicode code points in the supplied text. The lower bound is included and the upper bound excluded. Do not change line endings, strip text or normalize Unicode between versions. A main span can rely on an earlier or later supporting span. A human reader must determine when the last necessary fact first became available.

The comparison matches overlapping main spans one to one, maximizing the number of pairs. Fully paired positions can still have different endpoints and meanings. A single shared Unicode code point suffices for overlap. The `by_scope` comparison for E.2, E.3 and E.3.1 counts identical pairs separately, including duplicate intervals with their multiplicity. Conversely, two unrelated locations can repeat one action. The comparator reports span equality separately.

## Evidence behind the rules

- [Core sources](../dictionary/core_sources.csv) records 153 relationships to 109 public URLs. The historical review marked 141 as direct and 12 as partial. They support candidate concepts. They cannot certify classifications in an article.
- [Rule-specific references](../dictionary/rule_sources.csv) contains 11 narrower source notes. The catalog joins on complete rule IDs. For example, K-R05-05/p5 links to S02, S09 and S10. S01 is attached to other forms within the same concept. The source may describe a contrasting situation.
- [Annotations](../dictionary/annotations.csv) preserves the initial review category and a 55-item discussion list. Exactly 52 are context questions and three concern the classification of frames F048, F051 and F119. The source review and the discussion priority do not determine the article label.
- Numbers, organization names and contact expressions are historical lexical features. For example, an [archived LA County notice](https://lacounty.gov/2025/03/10/la-county-household-relief-grant-application-period-closes-march-12/) describes a time-limited grant. No current service availability should be inferred from the dictionary.

## Research status

An independent evaluation should measure missed and extra articles separately from missed and extra actions or locations. Retain unresolved cases, document the denominator and account for near-duplicate families. A separate full-text reading is needed before reviewers see automated cues. Engineering checks, development counts and agreement between versions cannot establish precision, recall or effects on readers.

The public projection retains self-developed rules and contextual code. It omits source articles, historical examples, per-document outputs, calibration counts, internal notes, correspondence and data access code. The assistant helped export these materials, write tooling and run engineering checks. Human adjudication is separate. These files do not provide a licensed corpus or a complete replication of the underlying research.

## Independent second reading

Save a full independent first read before displaying any machine output. The three optional queues are separate. The command line does not enforce blinding or seal a record.

```sh
python3 -B -m actiondict --review through_6 < /path/to/your/article.txt
python3 -B -m actiondict --review only_7_to_9 < /path/to/your/article.txt
python3 -B -m actiondict --review extras < /path/to/your/article.txt
```

For the first queue, the action and object occur within a clause, separated by at most six intervening tokens between phrase boundaries. A required domain cue may come from a different clause in that sentence or an adjacent sentence. The second queue contains only new main coordinates introduced by allowing up to nine intervening tokens. The third shows D01 to D16 independently. The historical November programs measured token distance from phrase starts.

Save the six-token review before looking at additional coordinates. A new cue could represent a previously missed action, a missing condition, a duplicate, a false link or unresolved evidence. Record what changed and the extra time. A domain cue alone cannot identify the actor, recipient or validity period. A sentence containing an exclusion elsewhere is flagged for review. These cues have no path into the article nomination.
