# R11-E.3 · Reader guidance

**Can a reader tell what they can do, should do or should avoid in relation to the fire or its consequences?** The action must be specific enough to identify the behavior and any essential object or condition. A usable service can also give a reader a way forward. A general appeal for caution or help lacks this information.

This is a project definition for English-language wildfire coverage. Each output describes evidence in the supplied text. It says nothing about current service availability, the quality of the advice, or whether anyone acted.

## Three decisions for a reader

1. **Identify the offer.** Look for a direction, option, protective prohibition or usable service. Identify who is expected to act and what connects it to the event. A reported instruction can count. A past deed, an organization’s plans, and a purpose clause about helping people do not by themselves address the reader.
2. **Check the necessary links.** For an action, identify the behavior and its required target. For service access, identify the service, a beneficiary and a usable route, location, time or applicable deadline. Establish whose activity, which condition and which date are involved. A material ambiguity produces a review cue. Record missing optional details separately.
3. **Record the article and the evidence separately.** Save the smallest useful main span and any necessary supporting text positions for each action. Summarize presence once per article and scope. Check the whole article independently for missed actions, repetitions, corrections and conditions before viewing machine cues. The first fully supported occurrence may be later than the first verb.

[PEMAT items 20–22](https://www.ahrq.gov/health-literacy/patient-education/pemat9.html) distinguish an identifiable action, direct address and a breakdown into steps. [Richter’s review](https://files.eric.ed.gov/fulltext/ED447546.pdf#page=17) discusses different ways that news can enable participation. These inform the distinction between presence and completeness. Selecting the audience, the event and minimum links for this project remains an author decision.

## Cases that change the decision

| Evidence | What to record |
| --- | --- |
| A resident may complain about specified fire losses without a named recipient. | A. Leave the receiving office and exact topic pending. The party complained about and the recipient may differ. |
| Affected tenants are directed to seek legal assistance over a withheld deposit. | A. The problem and form of assistance identify the action. Leave the route and any unstated fee unresolved. A general request to seek help alone fails. |
| A service names its users and a usable site. A date may belong to another program. | S when the location stands independently. Set aside the date. If the service itself may have expired, use U. See [the E.2 decisions](boundaries.md). |
| The reader can donate, volunteer or respond to a recovery consultation. | P for participation. A public-only invitation can make the broad measure positive on its own. Check for a separate action in the capacity of an affected resident. |
| A specific direction surely addresses a reader, but the resident and public roles cannot be separated. | Count it once for any reader. Review the role separately. Uncertainty about the existence of the direction itself prevents this exception. |
| Only an isolated resource, an institutional activity, a past action, or a vague reassurance appears. | R0 for a resource without the required links, B for a recognized provider purpose, or X for exclusions. An unmatched passage can also have no row. |

## Reading the comparison

Run both versions on exactly the same input. Keep details in an authorized workspace.

~~~sh
python3 -B -m actiondict --version R11-E.3 --compare R11-E.2 < /path/to/your/article.txt
~~~

Read `decisions` first. In each column, a confirmed nomination gives `Yes`. Otherwise an unresolved cue capable of changing that column gives `Check`. The remaining state is `No`. Preserve all three states. A zero bit combines the latter two.

| Column | What qualifies |
| --- | --- |
| `explicit` | A, a specific direction or option for an affected resident |
| `service` | S, a qualifying service for an affected beneficiary |
| `public` | P, a direction to participate as a member of the public |
| `resident` | A or S. The top-level `status` and `primary` use this scope. |
| `any` | A, S or P, plus confirmed reader directions with only the A/P role unresolved. `any_guidance` is its positive bit. |
| `resident_without_deadline_only` | Repeat the resident decision after omitting services supported only by a deadline. This is a sensitivity check. |

- `uncertain` flags any U, including one alongside a Yes. `possible` lists the relevant roles for a U. `reader_confirmed` is reserved for a known direction with only the A/P distinction open. `pending_details` counts records with `review_fields`. Other fields can also record missing detail.
- `n_actions` counts A and S mentions. A missing step key on any such mention makes `n_steps` null. A fully populated total still represents a machine grouping. `deadline_only` describes the usable service entries after review of dates.
- With `--details`, `e2_index` is the zero-based index in `baseline_trail` for an E.2 comparison. It is null for added rows. A changed existing row retains selected old fields in `e2`. A `related_core` is a reference for review. It does not assign a topic. Evidence offsets are half-open Unicode code point intervals.
- `comparison.by_scope` applies the same aggregation to both trails. E.2 had no equivalent set of audience columns. This projection uses its existing A, S and P. Old unresolved service rows point to S when identifiable, remaining U to A. This assumption cannot find missing public candidates. `exact_pairs` counts identical intervals with multiplicity. `intersecting_pairs` maximizes one-to-one overlaps. Neither test decides semantic equivalence.

## Operation register

The [55 priority rows](priority.md) preserve full rule IDs and their dispositions. The [concept index](../dictionary/core_sources.csv) supplies E references and the [rule notes](../dictionary/rule_sources.csv) supply S references. The table below also covers operations beyond those 55. Examples establish relevant distinctions and vocabulary. Synonyms, boundaries, conflict handling and the decision to defer a case are implementation choices requiring review.

| Operations | Rationale and source |
| --- | --- |
| `legal_help`, `complaint`, `review_request` | Preserve the issue separately from recipient, procedure and cost. Compare [legal assistance](https://www.wildfirerecovery.caloes.ca.gov/general-info/legal-assistance/), E13-039 and S02, S04, S09, S10. A [hotline](https://lafla.org/press-release/free-legal-help-available-for-california-wildfire-survivors/) can require supporting context. |
| `file_claim`, `claim`, `utility_claim` | A specific claim may be identifiable while the insurer is unknown. Separate E12-039 from a [utility’s compensation program](https://newsroom.edison.com/releases/now-available-wildfire-recovery-compensation-program-for-eaton-fire). |
| `reopen_claim`, `amend_claim`, `supplement_claim`, `revive_claim` | S03 describes reopening following additional losses. The other three labels are prompts only. They cannot borrow the evidence for reopening. See F048. |
| `ask_inventory_time`, `submit_inventory`, `save_receipt` | Asking about a deadline, delivering a list, seeking a waiver and keeping receipts are separate. Compare [NAIC, p. 7](https://content.naic.org/sites/default/files/inline-files/Claim%20Disaster%20Guide%20-%20Generic%20FINAL%207%2023%202019_0.pdf#page=7), S08, S11, F051 and [county record keeping](https://recovery.lacounty.gov/debris-removal-original/insurance/). |
| `pet_supplies`, `pet_boarding`, `vet_care`, `pet_pickup` | Separate external care and pickup access from home care. F119, S07 and the [animal health sheet](https://publichealth.lacounty.gov/media/wildfire/docs/wildfirepetsafety/WildfirePetSafetyFactSheet-English.pdf#page=1) illustrate the distinction. |
| `prepare_kit`, `prepare_to_leave`, `evacuate`, `heed_evacuation`, `move_to_safety` | Keep preparation distinct from leaving, following an order and moving an object. E12-001, E12-009, E12-011, [state storm guidance](https://www.gov.ca.gov/2025/02/11/with-biggest-winter-storm-of-the-season-looming-california-takes-early-proactive-steps-to-protect-communities-and-harden-burn-scar-areas/) and [county guidance](https://pw.lacounty.gov/explore-public-works/burn-area-residents-urged-to-prepare-for-potential-mud-and-debris-flows/). |
| `entry_pass`, `provide_id` | Distinguish a [temporary pass](https://emergency.lacity.gov/sites/g/files/wph1791/files/2025-02/LA%20Strong%20%E2%80%93%20Return%20and%20Rebuild.pdf), proof of residency at a checkpoint (E12-014) and [a later change](https://recovery.lacity.gov/reentry). Apply the time frame of the article. |
| `entry_form`, `tree_waiver`, `fire_debris_contact` | [Permission and telephone support](https://recovery.lacounty.gov/2025/01/28/right-of-entry-forms-now-available/) and a [tree waiver](https://recovery.lacounty.gov/debris-removal-original/what-to-expect/) impose different conditions. A hotline name alone gives no proof of a completed application. |
| `hire_debris`, `opt_out`, `debris` | E12-034 and E12-035 distinguish an alternative program, hiring a contractor and restrictions on removal. A program name alone cannot establish an instruction. |
| `cover_damage`, `pay_cash` | E12-056 concerns temporary protection of property. E14-023 and E14-024 address contractor payment practices. Preserve the scope of the prohibition. |
| `hire_testing`, `inspect_home`, `clean_surface`, `keep_children_away`, `food_exposure` | E12-019, E12-020, E12-027, E12-028 and the [county FAQ](https://admin.publichealth.lacounty.gov/media/wildfire/faq.htm) distinguish self-inspection, professional work, cleaning and avoidance. |
| `clean_plumbing`, `remove_plumbing`, `flush_plumbing`, `run_water`, `drain_tank`, `discard_ice` | E12-022, E12-023 and [LADWP, p. 2](https://www.ladwp.com/sites/default/files/2025-03/LADWP%20Pacific%20Palisades%20Cancellation%20of%20DND%203-7-25%20English%20and%20Spanish_0.pdf#page=2) identify different objects. Lifting one restriction can coexist with remaining tasks. |
| `coastal_water`, `shore_debris` | A [county notice](https://lacounty.gov/2025/01/30/ocean-water-closure-and-advisory-in-fire-impacted-areas-remains/) distinguishes two targets. A beach user’s residence can remain unresolved. |
| `apply_fema`, `appeal_fema`, `fema_contact`, `borrow_device` | Distinguish [applying](https://recovery.lacounty.gov/2025/03/31/update-last-day-to-apply-for-fema-individual-assistance-and-sba-disaster-loans/), [appealing](https://www.news.caloes.ca.gov/if-fema-initially-finds-you-ineligible-for-assistance-you-still-have-options/), [contact over suspected fraud](https://www.news.caloes.ca.gov/protect-your-fema-assistance-eligibility-and-apply-now/) and [access to computers](https://recovery.lacounty.gov/moving-forward-together/). |
| `counseling` | The [state recovery notice](https://www.news.caloes.ca.gov/emotional-recovery-resources-available-for-palisades-and-eaton-fire-survivors/) connects a condition, a service and a location. |
| `donate`, `volunteer`, `find_volunteering`, `participate` | Compare [ways to participate](https://opportunity.lacounty.gov/how-we-help/emergency-resources/), [a county survey](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/40e9793) and [a wider appeal](https://www.news.caloes.ca.gov/smart-giving-helpful-ways-to-support-disaster-survivors/). Require a recognizable invitation. Participation in the past, a provider’s purpose or an unrelated general appeal is insufficient. |

## Where the machine can fail

The [refinement](../actiondict/guidance.py) starts with a copy of the E.2 trail. [Action patterns](../actiondict/relations.py), [participation](../actiondict/participation.py) and [service checks](../actiondict/services.py) inspect local relations. The event check uses inherited place and fire cues at article level with some local exclusions. A mixed story can defeat this approximation. Indirect offers, pronouns, list headings, quotations, service histories and actions spanning sentences remain difficult. Short isolated inputs may lack event evidence. A broad search for review can reveal omissions in all three machine states, including No.

Reviewing who acts and what qualifies the act draws on [semantic roles](https://aclanthology.org/P00-1065.pdf#page=2), [modal interpretation](https://aclanthology.org/L12-1458/), [modality tagging](https://aclanthology.org/L10-1309/), [conditional scope](https://aclanthology.org/W07-1015/) and [negation scope](https://aclanthology.org/S12-1035/). These sources do not validate these patterns. Old phrase limits and the [separate review windows](measurement.md#independent-second-reading) are historical design choices. No score, percentage or word distance establishes the presence of guidance.

Keep the opportunity to discover an unlisted action during independent full-text reading. Compare article decisions, action inventories, and locations separately. [Work on span errors](https://aclanthology.org/2022.lrec-1.150/) motivates keeping location disagreement visible. A development comparison is exploratory. [Repeated selection on the same data](https://www.jmlr.org/papers/v11/cawley10a.html) can bias evaluation. No precision, recall or prevalence claim follows from this checkpoint.
