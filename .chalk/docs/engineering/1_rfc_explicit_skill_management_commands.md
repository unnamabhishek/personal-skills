# RFC-1: A canonical skill catalog and repeatable collaboration across machines

Last updated: 2026-11-17

## Status

Accepted for implementation by the repository owner. The command implementation is in the working tree; distribution rollout is pending publication and merge. See the implementation record below for migration limits.

## Review Period

- **Opens:** 2026-11-17
- **Closes:** 2026-11-24 (five business days, excluding weekends).
- **Decision method:** Repository owner approval; the owner can decide earlier.
- **Required reviewer:** Abhishek Unnam, covering the Codex and Claude Code workflows. Review Pi scope if enabling it.
- **Requested feedback:** Canonical workflow choices, the shared distribution branch, contributor publication flow, and installation isolation.

## Summary

Make this repository the shared distribution and contribution point for a curated skill catalog: one canonical public workflow for each job, installed consistently across machines. Five explicit commands install a reviewed branch revision, compare a machine with that revision, publish contributor changes, update registered upstream sources, and clean up legacy installations. Every active skill declares origin and maintenance as separate tags; community-origin skills retain upstream tracking whether maintained upstream or customized here. All active workflows use the Agent Skills package convention; standalone harness command files are migration inputs, not a second distribution format. Missing evals are reported before publication and remain nonblocking, with no override flag.

The objective is to eliminate repeated per-skill installation and independent machine-local copies. Command naming is one part of that change; catalog curation, a common distribution branch, contributor checks, and reproducible installation are equally required.

## Motivation

### Problem Statement

Different machines and contributors currently need to reconstruct which skills to install and which variants to use. Broad bundled catalogs expose several workflows for the same job, so even synchronized bytes can leave people choosing inconsistent instructions.

The current names leave different operations easy to confuse. `make sync` pulls this repository and installs links; `sync-new-skills` imports external local packages; `update-community` downloads upstream snapshots. These are three different sources and directions.

`make check` validates the local catalog and links, without contacting GitHub. It can pass when the entire checkout is behind its branch. It also stops reporting link problems when structural validation fails. A user asking whether pushed changes reached this machine needs both remote comparison and installation diagnosis.

Recent investigation found that `source-command-code-qa` and `source-command-explore-codebase` are older wrappers for canonical skills, but name-based discovery reports them as new packages. `create-rfc` was already linked despite uncertainty about its installation; `octocode-rfc-generator` existed outside the repository before import. These examples show why directory existence alone is insufficient.

### Why Now

The audited branch `main` at `60cf199e1b0e51735be77d536be9b01aa5dd499c` has **45 top-level packages and 391 skill instructions**. The uncommitted Octocode import brings this machine to 46 packages and 392 instructions. The [catalog audit](1_rfc_skill_catalog_audit.md) finds five repeated declared-name groups, one typography-only duplicate pair, and overlapping workflows across review, debugging, documents, planning, and analysis. Its [full inventory](1_rfc_skill_catalog_inventory.json) distinguishes branch content from local additions.

Adding publication automation without defining verification would exaggerate what existing checks prove: on 2026-11-17, all 392 locally discovered `SKILL.md` directories had only `.gitkeep` under adjacent `evals/` directories. This observation concerns the repository's eval convention, not upstream tests elsewhere. The existing 35 tests exercise synchronization tooling, not all skill behavior.

### Goals and Non-Goals

**Goals:**

- Bootstrap each machine once, then install all approved skills with one command instead of individual package installs.
- Give every job one canonical public workflow, retaining distinct specialties and useful helpers without competing generic entries.
- Standardize active packages on Agent Skills and retire redundant legacy command representations through an explicit cleanup command.
- Require a resolvable source and maintenance owner for every skill, and derive permitted update/publication operations from that ownership.
- Install the same committed catalog from the shared distribution branch across machines.
- Let contributors make changes on branches and publish through consistent local and CI checks.
- Make each command's source, destination, and side effects obvious.
- Identify missing packages and installed content that differs from a freshly observed branch revision.
- Report structural checks and evaluation coverage separately.
- Warn about missing evals before publication, without an approval prompt or bypass flag.
- Preserve canonical files, provenance, backups, selected harnesses, and unrelated local work.

**Non-goals:**

- Building a fleet-management service, SSH orchestration, or automatic learning. Existing provisioning/schedulers may invoke the install command explicitly.
- Proving that a running harness has refreshed its cached skill picker.
- Installing plugins, credentials, connectors, or skill runtime dependencies.
- A universal behavioral eval runner or automatic semantic deduplication. Catalog ownership and consolidations are reviewed decisions.
- Importing every global skill folder during publication.

## Detailed Design

### Architecture Overview

Introduce a repository-local `./skillsctl` entry point backed by the existing Python tooling. Keep Make targets working during migration. Separate the authoring checkout from a machine's installed committed revision, and introduce an explicit canonical-workflow policy. Installation snapshots are derived Git worktrees, not independently maintained sources. This is a larger change than renaming Make targets and must ship incrementally.

```mermaid
flowchart LR
    A[Contributor checkout] -->|publish-to-repo| T[Topic branch]
    T -->|review and CI| B[Shared distribution branch]
    B -->|install-from-repo| M1[Machine A pinned worktree]
    B -->|install-from-repo| M2[Machine B pinned worktree]
    M1 --> H1[Selected harness links]
    M2 --> H2[Selected harness links]
    U[Community sources] -->|stage and curate| A
    B -. check-installed .-> M1
    B -. check-installed .-> M2
```

### API / Interface Changes

