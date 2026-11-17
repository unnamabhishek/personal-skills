# RFC-1 supporting audit: canonical skill catalog

Date: 2026-11-17. Supports [RFC-1](1_rfc_explicit_skill_management_commands.md).

## Scope and evidence

The live GitHub `main` branch and local HEAD were both `60cf199e1b0e51735be77d536be9b01aa5dd499c` when inspected. This audit inventories committed files at that revision, not arbitrary installed global folders. The [complete inventory](1_rfc_skill_catalog_inventory.json) records every logical ID, declared name, description, instruction hash, and duplicate-name group. It includes hidden bundled `.system` entries because they are part of the repository even if a particular harness does not discover them.

- **45 top-level packages; 391 committed skill instructions.** The `vibe` tree contains 347 instructions including its root, of which 346 are nested.
- **No byte-identical instruction-file pairs.** This does not establish semantic uniqueness or deduplicate assets/scripts.
- **One pair becomes identical after normalizing quotation marks and whitespace:** the two `create-plan` instructions. Direct diff shows four lines differing only in quote typography.
- **Five repeated declared-name groups:** `create-plan`, `skill-creator`, `docx`, `pdf`, and `pymc-bayesian-modeling`. These cover 10 entries and are not all independent duplicate implementations.
- The uncommitted `octocode-rfc-generator` import adds a 392nd local entry and is assessed separately below; it is not yet on the audited branch.

Method: enumerate Git-tracked instruction files; extract declared names/descriptions; hash exact and typography-normalized instructions; inspect same-name groups; screen workflow descriptions for overlapping jobs; read workflows and relevant sections for the groups below. This is a catalog and instruction audit, not execution of every helper or exhaustive proof that all domain skills are semantically distinct. Entries outside reviewed groups remain subject to capability-owner review before the curated catalog is approved. Lexical similarity is evidence for review, never an automatic deletion rule.

In tables, `B/` means `skills/vibe/bundled/skills/`. Bare top-level names mean `skills/<name>/`. Proposed canonical choices are design recommendations; no skill has been removed, renamed, or merged by this audit.

## Confirmed collision and alias findings

| Entries | Evidence | Proposed disposition |
|---|---|---|
| `create-plan`, `B/create-plan` | Same name, description, workflow, and output; only quote typography differs. | Keep top-level `create-plan`; retire the bundled invocation and redirect references to the canonical logical ID. |
| `B/.system/skill-creator`, `B/skill-creator` | Same name and core skill-authoring workflow, with Codex vs Claude wording and Codex UI metadata differences. | One shared skill-authoring workflow with harness-specific reference sections. Preserve required helper scripts; test both harness adapters. |
| `B/docx`, `B/document-skills/docx` | Same name and OOXML/redlining workflow. The document-skills variant additionally recommends scientific diagrams by default. | One DOCX entry with explicit output modes. Diagram generation should follow the task, not which duplicate happened to load. Reconcile asset/script and provenance differences before merging. |
| `B/pdf`, `B/document-skills/pdf` | Same name; one emphasizes rendered layout review, the other extraction, merging, and forms. | One PDF entry with layout and manipulation modes and shared references. Preserve form helpers and rendering checks. |
| `B/pymc`, `B/pymc-bayesian-modeling` | Both declare `pymc-bayesian-modeling`; the latter explicitly delegates to `../pymc/SKILL.md`. | One Bayesian/PyMC workflow; record the descriptive name as an alias, not a second active entry. Normalize public ID/name in a maintained adaptation. |
| `B/reviewing-code` → `B/code-reviewer` | Explicit compatibility delegation, not a second full review implementation. | Keep redirection in alias metadata; suppress the extra public entry. |
| `B/openai-knowledge` → `B/openai-docs` | Explicit compatibility delegation. | One OpenAI documentation entry plus alias metadata. |
| `B/torch_geometric` → `B/torch-geometric` | Explicit compatibility delegation. | One PyG entry plus underscore alias metadata. |
| `B/modal-labs`, `B/modal` | Modal Labs wrapper disambiguates the cloud platform from UI dialogs and delegates detailed guidance. | Use unambiguous public `modal-labs`; preserve the platform payload as references/dependencies rather than advertising two choices. |
| `B/build-error-resolver` | Conditional adapter: prefers an external agent, then `error-resolver`, then `systematic-debugging`. | Treat as a build-debugging adapter, not an independent general debugger. Preserve its dependency/fallback distinction. |

