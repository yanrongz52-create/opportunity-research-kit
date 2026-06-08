# 02 · Data Contracts

> Each stage produces a typed dataclass. Field names are generic and do not
> expose internal table names from the closed product.

All contracts live in `src/contracts.py` as Python dataclasses. JSON
representation is via `dataclasses.asdict`.

---

## 2.1 `RawPost`

A single post or comment after ingest.

| Field | Type | Required | Notes |
|---|---|---|---|
| `post_id` | str | ✓ | Local id assigned at ingest (uuid / sequence) |
| `platform_kind` | str | ✓ | One of `forum` / `code_issue` / `app_review` / `product_signal` |
| `platform_name` | str | ✓ | Opaque short identifier (e.g. `forum_a`). Not a real platform name. |
| `external_id` | str | ✓ | The platform's own id; opaque string |
| `title` | str? | — | Optional. Always present for code_issue / app_review. |
| `body` | str | ✓ | The post / comment body |
| `author_hash` | str? | — | Never a raw username — caller hashes upstream |
| `created_at` | str (ISO-8601 UTC) | ✓ | The platform's original publish/update time |
| `route` | str | ✓ | `user_pain` or `product_signal` (route is set at ingest) |
| `repo` | str? | — | **Required when `platform_kind == "code_issue"`** (repo-aware identity) |
| `lang` | str? | — | `en` / `zh` / `mixed` / None |
| `raw_score` | int? | — | Original upvotes / reactions / score on the platform |

Validation enforced in `fixture_loader._validate_and_construct`:
required fields present, `platform_kind` in allowed set, `route` in allowed
set, code_issue without `repo` rejected.

---

## 2.2 `PlatformManifest`