| Proposed command | Source and destination | Effects |
|---|---|---|
| `./skillsctl install-from-repo` | Shared distribution branch → pinned machine worktree → selected harnesses | Fetch, validate candidate and canonical policy, install links, record revision, check |
| `./skillsctl check-installed` | Shared distribution branch compared with installed snapshot and links | Fetch metadata/objects and report missing, stale, duplicate, or modified managed entries |
| `./skillsctl publish-to-repo --message "…"` | Explicitly staged changes and outgoing commits → contributor branch | Validate candidate and catalog policy, print eval warnings, commit if needed, push normally |
| `./skillsctl pull-upstream` | Recorded upstream sources → refresh or review workspace | Community-maintained: validated refresh; self-maintained: three-way change overview for review |
| `./skillsctl cleanup` | Selected local harness skill/command directories compared with the canonical policy | Preview legacy commands, duplicates, and stale managed entries; `--apply` backs up and retires eligible entries |

All commands show the repository, shared distribution ref, contributor destination when relevant, installed revision, and effective harness scope. Per-skill plans also show maintenance type, authoritative source, and the allowed operation; source ownership is enforced, not merely displayed. Installation and checks accept `--harnesses codex claude` or `pi`; defaults remain the installation journal, then Codex and Claude on first installation. Publication does not require installing every harness on the publishing machine.

`--dry-run` applies to mutating commands. For Git operations it can fetch and validate in disposable staging, but cannot change the working tree, index, branch, installation, or remote branch. Upstream dry-run may fetch into a disposable review workspace but cannot edit canonical files or advance source checkpoints. It shows whether each selected skill would be refreshed or reviewed. The existing low-level Make updater keeps its documented behavior during migration; it must not be used to bypass maintenance tags. `check-installed --json` provides the same findings as text output. `check-installed --offline` uses a cached revision and always labels remote freshness unknown. A supporting `./skillsctl audit-catalog` reports name collisions, aliases, and workflow ownership; the five primary commands invoke the relevant checks automatically.

Examples (proposed interface):

```bash
./skillsctl install-from-repo
./skillsctl check-installed
./skillsctl check-installed --harnesses codex claude --json

# Edit the canonical RFC workflow and its ownership/provenance policy.
# Regenerate the catalog, review, and stage only the intended files.
git add skills/create-rfc inventory/skill-policy.json \
  inventory/agent-skills.json skills/interaction-catalog/references/catalog.md
./skillsctl publish-to-repo --branch skills/rfc-workflow --dry-run --message "Consolidate RFC workflow"
./skillsctl publish-to-repo --branch skills/rfc-workflow --message "Consolidate RFC workflow"
# Review/merge the branch, then install the resulting shared revision on each machine.

./skillsctl pull-upstream --skill example-community-skill
./skillsctl pull-upstream --skill example-customized-skill
# Review a customized skill, then apply explicitly recorded decisions:
./skillsctl pull-upstream --apply-review <review-id> --decisions decisions.json

./skillsctl cleanup                    # preview only
./skillsctl cleanup --apply            # back up and retire eligible entries
./skillsctl cleanup --project /path/to/repo   # explicitly include that project
./skillsctl cleanup --restore <run-id>  # restore a cleanup backup
```

### Key Design Decisions

#### Decision 1: Separate branch freshness, content, and links

Resolve the shared distribution ref from repository policy, proposed as `origin/main` for this repository. Do not infer the installation source from a contributor's current topic branch. Resolve publication destinations separately and display both. Fetch and pin the observed distribution commit for each installation/check. Reports are valid as of that commit, not a promise that the remote cannot advance afterward.

Read the canonical catalog and tracked file trees from that commit. Compare the installed worktree's recorded commit and actual bytes/file modes; also report the contributor checkout's staged/unstaged state separately. Verify links against the managed installed worktree. Contributor changes do not mean the installed revision is wrong unless development mode is explicitly active. Report local-only and unmanaged files separately. Never execute scripts from a fetched revision merely to inspect its manifest.

Report these independent dimensions:

- Installed revision relative to distribution: equal, behind, ahead/preview, diverged, or unknown; contributor branch relation is informational.
- Package content: matches remote, missing locally, changed locally, or local-only.
- Per-harness installation: correct link, missing link, broken link, wrong target/copy, retired managed link, or not selected.
- Catalog: unique canonical entry, alias, retired entry still exposed, or unresolved ownership/collision.
- Evaluation coverage: missing, placeholder-only, files present but unverified.

Use logical paths for nested skills; top-level packages own installation links. List all affected logical skills when a bundled package differs. Do not require each nested skill to have its own global link. Unmanaged external directories are informational, not silently imported or deleted.

Collect all independent findings even if some validation fails. If a malformed remote manifest prevents a comparison, mark that section unknown and continue checks that remain possible.

Text output must distinguish content absence from installation absence, for example:

```text
Remote snapshot: origin/main @ <sha>
Branch: behind by 2 commits
create-rfc: content matches; codex link missing; claude link correct
example-skill: content missing locally; codex and claude links missing
Result: installation does not match the observed remote snapshot
```

Exit codes: 0 means selected managed skills match the freshly observed remote and required checks pass; 1 means a known mismatch or validation failure; 2 means the comparison is incomplete, including offline/network failure. Unknown takes precedence over a known mismatch while retaining all findings. Missing evals alone do not change the exit code. Branch differences limited to unrelated documentation are reported without falsely claiming skill content differs.

#### Decision 2: Install committed snapshots independently of authoring work

Default installation creates or reuses a dedicated Git worktree at `~/.personal-skills/releases/<commit>/` and links selected harnesses to its canonical `skills/` paths. Stage and validate the candidate before replacing managed links. Record the source repository, distribution ref, installed commit, catalog-policy digest, actual source root, and selected harnesses in the machine-local journal. Never link production skill paths to an arbitrary topic branch by default.

Keep the previous installed worktree until activation and checks succeed. Reuse link backups/rollback and report any partial failure. Activation across independent global directories is not claimed to be atomic; incomplete activation cannot produce a success status. Do not delete a release still referenced by managed links. Detect edits inside installed worktrees and report drift; they must not be silently discarded.