Instruction evidence: [planning](../../../skills/create-plan/SKILL.md), [bundled planning](../../../skills/vibe/bundled/skills/create-plan/SKILL.md), [DOCX](../../../skills/vibe/bundled/skills/docx/SKILL.md), [alternate DOCX](../../../skills/vibe/bundled/skills/document-skills/docx/SKILL.md), [PDF](../../../skills/vibe/bundled/skills/pdf/SKILL.md), [alternate PDF](../../../skills/vibe/bundled/skills/document-skills/pdf/SKILL.md), [PyMC alias](../../../skills/vibe/bundled/skills/pymc-bayesian-modeling/SKILL.md), [review alias](../../../skills/vibe/bundled/skills/reviewing-code/SKILL.md), [Modal wrapper](../../../skills/vibe/bundled/skills/modal-labs/SKILL.md).

## Workflow consolidation candidates

| Job and entries | Assessment | Recommendation |
|---|---|---|
| RFC writing: `create-rfc` and local `octocode-rfc-generator` | Same user-facing job. Chalk emphasizes review process and one RFC document; Octocode emphasizes evidence, readiness, implementation, and KPI artifacts. | Keep one public `create-rfc` entry with simple and detailed modes. Evaluate Octocode material as a maintained fork/reference source with provenance; do not make users choose two RFC commands. The new import alone does not decide which content is better. |
| Generic review: `B/code-review`, `B/code-reviewer`, `B/code-review-excellence` | All independently claim PR/code review. Differences are tooling, depth, and feedback guidance. The small `code-review` assumes harness helper APIs; `code-reviewer` advertises scripts not behaviorally assessed here. | One public review workflow, with feedback guidance and tool adapters as supporting material. Select actual implementation after exercising helper scripts; names and document length are insufficient quality signals. |
| Cleanup: `unslop`, `B/deslop`, with overlap in `code-style` | `unslop` and `deslop` remove AI-generated clutter; one covers selected code/UI conventions, the other a branch diff. `code-style` is a style policy. | Keep `unslop` with file/diff scope; preserve `code-style` as a clearly distinct style policy or shared reference. |
| Debugging: `B/error-resolver`, `B/systematic-debugging`, `B/debugging-strategies` | All cover root-cause investigation. Replay support, techniques, and staged diagnosis are complementary material within the same broad job. | One general debugging entry; preserve replay and profiling references, plus explicit build/platform adapters. |
| Anomalies: `B/anomaly-detector`, `B/detecting-data-anomalies` | Same outlier investigation and thresholding job. The latter already defers main ownership to the former. | Keep `anomaly-detector`; absorb helper guidance as a reference. |
| Regression: `B/performing-regression-analysis`, `B/regression-analysis-helper` | Same modeling/diagnostic outputs. Existing distinction is task owner vs inline helper. | Keep the former as public owner; retain helper material as a subworkflow/reference. |
| Model explanation: `B/feature-importance-analyzer`, `B/explaining-machine-learning-models`, `B/shap` | First two broadly overlap in trained-model explanation; SHAP is a concrete technique/tool. | One model-explanation entry with SHAP adapter and feature-ranking mode. Do not lose method-specific material. |
| Property testing: `B/property-based-testing`, `B/hypothesis-testing` | Both cover Python Hypothesis; the former additionally supports JS/TS fast-check. | One property-testing entry with language references; clarify that `hypothesis-testing` here is software testing, not statistical hypothesis tests. |
| Word work: `B/doc`, both DOCX entries, `B/docx-comment-reply` | DOC/DOCX creation and layout overlap; threaded comment replies are a specific operation. | One Word workflow with rendering, redlining, and comment-reply modes; preserve operation-specific helpers. |
| Spreadsheets: `excel-automation`, `B/excel-analysis`, `B/spreadsheet`, `B/xlsx` | Broad creation, editing, analysis, and formula operations overlap; automation and rendering dependencies differ. | One spreadsheet entry with file-based and application-automation adapters. Test formula recalculation and preservation before choosing supporting implementations. |
| Charts: `B/creating-data-visualizations`, `B/data-artist`, `B/datavis` | General chart creation plus aesthetic/narrative and web-implementation guidance. | One everyday data-visualization owner; aesthetic guidance and D3/Chart.js become references. Keep scientific figure requirements explicitly specialized. |
| Planning: `create-plan`, `B/writing-plans`, `B/planning-with-files`, `B/speckit-plan` | Concise plan, implementation handoff, persistent task state, and spec-kit artifact generation are not identical, but broad triggers compete. | One planning entry with named output modes. Keep persistent task tracking and spec-kit integration as explicit dependencies rather than mandatory alternatives for every task. |
| Figma: `figma-use`, `B/figma`, `B/figma-implement-design` | Editing the design file and implementing a design in application code are distinct outcomes; generic Figma entry overlaps the latter. | Separate design-file editing from design-to-code. Route generic lookup/setup through shared adapter documentation. |
| Skill discovery: `find-skills`, `B/skill-lookup`, `B/.system/skill-installer`, `interaction-catalog` | External search/install overlap; catalog lookup is local discovery. Some existing instructions install directly into one harness. | Local catalog first; one managed external-import workflow with source adapters. Stage new packages into this repository, audit, then publish; never silently bypass the shared catalog with one-harness installs. |

