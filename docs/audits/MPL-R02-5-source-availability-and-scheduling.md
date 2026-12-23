# MPL-R02-5 audit: source availability and schedule provenance

**Stage:** MPL-R02-5, a derived audit report. It does not rewrite raw history.
**Snapshot:** 2026-12-23, evidence collected between 10:00 and 10:50 UTC.
**Pinned main:** [`cc4a285a8b4492aaaf5b97d242fae52f1e3455b3`](https://github.com/SHA888/motivation-pattern-log/tree/cc4a285a8b4492aaaf5b97d242fae52f1e3455b3)
(`signals/` tree `28bca5e1d1cbb523f6b7c116fec417a6b5a68d6d`).
**Scope:** archived weekly signal inputs for ISO weeks 2026-W21 to 2026-W52. This covers the
metadata and the timing of the scheduled runs that produced them.

This report records what can and cannot be shown from existing records. It
does not change collection, scheduling, digest generation, forecasting,
publication or scoring. The raw archive, the open digest backlog, the held
forecast PRs #28/#36/#43, the early-reminder issues #32/#35/#42 and the
publication hold are all unchanged. Derived reconciliation is R02-6.

## 1. Method

All evidence is read-only:

- **Canonical archive.** `scripts/audit_signal_archive.py` was run offline against
  `signals/` in a checkout of the pinned main commit, with an explicit range
  `--start 2026-W21 --end 2026-W52`. Canonical status comes from the pinned tree,
  not from the CLI, which reports the directory exactly as supplied.
- **Reading versus inspecting.** The CLI reads the full bytes of each expected file,
  because UTF-8 validity, emptiness and JSON syntax can only be checked that way.
  It parses the raw JSON as a whole, then inspects only the top-level aggregate
  fields; `signals` is used only for its type and length. It never inspects or
  emits entry content, identifiers, source names, Markdown text or exception text.
- **CLI output.** The JSON report has these top-level keys:
  - `schema`: the report format identifier;
  - `archive_dir`: the archive directory exactly as supplied on the command line;
  - `archive_provenance`: the fixed statement "supplied directory; canonical status
    not asserted";
  - `range`: the requested first and last ISO weeks;
  - `summary`: counts by pair state, plus `all_expected_pairs_present` and
    `source_coverage` ("unknown");
  - `weeks`: one entry per expected week, holding its label, Monday date, the two
    file names with status and reason codes, the pair state, aggregate values, the
    validated `week` and `fetched_at` values, consistency checks and issue codes;
  - `limitations`: fixed explanatory text.

  This report reproduces only the summary, the aggregate values and the validated
  `week` and `fetched_at` values from that output, for runs against the pinned
  `signals/` tree and against scratch extracts of pending PR heads.
- **Strict path and value rules.** The CLI refuses an archive path with a symlink in
  any component, ancestors included, however the path is spelled. Metadata `week`
  values must be real ISO weeks. `fetched_at` must be an extended ISO-8601 date-time
  with a `T` separator, seconds, at most six fraction digits and a `Z` or `±HH:MM`
  offset. All 29 archives below meet these rules.
- **Pending digest PRs.** Each open `digest/*` PR head was fetched as a read-only
  git object. Its `signals/` tree was extracted to a scratch directory outside the
  repository and audited one week at a time with the same CLI. No branch was
  changed, nothing was copied onto main, and none of these snapshots is canonical.
  `git diff --name-status <merge-base> <head>` shows that each pending head adds
  exactly its own `-raw.json` and `.md` pair.
- **Runs.** Run metadata (`id`, `run_attempt`, `event`, `run_started_at`,
  `conclusion`) comes from the GitHub Actions API for workflow `weekly-digest.yml`.
  It covers all 37 runs, 2026-04-27 to 2026-12-21, and every run has
  `run_attempt` = 1. Job/step outcomes and job logs come from the jobs API. From
  the logs, only the output filename, the error category, counts of per-source
  status lines and counts of the two fetcher warning forms (section 3.4) were
  extracted. No source names, URLs, error text or entries were copied.
  Job logs for runs before 2026-09-28 return HTTP 410 (expired) and are recorded
  as unavailable.
- **Code references.** The pinned blobs are `fetch_signals.py` `1a9b618a93e2`
  and `weekly-digest.yml` `b8a8c2dc172c`. Both are identical at every
  weekly-digest run head from `bc5c494` (2026-05-18) onward. Every archive
  examined here was therefore produced under the same collection code and
  workflow text. That fetcher's `SOURCES` list has 8 entries. This configured
  count is code evidence, not evidence of what each run actually attempted
  (section 3.4).

No workflow was dispatched or re-run. No live source request or model call was made.

## 2. Week-by-week inventory (2026-W21 to 2026-W52)

The nominal opportunity is the cron `0 6 * * 1`, Mondays 06:00 UTC. The "runs"
column lists every weekly-digest run whose `run_started_at` falls in that ISO
week's Monday-to-Sunday window (UTC).

There are two kinds of association:
- **"log names …"**: the run's own job log writes to that week's raw filename.
  This is explicit evidence.
- **"proximity only"**: the logs have expired. The association rests only on the
  start time falling inside the week, and is not evidence of identity.

| Week | Monday (UTC) | Nominal run | Canonical pair on main @cc4a285 | Pending PR (head) | Weekly-digest run(s) in Mon-Sun UTC window: id / attempt / event / started_at UTC / result | Run-to-week association | Snapshot status |
|---|---|---|---|---|---|---|---|
| 2026-W21 | 2026-05-18 | 2026-05-18 06:00 | present (raw+md, metadata consistent); via merged PR #2 (head `657f2332c39d`, merge `156ad6ecb554`) | none | [26019403054](https://github.com/SHA888/motivation-pattern-log/actions/runs/26019403054) / 1 / schedule / 2026-05-18 07:22:59 / failure<br>[26032849778](https://github.com/SHA888/motivation-pattern-log/actions/runs/26032849778) / 1 / workflow_dispatch / 2026-05-18 12:15:21 / failure<br>[26032977819](https://github.com/SHA888/motivation-pattern-log/actions/runs/26032977819) / 1 / workflow_dispatch / 2026-05-18 12:18:04 / success | logs expired (HTTP 410): proximity only<br>logs expired (HTTP 410): proximity only<br>logs expired (HTTP 410): proximity only | canonical |
| 2026-W22 | 2026-05-25 | 2026-05-25 06:00 | present (raw+md, metadata consistent); via merged PR #5 (head `9ec0309a89ae`, merge `76dc77c53b63`) | none | [26389095660](https://github.com/SHA888/motivation-pattern-log/actions/runs/26389095660) / 1 / schedule / 2026-05-25 07:33:47 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W23 | 2026-06-01 | 2026-06-01 06:00 | present (raw+md, metadata consistent); via merged PR #7 (head `77b34da5bdfb`, merge `7c57caf69d61`) | none | [26741971256](https://github.com/SHA888/motivation-pattern-log/actions/runs/26741971256) / 1 / schedule / 2026-06-01 07:45:26 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W24 | 2026-06-08 | 2026-06-08 06:00 | present (raw+md, metadata consistent); via merged PR #9 (head `510a20c99bdd`, merge `239fe32bd4ab`) | none | [27123105965](https://github.com/SHA888/motivation-pattern-log/actions/runs/27123105965) / 1 / schedule / 2026-06-08 07:41:48 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W25 | 2026-06-15 | 2026-06-15 06:00 | present (raw+md, metadata consistent); via merged PR #13 (head `5e6e9001131a`, merge `61580022c4ea`) | none | [27532235222](https://github.com/SHA888/motivation-pattern-log/actions/runs/27532235222) / 1 / schedule / 2026-06-15 07:58:16 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W26 | 2026-06-22 | 2026-06-22 06:00 | present (raw+md, metadata consistent); via merged PR #14 (head `6fc77af5bafe`, merge `1e589482fe3c`) | none | [27938182857](https://github.com/SHA888/motivation-pattern-log/actions/runs/27938182857) / 1 / schedule / 2026-06-22 08:00:27 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W27 | 2026-06-29 | 2026-06-29 06:00 | present (raw+md, metadata consistent); via merged PR #15 (head `e16aafa02668`, merge `b9b3a9176b3b`) | none | [28356430869](https://github.com/SHA888/motivation-pattern-log/actions/runs/28356430869) / 1 / schedule / 2026-06-29 07:41:59 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W28 | 2026-07-06 | 2026-07-06 06:00 | present (raw+md, metadata consistent); via merged PR #18 (head `fb24fd41a244`, merge `aa126fcc23fa`) | none | [28775309610](https://github.com/SHA888/motivation-pattern-log/actions/runs/28775309610) / 1 / schedule / 2026-07-06 07:32:17 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W29 | 2026-07-13 | 2026-07-13 06:00 | present (raw+md, metadata consistent); via merged PR #19 (head `8952e8b31bc0`, merge `8d742543d3e1`) | none | [29237291900](https://github.com/SHA888/motivation-pattern-log/actions/runs/29237291900) / 1 / schedule / 2026-07-13 08:57:54 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W30 | 2026-07-20 | 2026-07-20 06:00 | present (raw+md, metadata consistent); via merged PR #20 (head `e702cc7f4606`, merge `c2cb12c099a8`) | none | [29729111671](https://github.com/SHA888/motivation-pattern-log/actions/runs/29729111671) / 1 / schedule / 2026-07-20 08:48:18 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W31 | 2026-07-27 | 2026-07-27 06:00 | present (raw+md, metadata consistent); via merged PR #21 (head `72ba012ec221`, merge `b38469cd69b7`) | none | [30254895280](https://github.com/SHA888/motivation-pattern-log/actions/runs/30254895280) / 1 / schedule / 2026-07-27 09:39:44 / success | logs expired (HTTP 410): proximity only | canonical |
| 2026-W32 | 2026-08-03 | 2026-08-03 06:00 | absent | [#23](https://github.com/SHA888/motivation-pattern-log/pull/23) `13ff941ae21ac447abf160f7764f995ddb580ffa` | [30801855315](https://github.com/SHA888/motivation-pattern-log/actions/runs/30801855315) / 1 / schedule / 2026-08-03 09:32:42 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W33 | 2026-08-10 | 2026-08-10 06:00 | absent | [#24](https://github.com/SHA888/motivation-pattern-log/pull/24) `ee49aa084bd2e3a5885c5340c38bbeb79e927508` | [31365430889](https://github.com/SHA888/motivation-pattern-log/actions/runs/31365430889) / 1 / schedule / 2026-08-10 07:20:02 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W34 | 2026-08-17 | 2026-08-17 06:00 | absent | [#25](https://github.com/SHA888/motivation-pattern-log/pull/25) `abaedae15810dbe6c86334a0ee98b1c79041db4a` | [32002669183](https://github.com/SHA888/motivation-pattern-log/actions/runs/32002669183) / 1 / schedule / 2026-08-17 06:41:36 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W35 | 2026-08-24 | 2026-08-24 06:00 | absent | [#26](https://github.com/SHA888/motivation-pattern-log/pull/26) `1768a05cc279ea9b46ca851ab5abe3f392a9f056` | [32698506342](https://github.com/SHA888/motivation-pattern-log/actions/runs/32698506342) / 1 / schedule / 2026-08-24 06:43:52 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W36 | 2026-08-31 | 2026-08-31 06:00 | absent | [#27](https://github.com/SHA888/motivation-pattern-log/pull/27) `b7115ba9be63521490ca7d8db103af1c76d47d7f` | [33391850940](https://github.com/SHA888/motivation-pattern-log/actions/runs/33391850940) / 1 / schedule / 2026-08-31 12:27:30 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W37 | 2026-09-07 | 2026-09-07 06:00 | absent | [#29](https://github.com/SHA888/motivation-pattern-log/pull/29) `c4b3075981643c6b51029da1305d302abef78ca0` | [34116243659](https://github.com/SHA888/motivation-pattern-log/actions/runs/34116243659) / 1 / schedule / 2026-09-07 11:21:59 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W38 | 2026-09-14 | 2026-09-14 06:00 | absent | [#30](https://github.com/SHA888/motivation-pattern-log/pull/30) `a7d38e59545df5a907e4165c5a12119f9b271cb4` | [34838665618](https://github.com/SHA888/motivation-pattern-log/actions/runs/34838665618) / 1 / schedule / 2026-09-14 11:31:47 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W39 | 2026-09-21 | 2026-09-21 06:00 | absent | [#31](https://github.com/SHA888/motivation-pattern-log/pull/31) `c3664b25bbd5fdcd352b9378d3dced5cd2a1e696` | [35595767342](https://github.com/SHA888/motivation-pattern-log/actions/runs/35595767342) / 1 / schedule / 2026-09-21 11:45:29 / success | logs expired (HTTP 410): proximity only | pending (not canonical) |
| 2026-W40 | 2026-09-28 | 2026-09-28 06:00 | absent | none | [36423381227](https://github.com/SHA888/motivation-pattern-log/actions/runs/36423381227) / 1 / schedule / 2026-09-28 12:40:49 / failure | log names `2026-W40-raw.json` | missing (no canonical pair, no pending PR found) |
| 2026-W41 | 2026-10-05 | 2026-10-05 06:00 | absent | none | [37316197667](https://github.com/SHA888/motivation-pattern-log/actions/runs/37316197667) / 1 / schedule / 2026-10-05 13:21:45 / failure | log names `2026-W41-raw.json` | missing (no canonical pair, no pending PR found) |
| 2026-W42 | 2026-10-12 | 2026-10-12 06:00 | absent | none | [38261086174](https://github.com/SHA888/motivation-pattern-log/actions/runs/38261086174) / 1 / schedule / 2026-10-12 14:11:21 / failure | log names `2026-W42-raw.json` | missing (no canonical pair, no pending PR found) |
| 2026-W43 | 2026-10-19 | 2026-10-19 06:00 | absent | [#33](https://github.com/SHA888/motivation-pattern-log/pull/33) `f63dabd1fd548b3f52d4505a9d1112ee61124ee6` | [39247767036](https://github.com/SHA888/motivation-pattern-log/actions/runs/39247767036) / 1 / schedule / 2026-10-19 11:52:18 / success | log names `2026-W43-raw.json` | pending (not canonical) |
| 2026-W44 | 2026-10-26 | 2026-10-26 06:00 | absent | [#34](https://github.com/SHA888/motivation-pattern-log/pull/34) `07449f884a23c8ca79f0c14cf2066303d7c6c124` | [40319965087](https://github.com/SHA888/motivation-pattern-log/actions/runs/40319965087) / 1 / schedule / 2026-10-26 12:06:10 / success | log names `2026-W44-raw.json` | pending (not canonical) |
| 2026-W45 | 2026-11-02 | 2026-11-02 06:00 | absent | [#37](https://github.com/SHA888/motivation-pattern-log/pull/37) `e8298166f904c09bd5493412409d6fa39ec19d0c` | [41462961121](https://github.com/SHA888/motivation-pattern-log/actions/runs/41462961121) / 1 / schedule / 2026-11-02 14:32:43 / success | log names `2026-W45-raw.json` | pending (not canonical) |
| 2026-W46 | 2026-11-09 | 2026-11-09 06:00 | absent | [#38](https://github.com/SHA888/motivation-pattern-log/pull/38) `59a7baddda774b0ea9840143ab77297470eb5d78` | [42639531701](https://github.com/SHA888/motivation-pattern-log/actions/runs/42639531701) / 1 / schedule / 2026-11-09 14:56:08 / success | log names `2026-W46-raw.json` | pending (not canonical) |
| 2026-W47 | 2026-11-16 | 2026-11-16 06:00 | absent | [#39](https://github.com/SHA888/motivation-pattern-log/pull/39) `7a9bd73e28800a3f08b67ba5650785ee845a77d2` | [43886773168](https://github.com/SHA888/motivation-pattern-log/actions/runs/43886773168) / 1 / schedule / 2026-11-16 14:32:20 / success | log names `2026-W47-raw.json` | pending (not canonical) |
| 2026-W48 | 2026-11-23 | 2026-11-23 06:00 | absent | [#40](https://github.com/SHA888/motivation-pattern-log/pull/40) `9ccce2a65c4c2c1712c5585dfaf431b4864aa27d` | [45224276482](https://github.com/SHA888/motivation-pattern-log/actions/runs/45224276482) / 1 / schedule / 2026-11-23 17:08:08 / success | log names `2026-W48-raw.json` | pending (not canonical) |
| 2026-W49 | 2026-11-30 | 2026-11-30 06:00 | absent | [#41](https://github.com/SHA888/motivation-pattern-log/pull/41) `c099d24651eadbcaf6651109865447fe39af0c9b` | [46480467530](https://github.com/SHA888/motivation-pattern-log/actions/runs/46480467530) / 1 / schedule / 2026-11-30 18:05:31 / success | log names `2026-W49-raw.json` | pending (not canonical) |
| 2026-W50 | 2026-12-07 | 2026-12-07 06:00 | absent | [#44](https://github.com/SHA888/motivation-pattern-log/pull/44) `c53adae9bd07198b9d0b290b926c0ceaeb29b499` | [47887917324](https://github.com/SHA888/motivation-pattern-log/actions/runs/47887917324) / 1 / schedule / 2026-12-07 18:12:41 / success | log names `2026-W50-raw.json` | pending (not canonical) |
| 2026-W51 | 2026-12-14 | 2026-12-14 06:00 | absent | [#45](https://github.com/SHA888/motivation-pattern-log/pull/45) `af293d652cfb313e921bfe1c0caac02c3481c7a1` | [49427053603](https://github.com/SHA888/motivation-pattern-log/actions/runs/49427053603) / 1 / schedule / 2026-12-15 00:13:37 / success | log names `2026-W51-raw.json` | pending (not canonical) |
| 2026-W52 | 2026-12-21 | 2026-12-21 06:00 | absent | [#46](https://github.com/SHA888/motivation-pattern-log/pull/46) `a2f3557a7f8f6e6c8c43818ce5a19b63ed494502` | [50816864838](https://github.com/SHA888/motivation-pattern-log/actions/runs/50816864838) / 1 / schedule / 2026-12-21 13:59:57 / success | log names `2026-W52-raw.json` | pending (not canonical); current partial ISO week |

Summary as of the snapshot:

| Category | Weeks | Count |
|---|---|---:|
| Canonical pair on pinned main | W21–W31 | 11 |
| Pending digest PR (not canonical) | W32–W39, W43–W52 | 18 |
| No canonical pair and no pending PR found | W40, W41, W42 | 3 |
| Elapsed Monday schedule opportunities in range | W21–W52 | 32 |
| Completed calendar weeks in range | W21–W51 | 31 |

- **W52** (Monday 2026-12-21) is the current, partial ISO week. Its scheduled run
  has happened and its output is pending in PR #46. It is counted as an elapsed
  schedule opportunity, not as a completed week.
- **W53** (Monday 2026-12-28) is a valid ISO week for 2026. It is not yet due and is
  outside this inventory.
- **W40–W42.** Not finding a PR is not proof that no fetch happened or that a raw
  artifact never existed (see section 4).
- **Drift check:** none. The open PR set and the held-PR heads match the handoff
  baseline.

## 3. Archive metadata (aggregate fields only)

### 3.1 Canonical W21–W31 on pinned main

CLI summary for `--start 2026-W21 --end 2026-W52` against the pinned `signals/`:
`expected_weeks` 32. Pairs: `present` 11, `missing` 21, `raw_only` 0,
`markdown_only` 0, `invalid` 0. `metadata_consistent` 11. `all_expected_pairs_present`
false. `source_coverage` "unknown".

| Week | Raw blob | Markdown blob | fetched_at (UTC) | UTC ISO week | reported_nonempty_sources | total_fetched | new_signals | Metadata |
|---|---|---|---|---|---:|---:|---:|---|
| 2026-W21 | `84cb77166a44` | `1d4d72cf2849` | 2026-05-18T12:18:19.642648+00:00 | 2026-W21 | 7 | 167 | 167 | consistent |
| 2026-W22 | `5951d4029aed` | `f0ff9134c5d4` | 2026-05-25T07:33:57.391982+00:00 | 2026-W22 | 7 | 167 | 121 | consistent |
| 2026-W23 | `905231fec5a9` | `4ce60e932f80` | 2026-06-01T07:45:38.193348+00:00 | 2026-W23 | 7 | 170 | 119 | consistent |
| 2026-W24 | `ecd04e3e1239` | `dca5f51c9a5b` | 2026-06-08T07:42:00.236950+00:00 | 2026-W24 | 7 | 168 | 124 | consistent |
| 2026-W25 | `8e37891c98cd` | `891f911ee2ce` | 2026-06-15T07:58:27.352164+00:00 | 2026-W25 | 7 | 170 | 129 | consistent |
| 2026-W26 | `e30aa2308d8a` | `4cc0f99b8742` | 2026-06-22T08:00:38.261678+00:00 | 2026-W26 | 6 | 120 | 102 | consistent |
| 2026-W27 | `ef6aa13426ce` | `4b1f988a3865` | 2026-06-29T07:42:10.603959+00:00 | 2026-W27 | 7 | 158 | 147 | consistent |
| 2026-W28 | `c8492bad22b0` | `1d079b1bfa34` | 2026-07-06T07:32:29.949468+00:00 | 2026-W28 | 6 | 120 | 77 | consistent |
| 2026-W29 | `cfa1139f6919` | `54873926bd58` | 2026-07-13T08:58:05.437402+00:00 | 2026-W29 | 7 | 161 | 140 | consistent |
| 2026-W30 | `7aa2ef71d540` | `e64aad6e9519` | 2026-07-20T08:48:28.079457+00:00 | 2026-W30 | 7 | 165 | 152 | consistent |
| 2026-W31 | `718f98397bcf` | `9cc17cc07f2d` | 2026-07-27T09:39:55.208257+00:00 | 2026-W31 | 7 | 170 | 160 | consistent |

Each canonical pair entered main through a merged `digest/2026-Www` PR, listed in
section 2.

### 3.2 Pending digest PR snapshots (not canonical)

These values come from read-only pinned head snapshots. They are not on main and
are not canonical.

| Week | PR | Head | Raw blob | Markdown blob | Pair | fetched_at (UTC) | UTC ISO week | reported_nonempty_sources | total_fetched | new_signals | Metadata |
|---|---|---|---|---|---|---|---|---:|---:|---:|---|
| 2026-W32 | #23 | `13ff941ae21a` | `6150946e7b80` | `06d9a57b6ff5` | present | 2026-08-03T09:32:59.058113+00:00 | 2026-W32 | 7 | 165 | 160 | consistent |
| 2026-W33 | #24 | `ee49aa084bd2` | `cf8762c46407` | `f24fcc5a3e71` | present | 2026-08-10T07:20:14.480643+00:00 | 2026-W33 | 7 | 162 | 150 | consistent |
| 2026-W34 | #25 | `abaedae15810` | `3f0e1787d889` | `b4f583823813` | present | 2026-08-17T06:41:45.980989+00:00 | 2026-W34 | 7 | 164 | 156 | consistent |
| 2026-W35 | #26 | `1768a05cc279` | `ffc2d1d607e9` | `82fb4a0f4eaf` | present | 2026-08-24T06:44:02.731692+00:00 | 2026-W35 | 7 | 170 | 163 | consistent |
| 2026-W36 | #27 | `b7115ba9be63` | `2f01c8275624` | `4ce3939c67f2` | present | 2026-08-31T12:27:41.606489+00:00 | 2026-W36 | 7 | 170 | 165 | consistent |
| 2026-W37 | #29 | `c4b307598164` | `0cabec425292` | `213e4bafe7b5` | present | 2026-09-07T11:22:09.345231+00:00 | 2026-W37 | 7 | 168 | 162 | consistent |
| 2026-W38 | #30 | `a7d38e59545d` | `7f063f20a216` | `b8b748035817` | present | 2026-09-14T11:31:58.301746+00:00 | 2026-W38 | 7 | 170 | 164 | consistent |
| 2026-W39 | #31 | `c3664b25bbd5` | `a18bff0b74fd` | `75ac315cb73c` | present | 2026-09-21T11:45:38.579897+00:00 | 2026-W39 | 7 | 170 | 167 | consistent |
| 2026-W43 | #33 | `f63dabd1fd54` | `f5183b3d2d24` | `00eedf4ac56d` | present | 2026-10-19T11:53:59.415837+00:00 | 2026-W43 | 7 | 170 | 170 | consistent |
| 2026-W44 | #34 | `07449f884a23` | `b491d15ce159` | `37c956293d27` | present | 2026-10-26T12:08:02.912325+00:00 | 2026-W44 | 7 | 170 | 170 | consistent |
| 2026-W45 | #37 | `e8298166f904` | `58c392934fb9` | `3dc189b9a325` | present | 2026-11-02T14:32:51.737821+00:00 | 2026-W45 | 7 | 170 | 170 | consistent |
| 2026-W46 | #38 | `59a7baddda77` | `4bf6b5fc69c2` | `ef090124ece7` | present | 2026-11-09T14:56:16.469708+00:00 | 2026-W46 | 6 | 120 | 120 | consistent |
| 2026-W47 | #39 | `7a9bd73e2880` | `40f7eef7661b` | `b04ac2a763d6` | present | 2026-11-16T14:32:29.080761+00:00 | 2026-W47 | 7 | 164 | 164 | consistent |
| 2026-W48 | #40 | `9ccce2a65c4c` | `de9d2d9de05f` | `5b42eafc0589` | present | 2026-11-23T17:08:18.512665+00:00 | 2026-W48 | 7 | 170 | 170 | consistent |
| 2026-W49 | #41 | `c099d24651ea` | `5198184e46b9` | `5755c7f121c4` | present | 2026-11-30T18:05:40.506972+00:00 | 2026-W49 | 6 | 120 | 120 | consistent |
| 2026-W50 | #44 | `c53adae9bd07` | `0800cccf7ca2` | `41c47b54d077` | present | 2026-12-07T18:12:50.656294+00:00 | 2026-W50 | 6 | 120 | 120 | consistent |
| 2026-W51 | #45 | `af293d652cfb` | `a98a3e0f2f89` | `c22b117abf60` | present | 2026-12-15T00:13:47.187123+00:00 | 2026-W51 | 6 | 120 | 120 | consistent |
| 2026-W52 | #46 | `a2f3557a7f8f` | `d40f82234169` | `c64a05150b05` | present | 2026-12-21T14:00:15.502455+00:00 | 2026-W52 | 8 | 190 | 190 | consistent |

In every one of the 29 archives, the `week` field equals the filename and the
UTC ISO week of `fetched_at`. Also in every archive, `new_signals == len(signals)`
and `new_signals <= total_fetched`. These are internal consistency checks only.
They do not verify content or coverage.

### 3.3 What the legacy `sources_scanned` count means

In the pinned `fetch_signals.py`, `fetch_source()` returns an empty list in three
situations: after a request failure (with a `WARN` line on stderr), after a parse
exception (with a `WARN` line), or when a feed parses with zero entries. `main()`
then increments `sources_ok` only when the list is nonempty, and writes that number
as `sources_scanned`.

The archived field therefore counts **sources that returned a nonempty list**. That
is why the audit CLI reports it as `reported_nonempty_sources`. From the archive
alone, it cannot tell a failed source from a successful-but-empty one. The
archive also records neither the number of sources attempted nor the configured
denominator; the configured denominator is evidenced separately by code (section
3.4).

`draft_digest.py` passes this number to the model as "Sources scanned". That
wording is not evidence of full source coverage. This stage does not change it.

A higher or lower count does not mean better or worse quality, representative
coverage, a complete time window, or more or fewer real-world events. Distinct IDs
are not distinct events. Source-level bias, retention and timestamp semantics
remain unknown. From the archive alone, **coverage, actual attempts,
successful-empty sources and failed sources are unknown, and the denominator is
not recorded.**

### 3.4 Run-log corroboration where logs survive (W40–W52)

Job logs for W40–W52 are still retrievable. In each one, the fetcher wrote:
- a summary line `N/M sources OK`;
- one `INFO: [source] k entries` line per source it processed.

The pinned fetcher writes warnings in two distinct forms, and they are counted
separately below:

- **Source-fetch warnings**, `WARN [<source>]: …`, written by `fetch_source()`
  when a request or a feed parse raises an exception. These concern collection
  from a source.
- **Archive-read warnings**, `WARN: could not read <file>: …`, written by
  `load_seen_ids()` when a local `signals/*.json` file cannot be read or parsed
  while building the set of previously seen IDs. These concern the repository
  checkout, not any source.

Only counts were extracted. No source names, URLs or error text were copied:

| Week | Run / job | Log "sources OK" | Per-source lines | Per-source lines with 0 entries | Source-fetch warnings | Archive-read warnings (file named) |
|---|---|---|---:|---:|---:|---:|
| 2026-W40 | 36423381227 / job 108931325318 | 7/8 | 8 | 1 | 1 | 1 (`2026-W40-raw.json`) |
| 2026-W41 | 37316197667 / job 111783444031 | 7/8 | 8 | 1 | 1 | 1 (`2026-W41-raw.json`) |
| 2026-W42 | 38261086174 / job 114851454525 | 7/8 | 8 | 1 | 1 | 1 (`2026-W42-raw.json`) |
| 2026-W43 | 39247767036 / job 118043792209 | 7/8 | 8 | 1 | 1 | 1 (`2026-W43-raw.json`) |
| 2026-W44 | 40319965087 / job 121562081665 | 7/8 | 8 | 1 | 1 | 1 (`2026-W44-raw.json`) |
| 2026-W45 | 41462961121 / job 125336415949 | 7/8 | 8 | 1 | 1 | 1 (`2026-W45-raw.json`) |
| 2026-W46 | 42639531701 / job 129236594949 | 6/8 | 8 | 2 | 1 | 1 (`2026-W46-raw.json`) |
| 2026-W47 | 43886773168 / job 133366926777 | 7/8 | 8 | 1 | 1 | 1 (`2026-W47-raw.json`) |
| 2026-W48 | 45224276482 / job 137866466329 | 7/8 | 8 | 1 | 1 | 1 (`2026-W48-raw.json`) |
| 2026-W49 | 46480467530 / job 142066079631 | 6/8 | 8 | 2 | 1 | 1 (`2026-W49-raw.json`) |
| 2026-W50 | 47887917324 / job 146869934137 | 6/8 | 8 | 2 | 2 | 1 (`2026-W50-raw.json`) |
| 2026-W51 | 49427053603 / job 152142048817 | 6/8 | 8 | 2 | 2 | 1 (`2026-W51-raw.json`) |
| 2026-W52 | 50816864838 / job 156829048778 | 8/8 | 8 | 0 | 0 | 1 (`2026-W52-raw.json`) |

**Warnings.**
- **Archive-read warnings.** Each retained log has exactly one, and it names that
  run's own output file. The workflow step opens that file with a shell redirect
  (`> "../signals/<week>-raw.json"`) before `fetch_signals.py` runs. The
  fetcher's `load_seen_ids()` then globs `signals/*.json` and finds the new,
  still-empty file. The warning is consistent with that sequence; this inference
  comes from the code and workflow text, not from a separate diagnostic. It
  concerns no source, and it is not counted in the source columns.
- **Source-fetch warnings.** There are 0 to 2 per run. Each marks a request or
  parse exception for one source in that run.

**Agreement with the archive.** For W43–W52, the log's numerator equals the
archived `sources_scanned` of the pending snapshot. This is consistent but not
independent, because both come from the same counter.

**Configured denominator versus actual attempts.**
- **Configured denominator: 8.** This is evidenced by code. The fetcher blob
  `1a9b618` at every weekly-digest run head from `bc5c494` (2026-05-18) through
  `2688bec` defines 8 `SOURCES` entries and loops over all of them.
- **W40–W52 attempts.** Each retained log has 8 per-source lines and an `N/8`
  summary. That is direct evidence that the fetcher processed 8 sources in each of
  these runs.
- **W21–W39 attempts.** The logs have expired, so actual attempts and per-source
  outcomes are **unknown**. The code would have attempted 8, but no surviving
  record shows what happened.
- **Coverage remains unknown for every week.** Processing 8 configured sources is
  not complete coverage of any wider population, and it is not evidence about
  real-world events.
- **Today's list is not a substitute.** The configured list at today's head must
  not be used for runs whose code was not checked; the run-head check above is
  what supports the figure 8.

**Failure vs empty in the logs.** A source-fetch warning marks a request or parse
exception. A zero-entry line without a matching source-fetch warning could be a
feed that really was empty, or a parse that yielded no entries without raising
(the parser is lenient). The logs cannot tell these apart.

**Retention.** These states exist only in time-limited logs, not in the archive.
They will become unavailable when the logs expire.

## 4. Schedule and failure observations

### 4.1 W40–W42 failures

| Expected Monday | Run | Attempt | Event | run_started_at (UTC) | Steps (jobs API) | Logged error category |
|---|---|---|---|---|---|---|
| 2026-09-28 (W40) | [36423381227](https://github.com/SHA888/motivation-pattern-log/actions/runs/36423381227) | 1 | schedule | 2026-09-28 12:40:49 | Fetch signals success; Draft digest failure; Open PR skipped | `BadRequestError`, HTTP 400 `invalid_request_error`, "credit balance is too low" |
| 2026-10-05 (W41) | [37316197667](https://github.com/SHA888/motivation-pattern-log/actions/runs/37316197667) | 1 | schedule | 2026-10-05 13:21:45 | same | same |
| 2026-10-12 (W42) | [38261086174](https://github.com/SHA888/motivation-pattern-log/actions/runs/38261086174) | 1 | schedule | 2026-10-12 14:11:21 | same | same |

- **Error category.** This was freshly confirmed from the retained job logs of all
  three runs during this snapshot.
- **Where the raw files went.** The fetch step wrote `signals/2026-W4x-raw.json`
  inside the runner. The run then failed before PR creation, and it uploaded no
  artifact (the artifacts API returns 0 for each run).
- **What this means.** The raw output existed transiently on the runner. It was
  never persisted anywhere this audit can reach, and it is not reconstructed or
  backfilled here.
- **Fetch-step success** means only that the step exited zero. It does not mean
  every source succeeded.

### 4.2 Observed start vs nominal schedule (scheduled runs)

| Week | Run | Event | Nominal (UTC) | Observed run_started_at (UTC) | Observed difference |
|---|---|---|---|---|---|
| 2026-W21 | 26019403054 | schedule | 2026-05-18 06:00 | 2026-05-18 07:22:59 | +1h22m |
| 2026-W22 | 26389095660 | schedule | 2026-05-25 06:00 | 2026-05-25 07:33:47 | +1h33m |
| 2026-W23 | 26741971256 | schedule | 2026-06-01 06:00 | 2026-06-01 07:45:26 | +1h45m |
| 2026-W24 | 27123105965 | schedule | 2026-06-08 06:00 | 2026-06-08 07:41:48 | +1h41m |
| 2026-W25 | 27532235222 | schedule | 2026-06-15 06:00 | 2026-06-15 07:58:16 | +1h58m |
| 2026-W26 | 27938182857 | schedule | 2026-06-22 06:00 | 2026-06-22 08:00:27 | +2h00m |
| 2026-W27 | 28356430869 | schedule | 2026-06-29 06:00 | 2026-06-29 07:41:59 | +1h41m |
| 2026-W28 | 28775309610 | schedule | 2026-07-06 06:00 | 2026-07-06 07:32:17 | +1h32m |
| 2026-W29 | 29237291900 | schedule | 2026-07-13 06:00 | 2026-07-13 08:57:54 | +2h57m |
| 2026-W30 | 29729111671 | schedule | 2026-07-20 06:00 | 2026-07-20 08:48:18 | +2h48m |
| 2026-W31 | 30254895280 | schedule | 2026-07-27 06:00 | 2026-07-27 09:39:44 | +3h39m |
| 2026-W32 | 30801855315 | schedule | 2026-08-03 06:00 | 2026-08-03 09:32:42 | +3h32m |
| 2026-W33 | 31365430889 | schedule | 2026-08-10 06:00 | 2026-08-10 07:20:02 | +1h20m |
| 2026-W34 | 32002669183 | schedule | 2026-08-17 06:00 | 2026-08-17 06:41:36 | +0h41m |
| 2026-W35 | 32698506342 | schedule | 2026-08-24 06:00 | 2026-08-24 06:43:52 | +0h43m |
| 2026-W36 | 33391850940 | schedule | 2026-08-31 06:00 | 2026-08-31 12:27:30 | +6h27m |
| 2026-W37 | 34116243659 | schedule | 2026-09-07 06:00 | 2026-09-07 11:21:59 | +5h21m |
| 2026-W38 | 34838665618 | schedule | 2026-09-14 06:00 | 2026-09-14 11:31:47 | +5h31m |
| 2026-W39 | 35595767342 | schedule | 2026-09-21 06:00 | 2026-09-21 11:45:29 | +5h45m |
| 2026-W40 | 36423381227 | schedule | 2026-09-28 06:00 | 2026-09-28 12:40:49 | +6h40m |
| 2026-W41 | 37316197667 | schedule | 2026-10-05 06:00 | 2026-10-05 13:21:45 | +7h21m |
| 2026-W42 | 38261086174 | schedule | 2026-10-12 06:00 | 2026-10-12 14:11:21 | +8h11m |
| 2026-W43 | 39247767036 | schedule | 2026-10-19 06:00 | 2026-10-19 11:52:18 | +5h52m |
| 2026-W44 | 40319965087 | schedule | 2026-10-26 06:00 | 2026-10-26 12:06:10 | +6h06m |
| 2026-W45 | 41462961121 | schedule | 2026-11-02 06:00 | 2026-11-02 14:32:43 | +8h32m |
| 2026-W46 | 42639531701 | schedule | 2026-11-09 06:00 | 2026-11-09 14:56:08 | +8h56m |
| 2026-W47 | 43886773168 | schedule | 2026-11-16 06:00 | 2026-11-16 14:32:20 | +8h32m |
| 2026-W48 | 45224276482 | schedule | 2026-11-23 06:00 | 2026-11-23 17:08:08 | +11h08m |
| 2026-W49 | 46480467530 | schedule | 2026-11-30 06:00 | 2026-11-30 18:05:31 | +12h05m |
| 2026-W50 | 47887917324 | schedule | 2026-12-07 06:00 | 2026-12-07 18:12:41 | +12h12m |
| 2026-W51 | 49427053603 | schedule | 2026-12-14 06:00 | 2026-12-15 00:13:37 | +18h13m |
| 2026-W52 | 50816864838 | schedule | 2026-12-21 06:00 | 2026-12-21 13:59:57 | +7h59m |

- **What these are.** Observed differences between `run_started_at` and the nominal
  cron time. They are not causal attributions, and not a measured or promised
  service level. A scheduled trigger guarantees neither a timely start nor full
  coverage nor canonical data.
- **Worked examples.**
  - W51's start, 2026-12-15 00:13:37 UTC, is about 18h14m after nominal and on
    Tuesday (UTC). It still falls inside ISO week 2026-W51, and its log names
    `2026-W51-raw.json`.
  - W52 started about 8h after nominal.
- **Week label.** The workflow computes the label from the runner's UTC clock at
  execution. Delays that cross a Sunday/Monday or ISO-year boundary could therefore
  shift the label, though no such case is observed in this range.
- **Durations.** Completion durations are not derived from `updated_at`.

### 4.3 Runs before and at W21

The first four scheduled runs (2026-04-27 to 2026-05-18 07:22) failed. The run at
`7e28a63` predates `scripts/fetch_signals.py` (absent from that tree). The
canonical W21 archive (`fetched_at` 2026-05-18T12:18:19Z) was recorded 15 seconds
after the manual `workflow_dispatch` run
[26032977819](https://github.com/SHA888/motivation-pattern-log/actions/runs/26032977819)
started (12:18:04 UTC, success, attempt 1). That run is an **unconfirmed candidate
producer** of the W21 archive. Its logs have expired, and no retained record names
its output file. Timing and outcome make it a candidate, but they do not establish
identity.

Two other runs started in the W21 window:
- scheduled run 26019403054 (07:22:59 UTC, failure);
- manual run 26032849778 (12:15:21 UTC, failure).

The producer of the canonical W21 archive is therefore not established. In
particular, this audit does not claim that W21 came from a manual rather than a
scheduled run.

## 5. Limitations

- **Canonical status** comes from the pinned main tree. Pending PR snapshots are
  not canonical, and their content has not been reviewed.
- **Missing PR evidence.** Not finding a PR or artifact does not prove that a fetch
  never happened. W40–W42 raw files existed only transiently on the runner.
- **No coverage claim.** Per-source attempt, success, successful-empty and failure
  states are not in the archive schema. Historical denominators cannot be rebuilt
  from aggregates. The configured count of 8 comes from run-head code. Actual
  attempts are evidenced only for W40–W52, and coverage is unknown throughout. No coverage percentage is computed, and no archive is described
  as having complete sources.
- **Run-to-week identity** for W21–W39 is proximity only, because the logs have
  expired. The W21 manual run is an unconfirmed candidate producer.
- **Content not inspected.** The Markdown digests are read only to confirm they are
  readable, nonempty UTF-8. Their analytical content is not audited.
- **Path checks are point-in-time.** The CLI checks the archive path once, before
  reading. A path changed by another process while the audit runs is out of scope.

## 6. Prospective design recommendation (not implemented)

**Recommendation only.** If the owner later authorizes it in a separate stage,
future collection records could keep a separate per-source, per-run availability
record alongside each raw archive. It would hold:

- one state per configured source: attempted, nonempty, successful-empty, failed,
  or unknown;
- the actual UTC observation timestamp of each attempt;
- provenance of the source configuration (for example, the blob SHA of the source
  list in effect for that run).

Such a record would make missingness auditable going forward. It cannot recover
historical states: those were never persisted, and the expired logs cannot be
recovered.

This report recommends no new sources, no increased collection, no scheduling or
retry changes, no collection optimization and no change in model use. Any
instrumentation or workflow change needs separate owner authorization.