Authors edit `skills/` in a separate contributor checkout. An explicit `install-from-repo --use-checkout` development mode may expose that checkout for testing, but must be prominently reported as development state rather than synchronized distribution state. Its exit/report semantics cannot imply a shared revision match when it differs. Publishing never imports edits through installed links automatically. Split the existing combined import-and-install flow so contributor imports can stage canonical source changes without relinking normal installed snapshots; document the old `sync-new-skills` behavior until that migration is complete.

This intentionally changes today's live-link behavior. Update AGENTS.md and README during implementation: the repository remains authoritative, while normal global links point to a committed worktree rather than the active authoring checkout. Legacy `make install` remains an explicit local-development workflow until deprecated; its journal must identify that mode.

#### Decision 3: Publication acts only on reviewed Git changes

Do not automatically stage a directory or import global folders. Display the contributor destination, shared base, staged paths, existing outgoing commits, and affected logical skills before mutation. `--branch skills/<topic>` selects or creates a topic branch from the intended shared base; never silently redirect an existing branch. Default publication refuses the shared distribution branch. A separately configured direct-push policy may permit an explicit `--direct` path for owner-only use. Require tracked working-tree files to match the index, avoiding partially staged skill validation. Untracked paths are excluded and listed so users can see omissions.

Construct the candidate from the index, not the working directory. Validate that candidate and run the repository tooling tests in disposable staging, check catalog consistency, canonical ownership and alias integrity, complete source metadata and source-specific write policy, whitespace, and the existing recognizable-secret patterns against outgoing content. This is a limited secret scan, not a claim to detect every secret. Treat any validation/test failure as blocking.

Compute affected skills across all commits to be pushed plus staged changes, not just the latest diff; report deletions separately. Check the final candidate version of each surviving affected skill. Generated catalog-only changes do not make every indexed skill an affected skill; shared package resources conservatively affect that package's nested skills.

After checks and warnings, commit staged changes when present and perform a normal push to the selected contributor branch. Print the branch and review destination; shared machines continue using the distribution branch until the change is merged. With only existing outgoing commits, validate and push without creating an empty commit. Require a message only when creating a commit. Do not force-push or auto-rebase. Detect index/HEAD changes between validation and commit; verify the actual resulting commit tree before pushing. If the remote advances, let the push reject safely. If push fails, preserve the local commit and provide retry guidance.

Apply Decision 10 before creating a commit: self-maintained edits, reviewed upstream integrations, and reproducible community-maintained refreshes may be published here. Hand edits to community-maintained payloads require an explicit maintenance-tag transition or a reproducible upstream refresh. Changing maintenance does not remove community origin or its tracked upstream.

A successful report says `Repository checks passed; evaluation coverage reported`, not `All skill behavior verified`.

#### Decision 4: Missing evals are advisory

The owner explicitly allows skills without evals. Before creating a commit or pushing, list affected skills with missing directories or only placeholders and print `WARNING: no eval cases; publishing is allowed`. No `--allow-missing-evals` flag or interactive confirmation is required. The same warning appears in dry-run output and the final result.

An absent directory and `.gitkeep` both mean no eval cases. Non-placeholder files mean only that evaluation artifacts exist: they are not proof of useful cases or a successful run. The first release does not automatically execute arbitrary eval files or claim a behavioral result.

Move the existing missing-directory error out of structural validation into advisory reporting. This prevents a nominally allowed skill from failing installation or publication indirectly. Existing placeholder directories and scaffolding can remain for compatibility. Preserve blocking errors for malformed instructions, stale catalogs, broken canonical aliases, or failed tooling tests.

#### Decision 5: Upstream pull and distribution pull have distinct sources

`pull-upstream` operates on registered `community-origin` skills and dispatches by maintenance tag. For `community-maintained`, it performs a simple validated refresh into the contributor checkout. For `self-maintained`, it fetches upstream and prepares an overview comparing upstream changes with our customized version; canonical files remain unchanged until review decisions are applied. Decision 10 defines both paths and their checkpoints.

The command does not pull the shared distribution branch, commit, push, or update normal installed snapshots. `install-from-repo` remains the command for bringing the reviewed distribution version onto a machine. Preserve `update-community` as a CLI compatibility alias to this tag-aware command; do not retain a bypass that overwrites customized skills. The existing Make target is migrated to the same dispatch behavior when this implementation ships.

During migration, the existing `inventory/community-skills.json` provides known source inputs; afterward update selection is generated from `inventory/skill-policy.json`. Record immutable upstream revisions and package paths. Upstream pulls must respect canonical selection and dependencies so removed workflows are not accidentally reintroduced.

The temporary Octocode import was removed at the owner's request because `create-rfc` covers the selected RFC workflow. No Octocode upstream is registered. A deliberately pinned source is reported as disabled by explicit update policy, not silently reclassified.

#### Decision 6: One public workflow per job, with explicit aliases and dependencies

Adopt the [catalog audit](1_rfc_skill_catalog_audit.md) as the initial consolidation queue. Keep one canonical public entry for each agreed job/output contract. Supporting toolkits, references, runtime adapters, and dispatchers can remain when they have a distinct role; different providers or document lengths alone are not grounds for competing generic workflows.

Introduce `inventory/skill-policy.json` with versioned entries identifying stable logical ID, capability/job, public name, role (`workflow`, `dispatcher`, or `adapter`), canonical owner, source/provenance, and explicit dependencies. Record retired IDs and aliases separately with a single canonical target and migration rationale. These are resolver/migration records, not additional installed `SKILL.md` wrappers or Claude command files. A new entry must declare the gap it fills or the existing entry it replaces. Alias cycles, duplicate public names, duplicate primary owners for the same capability, and broken dependencies fail validation. Similar wording is a review signal, not an automatic failure or deletion.