Representative evidence: [cleanup](../../../skills/unslop/SKILL.md), [alternate cleanup](../../../skills/vibe/bundled/skills/deslop/SKILL.md), [anomaly helper](../../../skills/vibe/bundled/skills/detecting-data-anomalies/SKILL.md), [regression helper](../../../skills/vibe/bundled/skills/regression-analysis-helper/SKILL.md), [property testing](../../../skills/vibe/bundled/skills/property-based-testing/SKILL.md), [Hypothesis](../../../skills/vibe/bundled/skills/hypothesis-testing/SKILL.md), [external skill lookup](../../../skills/vibe/bundled/skills/skill-lookup/SKILL.md).

## Similar names that should not trigger blanket deletion

- `code-qa` answers a scoped code question; `explore-codebase` traces a wider architecture/data flow. Keep clear scope boundaries, with explicit routing for ambiguous requests.
- `total-recall` searches history; `live-recall` watches live activity. These have different time semantics.
- `evals-start` is a dispatcher; `error-discovery`, `write-judge-prompt`, `validate-evaluator`, and `evaluate-rag` perform different evaluation stages/tasks. `deepeval` supplies framework guidance. Do not collapse the entire evaluation suite into one enormous instruction file.
- `twg` is an entry point with company-context adapters. `twg-code-review` adds organizational context; preserve that as an adapter to the canonical review workflow, rather than deleting its integration.
- Scientific database clients for different sources and libraries such as matplotlib, Plotly, and seaborn are distinct dependencies. A generic chart workflow can load them as needed without exposing several generic chart owners.
- Scientific manuscripts, grant proposals, and market reports have materially different outputs. Shared research helpers do not make those jobs duplicates.
- `verification-before-completion` is an evidence-before-claims workflow; `verification-quality-assurance` assumes a specific Claude Flow runtime. Treat runtime integration separately from general policy.