Describes a fixture batch (or a real platform's contract).

| Field | Type | Notes |
|---|---|---|
| `platform_name` | str | Must match the `platform_name` used in posts |
| `platform_kind` | str | Same allowed set as RawPost |
| `window_start` | str (ISO-8601 UTC, inclusive) | The earliest `created_at` allowed |
| `window_end` | str (ISO-8601 UTC, exclusive) | One-tick past the latest allowed |
| `expected_route` | str | Posts from this platform should default to this route |
| `description` | str | Free-form human description |
| `notes` | list[str] | Caveats |

The closed product additionally runs a per-platform time-window audit;
this kit only ships the schema.

---

## 2.3 `QualityCandidate`

A `RawPost` that survived the quality gate.

| Field | Type | Notes |
|---|---|---|
| `post_id` | str | Carried from RawPost |
| `platform_kind` | str | Carried |
| `route` | str | Carried (still subject to route invariant) |
| `body` | str | The same body the gate accepted |
| `title` | str? | Carried |
| `created_at` | str | Carried |
| `quality_score` | float | 0.0–1.0 length-normalized rough score (not a model) |
| `quality_reason` | str | Short tag explaining why it passed |
| `char_count` | int | Length of normalized body |

The closed product's `quality_score` is computed by a 130-signal-word
lexicon + per-platform weights. That algorithm is not in this kit; here
it is a length-norm placeholder.

---

## 2.4 `IntentCandidate`

A `QualityCandidate` after intent labelling. **The most safety-critical
contract** because the route invariant is enforced here.

| Field | Type | Notes |
|---|---|---|
| `post_id` | str | Carried |
| `platform_kind` | str | Carried |
| `route` | str | Carried |
| `body` | str | Carried |
| `title` | str? | Carried |
| `created_at` | str | Carried |
| `intent` | str | One of `pain / need / workaround / willingness_to_pay / migration / comparison / none` |
| `intent_confidence` | float | 0.0–1.0 rule-based rough score |
| `intent_signals` | list[str] | The signal tags that matched |
| `tokens` | list[str] | Pre-tokenized body, reused by clustering |

**Route invariant.** When `route == "product_signal"`, the only allowed
intent labels are `comparison` and `none`. If a future change to
`intent_gate.py` weakens this, `apply_intent_gate` raises
`AssertionError` and the `tests/test_invariants.py::RouteInvariantTest`
fails.

---

## 2.5 `ClusterMember`

A single post inside an `OpportunityCluster`.

| Field | Type | Notes |
|---|---|---|
| `post_id` | str | Must reference an `IntentCandidate.post_id` (Invariant I4) |
| `similarity` | float | Jaccard similarity to centroid at the moment of absorption |
| `role` | str | `primary` (above PRIMARY_THRESHOLD) or `related` (between RELATED_THRESHOLD and PRIMARY) |

---

## 2.6 `OpportunityCluster`

| Field | Type | Notes |
|---|---|---|
| `cluster_id` | str | Stable id assigned at the end (`opp_001`, `opp_002`, ... sorted by size desc) |
| `label` | str | Top centroid tokens joined with ` / ` |
| `member_count` | int | Length of `members` |
| `members` | list[ClusterMember] | Cluster body |
| `centroid_tokens` | list[str] | Up to 30 most-representative tokens |
| `first_seen` | str (ISO-8601 UTC) | Earliest member `created_at` |
| `last_seen` | str (ISO-8601 UTC) | Latest member `created_at` |
| `distinct_platforms` | int | How many distinct `platform_kind` values cluster spans |
| `distinct_routes` | int | Always 1 in practice (clustering doesn't mix routes by construction) |
| `source_post_ids` | list[str] | **Invariant I3:** length >= 1 for every cluster |

---

## 2.7 `TrendMetric`

| Field | Type | Notes |
|---|---|---|
| `cluster_id` | str | Joins back to `OpportunityCluster.cluster_id` |
| `label` | str | Carried for convenience |
| `member_count` | int | Same as cluster |
| `first_seen_day` | str (YYYY-MM-DD) | Earliest day observed |
| `last_seen_day` | str (YYYY-MM-DD) | Latest day observed |
| `day_counts` | dict[YYYY-MM-DD, int] | Member count per day, ascending |
| `distinct_platforms` | int | Carried |
| `growth_flag` | str | `rising` / `flat` / `spiking` / `single_day` |

`growth_flag` is intentionally coarse. See `docs/04-evaluation-and-replay.md`
for why a real growth *rate* without a denominator is misleading.

---

## 2.8 `ReplayManifest`

The end-of-run audit record. Persisted to
`examples/output/replay_manifest.json` after every pipeline run.

| Field | Type | Notes |
|---|---|---|
| `run_id` | str | `toy-<UTC timestamp>-<hex>` |
| `started_at` | str (ISO-8601 UTC) | When the run started |
| `finished_at` | str (ISO-8601 UTC) | When the run finished |
| `fixture_path` | str | Path to the fixture that was read |
| `counts` | dict | Stage-by-stage counts + per-stage stats |
| `invariants` | dict[str, bool] | Each invariant's pass/fail state |
| `warnings` | list[str] | Soft issues (no warnings if a clean run) |
| `notes` | str | Free-form |

### Verified invariants

| Code | Description |
|---|---|
| `I1_no_product_signal_in_user_pain_intents` | Route invariant: no product_signal post got a user-pain intent label |
| `I2_quality_le_raw` | Quality count never exceeds raw count |
| `I3_every_cluster_has_sources` | Every `OpportunityCluster.source_post_ids` is non-empty |
| `I4_no_dangling_cluster_members` | Every cluster member references a real IntentCandidate |
| `I5_cluster_members_equal_actionable` | Total cluster members == #intents with intent != none |

---

## 2.9 Why the names are generic

The closed product uses its own internal table names that are part of
its private surface area. This kit deliberately renames everything to
generic concepts (`RawPost`, `QualityCandidate`, `OpportunityCluster`,
etc.) so the public reference stays clean and does not expose any real
schema details. If you fork this kit and connect it to your own system,
keep your private names in your private code and let only the generic
contract names cross the boundary.