The active `skills/` tree must actually implement the policy. Merely hiding entries in the generated index while linking the whole `vibe` directory would still expose duplicates in recursively scanning harnesses. Curate bundled material into canonical workflows and dependency resources; retire redundant `SKILL.md` entry points, redirect internal references, and preserve useful helpers outside alternate public entry points. Keep removed versions in Git history rather than a second discoverable archive.

Upstream-owned packages require an explicit maintained fork or extraction mapping with provenance; do not make silent personal edits. Upstream pulls stage external content temporarily. Community-maintained refreshes use declared packaging mappings; customized skills produce a review candidate and apply only recorded integration decisions. Unknown upstream changes or missing dependency closure stop that package's consolidation/update and produce a reviewable finding. Migrating the Vibe bundle requires testing its internal routes and relative references, not simply deleting directories.

Known legacy global wrappers need explicit ownership-aware migrations. Retire only previously managed or explicitly adopted aliases after backing up conflicts. Detect visible unmanaged collisions and describe how they can affect discovery, without deleting built-in/plugin-owned skills.

#### Decision 7: One contribution flow and one distribution contract

Version `inventory/distribution.json` with the shared installation ref, catalog-policy version, supported tool/runtime prerequisites, and publication mode. Keep machine paths, credentials, and harness enablement local. All machines use the same canonical catalog; harness scope changes installation destinations, not the selected workflow implementations.

Contributor flow: update from the shared base, create a topic branch, edit/import the canonical skill, declare ownership or replacement, regenerate the catalog, run checks, publish, review/merge, and install the new shared revision. CI must repeat structural, canonical-policy, dependency, and tooling checks on the candidate merge revision. Local commands alone cannot prevent bypass with raw Git pushes. Proposed rollout adds CI and configures required checks/review on the distribution branch; the audit found no `.github` directory, and the live branch reported unprotected. These protections are proposed, not configured by this RFC.

Warn about missing evals in local publication and CI without blocking. Documentation-only changes do not require adding skill evals. Adding behavioral evaluation later is a separate choice.

Machine flow after one-time checkout/bootstrap: run `install-from-repo`, then `check-installed`. Repeating the install at the same clean revision is a no-op. No per-skill npm installation is needed. Existing machine provisioning or a deliberately configured scheduler can run this command on each machine; this repository does not remotely contact all machines or imply that a push installs everywhere automatically. Bootstrap documentation must list Git/Python prerequisites and authentication setup once.

`check-installed --json` reports installed commit, observed distribution commit, policy digest, catalog digest, harness scope, check time, freshness, and detailed findings. Two reports with matching content/catalog digests demonstrate the same managed skill payload, even if a documentation-only commit differs. Matching instruction sets do not prove equal plugins, runtime dependencies, cached session metadata, or behavioral results.

#### Decision 8: Agent Skills is the canonical package format