## Machine-local and harness-owned exclusions

`source-command-code-qa` and `source-command-explore-codebase` exist in this machine's shared global directory but are absent from the audited Git branch. They are older migrated wrappers for existing canonical skills. Record explicit retired-name migrations and back them up only when ownership is established; do not import them as new skills or delete arbitrary similarly named directories.

Harness-built-in skills and plugin-provided duplicates, such as system `imagegen`/`openai-docs` or plugin `cyclomatic-complexity`, are outside this branch audit. The status report should surface them where inspectable, but repository tooling cannot claim authority to remove or uniformly control them. Managed-catalog consistency is a narrower guarantee than identical entire harness environments.

## Consolidation rules for implementation

1. One active public workflow per job and output contract. A helper, backend, alias, or dispatcher is recorded as such rather than claiming competing ownership.
2. Unique active public names; stable logical IDs and reviewed capability assignments. Alias records cannot contain independent workflow bodies or point to other aliases.
3. Retain unique references, scripts, assets, and upstream attribution when consolidating. Verify relative links and dependencies. Keep removed versions in Git history; a user should not need a second active workflow to access a useful helper.
4. Do not silently edit upstream-owned snapshots. Use explicitly maintained curated forks/adapters with source revisions and update mappings. Upstream downloads stay in staging; only reviewed selected content enters the active canonical tree.
5. Curate nested bundles as well as top-level links. Linking the entire `vibe` directory exposes nested alternatives in harnesses that recurse. A README preference or generated index alone cannot suppress those entries.
6. Introduce collision validation and a review requirement for new capability owners. Automated name/hash checks can block exact problems; semantic similarity suggestions require human judgment.
7. Approve each consolidation using representative requests and output contracts. These are migration acceptance checks; absent per-skill eval suites remain nonblocking warnings under the owner's policy.

## Remaining review before catalog migration

- Final canonical implementation choices for review, debugging, Word/PDF, and spreadsheet helpers require inspecting/running their dependencies, beyond reading instruction files.
- Record dependency closure for the Vibe runtime before pruning nested entries; unknown references block removal of that entry, not publication of unrelated validated skills.
- Assign ownership/dispositions to remaining scientific and specialized entries from the full inventory. They are screened, not certified unique.
- Resolve new RFC content and preserve the current RFC output convention before retiring either RFC implementation.
- Re-run the inventory at the actual migration commit; this audit is pinned to the observed branch revision and the explicitly noted local import.

## Agent Skills format and legacy command cleanup addendum