Follow the [Agent Skills specification](https://agentskills.io/specification), checked on 2026-11-17. Each package has `SKILL.md` with YAML frontmatter and Markdown instructions. Require `name` and `description`; validate field types/lengths and that the name matches its directory. Supporting scripts, references, and assets are optional. The specification's `compatibility` field describes runtime needs; `metadata` carries extra string-valued metadata. Tool restrictions are experimental and client support varies. Evals are not required by the format.

Repository policy uses lowercase ASCII kebab-case IDs and a deliberately portable metadata subset. Put author/version and other descriptive extensions under `metadata`; put harness-specific invocation behavior in explicit adapter configuration. This stricter portability policy must not be confused with a claim that every extension is forbidden by the standard. Validate all nested active entries with a pinned compatible validator and repository checks, not the current regular-expression presence check alone. Separate hard format errors from recommendations such as instruction length.

A slash invocation of a natively discovered skill is a harness UI convention, not another file we need to maintain. Going forward, installers must not generate `commands/claude/*.md`, global `.claude/commands/*.md`, or `source-command-*` copies for managed skills. Remove the three repository compatibility links during the implementation migration and update AGENTS.md, README, installer destinations, validation, and tests together. Cleanup must still understand old journal entries after the normal installer stops producing them.

Skill content remains the same across harnesses. An adapter defines supported discovery locations and installation mechanics; it does not fork instructions. A future harness supporting Agent Skills can reuse the packages after its adapter is verified. Do not claim universal execution compatibility: tool names, credentials, external dependencies, permission models, and discovery behavior remain runtime concerns. Report unsupported adapters or dependencies explicitly.

Current naming-screen findings are listed in the audit appendix: seven names outside the repository's naming convention and six name/directory mismatches, with overlapping sets. Fix these through reviewed rename/alias mappings and maintained adaptations for upstream-owned content, never by silently changing upstream snapshots during local cleanup. Format compliance and semantic uniqueness are independent checks.

#### Decision 9: Explicit cleanup with migration and recovery

`./skillsctl cleanup` is a first-class local maintenance command. Default execution and `--dry-run` only inspect and print a plan; `--apply` executes eligible actions without another confirmation prompt. Use the installed revision's canonical policy and journal as the baseline, show that revision, and require a valid installed replacement before retiring an alias. Cleanup does not fetch community content, publish commits, reset source work, or garbage-collect release worktrees.

Scan the selected harness roots and known legacy command locations. Repository-owned `commands/claude/` is inspected as a migration source; edits to it are ordinary reviewed source changes, not automatic local cleanup. Project-local directories are included only through `--project <path>` and never by recursively searching unrelated repositories. Scope follows the installation journal or explicit harness selection. Plugin caches and harness-built-in skill directories are not cleanup-owned.

For every finding, print path, representation (skill/command/link), ownership evidence, canonical replacement, content comparison, proposed action, and reason. Report these dispositions:

| Finding | Apply behavior |
|---|---|
| Journal-owned legacy command symlink with verified installed replacement | Back up the link itself, remove it, and retire its journal entry. Never follow it to remove the skill target. |
| Registered retired wrapper or stale managed link | Back up and retire only when target/content matches recorded ownership and migration preconditions. |
| Unmanaged copied command with a matching candidate skill | Report duplicate candidate. Name or textual similarity alone does not authorize removal; require explicit adoption/mapping. |
| Known command or wrapper modified since its recorded version | Preserve it and report `needs-merge`, with a comparison to the canonical skill. |
| Standalone command containing unique useful instructions | Preserve it and report `needs-migration`; convert through the explicit workflow below. |
| Missing replacement, broken dependency, unknown ownership, or conflicting canonical mapping | Preserve the entry and report the unresolved reason. |

A supporting explicit operation, `cleanup --migrate-command <path> --skill <canonical-id>`, previews a conversion into the contributor checkout; adding `--apply` stages that conversion on disk without Git staging/commit or changing the installed release. Carry over unique instructions and assets, translate command-specific argument conventions into task-input instructions, and report unresolved harness-only features. For an existing canonical skill, produce a merge candidate without overwriting it. For a new skill, validate a standard package and require a declared capability gap; do not create a second owner for an existing job. Record source hashes and migration provenance without publishing machine-local paths or private command content automatically. Command migration must also declare the new skill as repository-maintained or preserve a verified community source; a command wrapper is not evidence of local authorship. The original command remains until the migrated skill is reviewed, published, installed, and verified. A later cleanup can then retire it through the recorded mapping.

Store local backups and an operation manifest under the existing machine backup area. Include original paths, link targets, content hashes, replacement IDs, and journal changes. Validate that paths remain inside the selected scope, do not follow symlink parents outside it, and recheck hashes/targets immediately before each mutation. If an entry changes after planning, leave it untouched and report the conflict. Update journal state transactionally with rollback for the operation; retain a recovery manifest if rollback is incomplete.

`cleanup --restore <run-id>` restores the saved objects and corresponding journal state only where doing so will not overwrite newer content; otherwise report conflicts. Repeated successful cleanup is a no-op. This command performs reversible retirement, not permanent bulk deletion; backup purging is outside this RFC.

Emit JSON with the same actions and reasons for automation. Exit 0 means no unresolved in-scope findings remain after apply (or none are found in preview); exit 1 means action/reconciliation remains; exit 2 means inspection or execution was incomplete. Preserve unresolved items even when independent eligible actions succeed. `check-installed` must surface remaining legacy managed representations and their cleanup remedy; unowned/plugin entries remain separately labeled observations.

#### Decision 10: Separate origin from maintenance, preserving upstream tracking

Each skill has two independent tags: **origin** describes where it came from; **maintenance** describes who owns the current workflow. Store them as typed fields in `inventory/skill-policy.json` and display the same values as tags, without a separate editable tag list.

| Origin tag | Maintenance tag | Meaning | Upstream pull behavior |
|---|---|---|---|
| `community-origin` | `community-maintained` (CO-CM) | We distribute the upstream skill without our own behavioral edits | Simple validated refresh |
| `community-origin` | `self-maintained` (CO-SM) | We customize a community skill and own our version | Fetch, show upstream changes against our version, review, selectively integrate |
| `self-origin` | `self-maintained` | Created here and maintained here | No upstream pull; use this repository's contribution/distribution flow |

Committed vs uncommitted remains Git state, not an origin or maintenance tag. Switching a skill from CO-CM to CO-SM preserves `community-origin`, source URLs, attribution, and revision history. It changes update behavior from replacement to review, not from tracked to disconnected.

Every community-origin entry records a canonical upstream repository URL, repository-relative skill directory, ref to follow, update policy, and immutable baseline revisions/digests in the source lock. A directory/listing URL must resolve to a definite repository and path. Machine credentials stay outside committed metadata. A self-origin entry records this repository (`repository: "."`), its canonical skill path, and responsible maintainer. Nested skills must resolve to complete records too; shared definitions are allowed only if expanded per-skill audit output remains unambiguous.

Example of a customized community skill (illustrative values):

```json
{
  "id": "example-customized-skill",
  "path": "skills/example-customized-skill",
  "origin": "community-origin",
  "maintenance": "self-maintained",
  "maintainer": "repository-maintainers",
  "upstreams": [{
    "id": "original",
    "repository_url": "https://github.com/example-owner/example-skills",
    "skill_path": "skills/example-customized-skill",
    "ref": "main",
    "updates": "enabled"
  }]
}
```

Setting `maintenance` to `community-maintained` selects the refresh path. A self-origin skill instead declares its repository-local source and has no upstream entry. Changes to either tag are reviewed policy changes, never inferred automatically from a dirty worktree. A future external adoption of a self-origin skill would require an explicit source transition; it is not part of the initial three supported combinations.

**CO-CM: simple refresh.** Fetch and resolve the upstream revision; validate the staged package and declared packaging transformations; compare the current canonical payload with the last recorded upstream-derived payload. If that baseline matches, update the contributor files and lock together and print the changes. No separate semantic merge process is needed. If local behavioral edits or unexplained drift exist, stop for that skill and report that it must be reconciled or explicitly marked self-maintained. Never overwrite the edits merely because the tag says community-maintained. Retain provenance, file/format checks, backups, and review-before-publication. Refresh does not mean automatically committing or deploying.

**CO-SM: reviewed upstream pull.** Fetch and prepare a review workspace with three complete package snapshots, including scripts, references, and assets:

- **B — baseline:** the upstream revision last fully reconciled with our version.
- **L — local:** the current self-maintained canonical package.
- **U — upstream:** the newly fetched upstream revision.

Report upstream changes (`B → U`), our maintained differences (`B → L`), overlapping changes/conflicts, and a proposed integrated candidate compared with our current version. Include additions, deletions, renames, metadata/dependency changes, and binary-asset changes. Identify changes that already exist locally. The overview must distinguish factual diffs from inferred impact; a clean textual merge does not prove semantic compatibility. It must not rely on a two-way comparison of L and U, which cannot distinguish our customizations from new upstream changes.

`pull-upstream --skill <id>` produces that overview and review ID without changing canonical files, staging Git content, or advancing the baseline. Reviewers can accept, reject, modify, or defer each stable change group. `pull-upstream --apply-review <review-id> --decisions <file>` validates and applies the explicitly selected decisions, including any manually resolved candidate files, into the contributor checkout. It records the integrated payload digest and decision provenance for subsequent publication. No automatic acceptance is implied by a conflict-free merge. An independent review can accept all proposed changes explicitly.

Before applying, verify source identity, extraction mapping, baseline, canonical-policy digest, and the reviewed local package hash still match. If local content changed after review, report a stale review and regenerate it rather than applying against unexpected files. The reviewed U revision stays pinned even if upstream advances; a later pull handles newer commits. Unresolved overlaps remain deferred and never leak conflict markers into the published package.

**Continuous reconciliation, including rejected changes.** Source locks distinguish imported revision, last observed upstream revision, and last fully reviewed/reconciled upstream checkpoint. Only a completed review in which each change is accepted or intentionally rejected advances the reconciliation checkpoint to U. Rejection counts as reviewed, not incorporated: retain the decision and keep the resulting difference as an intentional customization in the next `B → L` comparison. Never label that revision fully imported. Deferred changes keep the earlier checkpoint; partially accepted decisions retain stable fingerprints and applied-result hashes so later pulls neither lose pending changes nor reapply accepted ones blindly. Reopening a rejected change is explicit. Identical inputs yield the same pending overview; review-only pulls cannot mark upstream changes as consumed.

Persist portable decision summaries and baseline/candidate digests with the repository change; keep machine-specific temporary review workspaces outside the distribution tree. Cache the exact baseline snapshot by content hash so a force-pushed/deleted upstream cannot silently change it. Missing baseline evidence or rewritten history is an actionable reconciliation error; do not guess a base or overwrite the maintained version. If packaging mappings change, review their migration separately before using a three-way comparison in a different layout.

| Operation | CO-CM | CO-SM | Self-origin/self-maintained |
|---|---|---|---|
| `install-from-repo` / `check-installed` | Shared reviewed snapshot | Shared reviewed snapshot, including our edits | Shared committed version |
| `pull-upstream` | Simple validated refresh | Review overview; selective integration only after decisions | Excluded; explicit selection gives a no-upstream error |
| `publish-to-repo` | Reproducible upstream refresh and provenance | Validated maintained edits or reviewed upstream integration | Validated local edits |
| Push to a third-party upstream | Not performed | Not performed | Not applicable |

With no selection, list all enabled community-origin sources and their planned mode. With repeated `--skill`, preflight all selected source/tag records before mutation; disabled, unknown, or self-origin selections fail clearly. In a mixed batch, process each skill using its own mode: CO-SM can never enter replacement mode just because CO-CM entries are also selected. Package application uses the existing transaction/rollback boundary; pending review work is reported separately from refreshed packages. Source edits and source locks must publish together.

For merged workflows using multiple community sources, retain `community-origin` plus `self-maintained` and track a baseline per upstream. `--upstream <source-id>` permits a focused review; changes from different upstreams must be reconciled against the current maintained version without silently overwriting one another. Preserve `derived_from` attribution where useful, but do not demote a still-trackable source to history-only metadata. External integration contributions remain a separate workflow from publishing to this repository.

Unknown provenance is not self-origin by default. Existing unknown imports are migration findings: resolve their sources or explicitly adopt maintenance while preserving the unresolved origin history. Such adoption does not create a fabricated upstream baseline or enable pull; unresolved active source requirements must be resolved or the entry explicitly held out of the promoted catalog. A declared maintainer is not proof of original authorship. Source completeness and valid tag combinations block the final active catalog; missing evals remain advisory.

Community-maintained publication verifies reproducible derivation rather than trusting a hand-edited digest. CO-SM publication allows our own edits without requiring upstream review on every commit, while any changed upstream checkpoint requires complete review evidence. Ordinary machine installs consume the committed snapshots and need not contact upstream repositories.

### Data Model Changes

Use `inventory/skill-policy.json` as the authored source/ownership authority. Generate `inventory/agent-skills.json`, the logical index, and the community update selection from it and the canonical source tree. Extend the source lock with separate origin/maintenance fields in resolved output, upstream package paths, imported and reconciled revisions, upstream/local/candidate digests, declared transformation digests, and portable review decisions. Preserve a baseline per upstream for customized skills. Retain import history as historical evidence, not a second authority for current update permissions. Add the authored ownership/alias policy and distribution contract described above; these carry decisions rather than duplicate generated catalogs. Extend the machine journal with installation mode, installed commit, policy/catalog digests, source checkout, and installed worktree path. Old journals are recognized as live-checkout development installs until migrated. Retain old command-path ownership records long enough for cleanup; add explicit alias-migration provenance and machine-local cleanup backup manifests, not command payloads in the distribution catalog.

Structured status output uses `schema_version: 1` and keeps unknown, unselected, and success distinct. Host identifiers are optional machine-local labels, not committed personal machine inventories.

### Migration Strategy

1. Complete canonical choices from the audit, starting with confirmed duplicates and generic workflow collisions. Classify every retained skill by separate origin and maintenance tags, resolve upstream URLs/paths/revisions, and record explicit customization/adoption decisions. Establish a verified reconciliation baseline before enabling reviewed pulls for CO-SM skills. Record remaining specialist decisions; do not claim the entire catalog is unique based only on hashes.
2. Add Agent Skills format validation, ownership/alias policy checks, and CI, then curate nested packages in reviewed batches. Run dependency and route checks before retiring entry points. Add representative migration cases without requiring complete per-skill eval suites.
3. Add the shared distribution contract and pinned installed-worktree mode. Migrate global links with backups, and update source-of-truth instructions to distinguish authoring from installed snapshots.
4. Add explicit install, remote-aware status, tag-aware upstream-pull, and cleanup commands. Stop creating legacy command links, migrate repository aliases, and keep old journal ownership readable for cleanup. Preserve existing low-level Make commands with clear development-only labels where applicable.
5. Add publication after candidate-snapshot and Git-race tests pass; enable required branch checks and review through a separately authorized repository-settings change. Until then, use manual Git topic branches and review.
6. Validate on two temporary homes/worktrees and two configured harness scopes, then document bootstrap and scheduled invocation for real machines. Promote the commands only when the same revision produces the same managed catalog.

Rollback reactivates the previous validated installed worktree and its policy. Restore a prior catalog with a reviewed Git revert; do not rewind the shared branch or overwrite contributor work. Preserve compatibility mappings for a documented migration period. Existing canonical paths/assets require migration tests; changing the runtime source root is not assumed transparent.

### Operational Considerations

- **Monitoring:** Human-readable findings and optional JSON; show installed/observed commits, catalog digests, and actual checks executed.
- **Rollout:** Exercise temporary local Git remotes and temporary home directories before using the real remote.
- **Recovery:** Retain the previous installed worktree and link backups on activation failure; retain local commits on push failure.
- **Performance:** One remote fetch per operation; inspect manifest and affected file trees without executing skill runtimes. Measure large bundled-package comparison before introducing caching.

### Acceptance and Verification

- A remote-only package is reported by name before pulling, even when all existing local links are valid.
- Correct links with outdated or locally edited content never pass as a complete remote match.
- Wrong-target links, ordinary copies, broken links, and stale managed links have distinct findings.
- Network failure and offline mode never report fresh remote verification.
- Unselected Pi is reported as not selected, without creating directories.
- Contributor dirty/ahead/diverged work remains untouched by normal snapshot installation; edited installed snapshots are detected and preserved.
- Publication uses exactly the staged candidate plus outgoing commits; untracked and partially staged changes cannot enter silently.
- Missing and placeholder-only evals warn before commit/push and allow completion; tooling failures block.
- Changes to the index, HEAD, or remote during publication do not cause unvalidated content or a forced update to be pushed.
- Upstream pull preserves provenance and curated selections: CO-CM leaves a validated uncommitted refresh; CO-SM leaves a review overview until explicitly applied. Neither can silently reintroduce retired entries.
- Two temporary machines installing the same revision have matching managed catalog/content digests; repeat installation makes no changes.
- New-machine setup installs the whole approved set without individual skill installers.
- Topic-branch edits and publication do not change another machine's installed skill content before merge/install.
- The active discoverable tree has no duplicate public names or competing registered capability owners; alias references resolve to one canonical entry.
- Retiring a nested bundled entry preserves tested dependency paths; failed migrations retain the previous installed revision.
- CI repeats required checks, warns without failing on missing evals, and blocks structural/canonical-policy violations on the candidate merge revision.
- Existing link rollback, import, and scoped-install tests continue passing, with legacy-command expectations intentionally migrated to cleanup tests.
- Format validation catches invalid YAML, name/directory mismatches, and invalid metadata types at every active nesting level; missing evals only warn.
- Every active logical skill has valid independent origin and maintenance tags plus a resolved source record; unknown origin is not inferred to be self-origin.
- Selecting a self-origin skill for upstream pull fails before mutation; CO-SM remains eligible for review-mode pulls and disabled sources are explicitly reported.
- Machine installation retrieves all three supported tag combinations only from the distribution snapshot, without opportunistic upstream upgrades.
- Publication permits a reproducible community refresh to this repository but rejects unexplained edits to upstream-owned payloads, even if a digest was manually changed.
- Changing CO-CM to CO-SM preserves community origin, baseline, and upstream eligibility while switching from refresh to review mode.
- A three-way CO-SM review correctly separates upstream-only, local-only, already-applied, and overlapping changes; it includes non-instruction assets.
- Review-only pulls leave canonical payloads and reconciliation checkpoints unchanged, including repeated pulls of the same revision.
- Rejected upstream changes remain documented customizations after checkpoint advancement; deferred changes remain pending without losing partially applied work.
- Applying a stale review, a missing baseline, or an incompatible extraction mapping stops rather than overwriting current work.
- Mixed CO-CM/CO-SM batches preserve the per-skill mode; multi-upstream integrations preserve each source's baseline and decisions.
- None of the five primary commands pushes to a third-party upstream repository.
- Fresh installation creates native skill packages/links and no legacy command files or command-to-skill wrapper duplicates.
- Cleanup previews the three existing Claude command links, then apply retires only those whose canonical skills are installed; skill targets remain intact.
- Unique/modified commands are preserved with `needs-migration`/`needs-merge`; filename similarity never causes deletion.
- Explicit command migration preserves source content until its canonical replacement is installed and checked.
- Scope escapes, symlink replacement races, failed backups, and restore conflicts never overwrite unrelated or newer content.
- Cleanup is idempotent; backup restoration and old-journal migration are tested in temporary home/project directories.

## Drawbacks

- Remote-aware checks require network access and can be slower than today's link check. Explicit offline results remain useful but cannot satisfy freshness verification.
- Git publication adds substantial complexity around staging, outgoing commits, hooks, and races. Deliver it last and keep the manual workflow available.
- Advisory evals permit publishing skills with unknown behavioral quality. Precise warnings make this visible but do not improve quality by themselves.
- Five explicit command names increase typing and retaining Make commands enlarges the interface. Prefer clear names initially; add short aliases only if daily usage justifies them.
- Curated forks and extraction mappings increase upstream maintenance. Pin sources, review update diffs, and keep small supported capability sets rather than blindly importing complete bundles. Behavioral customizations become community-origin/self-maintained integrations that still receive reviewed upstream pulls. Three-way baselines and decision histories add storage and merge complexity; upstream-managed entries keep the simpler refresh path.
- Dedicated installed worktrees use disk space and change the current edit-through-global-links workflow. Document authoring paths and garbage-collect only unreferenced releases.
- Canonical ownership requires judgment: over-consolidation can turn a focused skill into a giant instruction file. Preserve distinct outputs and load specialized references on demand.

## Alternatives Considered

### Alternative 1: Rename Make targets only

**Pros:** Small implementation and maintenance cost; familiar workflow.

**Cons:** Names alone cannot fix stale-remote false confidence, eval semantics, or candidate publication verification.

**Why not chosen:** Useful as an initial UI improvement but insufficient for the requested check and publish behavior.

### Alternative 2: One bidirectional sync command

**Pros:** One entry point and fewer choices.

**Cons:** Must guess whether branch changes, local edits, external installations, or community snapshots should win. Also risks coupling an update with an unintended push.

**Why not chosen:** The source and destination should be explicit at invocation.

### Alternative 3: Install every upstream bundle and prefer one entry in documentation

**Pros:** Minimal upstream maintenance; preserves all existing files.

**Cons:** Recursively discovered alternatives still compete, and every machine inherits duplicate generic workflows. A preference in the index cannot enforce a single active entry.

**Why not chosen:** It fails the requested catalog consistency even when file synchronization succeeds.

### Do Nothing

Keep current commands and manual Git publication. This avoids new Git orchestration, but users must continue reconstructing remote verification themselves, and a successful local check remains easy to overinterpret. This is acceptable temporarily while publication is developed, not the desired final interface.

## Unresolved Questions

1. **Final canonical content:** Which review/document/debugging implementations should supply the canonical workflows? Current leaning: use the audit recommendations as candidates, then assess helper behavior and dependencies before choosing. Keep `create-rfc` as the public RFC workflow; the owner chose to remove Octocode rather than maintain a second source.
2. **Review ownership:** Who can approve changes to shared capability ownership and the distribution policy? Current leaning: repository owner initially, with delegated maintainers as collaborators join.
3. **Update cadence:** Should machines sync at login, provisioning, or on a schedule? Current leaning: provision one explicit recurring invocation where desired; always report freshness and failures rather than introducing silent background behavior inside the CLI.
4. **Behavioral eval integration:** Which formats/runners should be supported later? Current leaning: coverage reporting first; missing evals remain advisory under the accepted policy.
5. **Existing source adoption:** Which imported skills with unresolved history should this repository explicitly maintain? Current leaning: preserve known attribution, seek recorded source evidence first, and require an ownership decision for unresolved imports such as `create-rfc`; do not infer local authorship.
6. **Vibe runtime scope:** Which orchestration routes need to remain supported after curation? Current leaning: migrate in tested batches and preserve dependencies; do not promise whole-bundle runtime compatibility from instruction-level inspection alone.

## Future Possibilities

- CI consuming structured status and evaluation coverage.
- Optional behavioral evaluation adapters with evidence tied to skill content hashes.
- Aggregation of machine-local JSON status reports by existing fleet tooling.
- Assisted upstream contribution workflows, separate from publishing snapshots to this repository.

## References

- [Agent Skills specification](https://agentskills.io/specification)
- [Branch catalog audit and consolidation recommendations](1_rfc_skill_catalog_audit.md)
- [Complete pinned branch inventory](1_rfc_skill_catalog_inventory.json)

- [Repository ownership rules](../../../AGENTS.md)
- [Current workflows and publication instructions](../../../README.md)
- [Current Make targets](../../../Makefile)
- [Validator, installer, import, and updater implementation](../../../scripts/skill_sync.py)
- [Synchronization tests](../../../tests/test_skill_sync.py)
- [Registered community sources](../../../inventory/community-skills.json)
- [Local import provenance](../../../inventory/local-skills.json)

Evidence inspected for this draft: Make targets; `validate`, `check`, `sync_new_skills`, and `update_community`; existing tests; installation behavior observed in the preceding import; and a recursive census of adjacent eval directories. The preceding installation passed all 35 tooling tests. The expanded draft also uses the committed branch inventory and direct inspection of duplicate/overlap candidates. No proposed command, catalog consolidation, branch protection, or fleet automation has been implemented by writing this RFC.

## Implementation record — 2026-11-17

The `skillsctl` CLI now implements the five workflows, with isolated Git release
worktrees, source policy validation, maintained-fork review receipts, publication
of the staged candidate, and backup/restore cleanup. `README.md` is the operative
command reference. `make check` verifies local profiles; `check-installed` fetches
the distribution branch to establish freshness. Missing evals remain warnings.

The first catalog migration exposes 334 active skills through generated local
and global links, excludes 22 overlapping entries, and leaves 35 pending. Raw
source payloads and original attribution are retained. The exact source supplied
by the owner for `create-rfc` is verified against upstream commit
`831619d9a5ddbce077f3433edd88d78d62c5c042`; its normalized payload matches.

Historical imports without immutable baseline evidence cannot be safely refreshed
yet. A maintainer must establish the original upstream revision using
`--baseline-ref`; a package URL alone is insufficient for a three-way merge.
Unknown origins remain pending and are not relabeled self-origin. At the owner's
request, Octocode's redundant source package and import record were removed;
`create-rfc` is the selected RFC workflow. No archive copy is retained.
The comparison and capability checks catch declared conflicts and normalized
identical instructions; semantic similarity still requires human review.

Tooling integration tests exercise temporary repositories, bare remotes, and
isolated homes. They do not certify behavioral quality for every bundled skill.
The CI workflow is included; server-side branch protection is not configured by
this local implementation. The new catalog must be committed, reviewed, and
merged before normal remote installs can adopt it. Existing global installations
have not been switched wholesale during implementation.