The owner requires Agent Skills packages as the sole active workflow format going forward. The [official format specification](https://agentskills.io/specification) was checked on 2026-11-17; RFC Decisions 8 and 9 define validation, cleanup, and migration. This is a proposed migration, not a claim that current packages already conform.

A screening of the pinned branch inventory found **seven declared names outside the proposed lowercase ASCII kebab-case policy**:

- `LQF_Machine_Learning_Expert_Guide`
- `Error Resolver`
- `Excel Analysis`
- `G2 Legend Expert`
- `MCP Integration`
- `torch_geometric`
- `Verification & Quality Assurance`

**Six declared names differ from the package directory:** `error-resolver`, `excel-analysis`, `g2-legend-expert`, `mcp-integration`, `pymc`, and `verification-quality-assurance`. These sets overlap; the counts are not additive. This was a name/identity screening using the recorded inventory, not a full YAML/field-type/reference validation. The existing validator only checks the presence of name/description fields and does not establish Agent Skills compliance.

The branch has three repository compatibility symlinks: `commands/claude/code-qa.md`, `code-style.md`, and `explore-codebase.md`. Their global equivalents in this machine's `.claude/commands/` also resolve to canonical skills. The current `destinations()` function deliberately recreates them during installation, so cleanup alone would be temporary unless installer behavior changes too.

Implementation should retire that legacy output format, update repository instructions/tests, and preserve enough journal history to clean existing machines. Command wrappers with distinct instructions must become reviewed standard skills or merge candidates; no blanket directory deletion or inference from filenames. The two machine-local `source-command-*` wrappers remain migration candidates, not automatic deletion targets.

No cleanup or format migration has been performed by this addendum.

## Source ownership addendum

RFC Decision 10 now separates origin and maintenance. Community-origin/community-maintained skills use simple upstream refresh; community-origin/self-maintained skills retain their upstream and use a reviewed three-way pull. Self-origin/self-maintained skills have no external upstream. All machines install the reviewed shared repository snapshot, independently of these source tags.

Current evidence is incomplete for a universal source registry:

- `inventory/community-skills.json` registers seven top-level community packages. The existing lock records source strings, skill paths, and folder hashes, but these records do not yet provide the proposed uniform immutable upstream commit contract. A tree/content hash must not be mislabeled a Git revision.
- The local Octocode import records reported source `bgauryy/octocode` and upstream instruction path `skills/octocode-rfc-generator/SKILL.md`. Verify that provenance and resolve a source revision before enabling upstream pulls. If its content is integrated into our RFC workflow, tag the result community-origin/self-maintained and retain the upstream baseline for continued reviewed integration.
- `inventory/community-skills.md` explicitly says `create-rfc` was imported from a local installation, with `chalk` attribution but no verified upstream repository. It cannot be classified as locally authored merely because it arrived from this machine. Resolve its upstream, or explicitly adopt maintenance while recording the unresolved historical source.
- Remaining packages, including nested bundled skills, need resolved source/ownership records. Being inside `vibe` or missing from the seven-entry manifest does not establish that a skill is self-authored or has no community origin.

No existing source declarations have been changed or ownership transitions applied by this addendum. The source registry and command enforcement remain proposed implementation work.

### Continuous upstream review for customized skills

Moving a community skill into self-maintenance does not disconnect it from upstream. The proposed pull command retains the last reconciled upstream package, compares new upstream changes with our maintained differences, and prepares a review overview before any canonical edit. Accepted, modified, rejected, and deferred changes are recorded so future pulls preserve our choices and do not repeatedly overwrite or silently skip them. Simple refresh remains limited to community-maintained entries whose payload still matches their recorded baseline.

## Implemented migration — 2026-11-17

The preceding sections record the pre-migration audit and recommendations.
`inventory/skill-policy.json` now records the actual migration decisions:
334 active entries, 35 pending entries, and 22 retired public entry points.
Retired source payloads remain intact. Sixty source-identified packages had
frontmatter normalized for the shared Agent Skills contract; instruction bodies
and assets were preserved. Their original instruction hashes are recorded.
The repository discovery directory and global installer expose only active
leaf packages, preventing a broad bundle link from reintroducing excluded skills.

The owner resolved `create-rfc` to
https://github.com/jerelvelarde/chalk-skills/tree/main/skills/create-rfc
(discovery page: https://skills.rest/skill/create-rfc-jerelvelarde). Its normalized
content matches commit `831619d9a5ddbce077f3433edd88d78d62c5c042`; it is tagged
community-origin/community-maintained and has a verified source lock.
The owner chose `create-rfc` as the RFC workflow and requested removal of
Octocode's source files as well as its installed links. Its package and import
record were removed without creating an archive copy. The one cleanup alias
remains for older installations; no Octocode content was merged into `create-rfc`.

Other unknown imports remain pending; their detailed reasons are in the policy.
Known bundle sources retain their community origin, but the original immutable
baselines must be established before upstream refresh. The migration does not
claim that a URL proves an imported historical revision.

The three repository Claude command aliases were removed. Installation no longer
creates command wrappers. Machine cleanup remains explicit and reversible;
unowned `source-command-*` wrappers are preserved for review. The global
installation is still on its previous development links until an explicit
installation adopts the curated catalog.
