# Workspace Storage Recovery — 2026-12-13

## Disposition

**Partial cleanup completed; workspace recovery is NOT complete.** The actual Dar Quant Desk root remains accessible and its required local project files are present, but the workspace still exceeds both reported limits. Do not resume Milestone 1 or assume the current snapshot has persisted every file until the owner chooses how to handle the unrelated repositories / raises the workspace quota.

## Root and integrity check

- Dar Quant Desk Git root: `/home/user/NexusTradingForexBot`.
- Required project source, config, test, ledger, checkpoint, owner guide, final engineering report, and security-related files were present and non-empty at inspection.
- `git ls-files --deleted` reports **0** deleted tracked project files. At the post-cleanup check before creating this report, the worktree contained **121 modified tracked files and 187 untracked files** (untracked count by file, not status-directory entry); this report adds one untracked file. No cleanup touched the Dar project tree.
- No current Dar Quant Desk diagnostic JUnit, test fixture, audit DB, source file, baseline ledger, or project archive was removed.
- Known external verification assets were already absent and remain absent: `data/raw/XAUUSD_M1.parquet` and `artifacts/position_adviser/{pos_adviser_1790954427.pt,pos_adviser_1790954427.scaler.npz,pos_adviser_1790954427.meta.json}`. They were not removed during cleanup.

## Measured eligible workspace usage

Counts/bytes below are a local scan of `/home/user`, applying the workspace snapshot exclusions for caches, virtualenvs, `node_modules`, build directories, and similar generated directories. They are not the raw filesystem `du` total. The after-cleanup measurement was taken before this recovery report was created.

| Measure | Before safe cache cleanup | After safe cache cleanup | Change |
|---|---:|---:|---:|
| Eligible files | 26,454 | 14,469 | −11,985 |
| Eligible bytes | 1,470,050,579 (1,401.5 MiB) | 1,168,273,896 (1,114.2 MiB) | −301,776,683 bytes (287.8 MiB) |

The after-cleanup measurement preceded this recovery report and later focused JUnit evidence. A fresh current scan is **14,470 files / 1,114.173 MiB** for `/home/user`, and **4,019 files / 158.525 MiB** for the Dar project root. The remaining workspace is still **4,470 files above** the 10,000-file limit and about **986.2 MiB above** the 128 MiB limit. The Dar project alone exceeds the size limit even if every other root were removed. Local filesystem free space after cache cleanup is 7.6 GiB; that is separate from the workspace snapshot quota.

The platform's exact per-file “not saved” queue is not exposed to the filesystem tools. Therefore, I cannot truthfully map every previously reported unsaved file to a name. Local inspection found **11,985 reproducible Go cache/checksum files**, nearly matching the 12,013 reported unsaved files; no required Dar project file was among the items deliberately removed. Because the workspace remains over limit, additional snapshot omissions remain possible and their exact identities are unknown.

## Exact removal performed

1. `/home/user/go/pkg/mod/` — removed with `go clean -modcache`. It contained downloaded Go modules and the auto-downloaded Go 1.27 toolchain; **11,984 files** were cache contents. The Dar Go API has a `go.mod`; the downloaded module/toolchain cache is reproducible from Go's module/toolchain sources. No project source or `go.mod` was removed.
2. `/home/user/go/pkg/sumdb/sum.golang.org/latest` — one cached checksum-database response, **3,452 bytes**, removed; its empty parent directories were removed.
3. `/home/user/.cache/go-build` — cleared using `go clean -cache`; this reproducible compiler cache was about **114 MiB** before cleanup and is excluded from the workspace snapshot accounting. It now occupies only about 5 KiB of directory metadata/cache residue.

No other files or directories were deleted, moved, overwritten, or replaced. The cache tree was not inventoried into a per-file manifest before `go clean`; therefore the exact names of its 11,984 module-cache entries cannot now be reconstructed without guessing. The exact removed cache roots and pre-cleanup counts/bytes above are known.

## Usage inspection and preservation decisions

- `/home/user/NexusTradingForexBot`: current scan **4,019 eligible files / 158.525 MiB**. Preserved all project source, configs, migrations, tests/fixtures, artifacts, diagnostics, docs, baseline/audit ledgers, and `.git` history.
- `/home/user/ruflo`: separate clean Git repository, 9,331 eligible files / 915.1 MiB. It is not the Dar project; no local changes were found. **Preserved** because it is a separate source repository, not a cache.
- `/home/user/profitable-expert-advisor`: separate clean Git repository, 1,113 eligible files / 20.6 MiB. **Preserved**; it is not a confirmed duplicate of the Dar project.
- `/home/user/NexusBrokerFleet-DEMO-Monitor-Source.zip`: 20.5 MB historical source archive. Its 3,812 entries include 3,684 byte-identical current files and 128 differing files; it is a distinct historical snapshot, not a disposable duplicate. **Preserved.**
- Project diagnostics are about 0.54 MB and contain distinct JUnit/evidence files. Baseline coverage XML, reconciliation/test ledgers, case audit, audit databases, and test fixtures are also unique project evidence and were preserved.
- `.venv` (~5.9 GiB), frontend `node_modules` (~90 MiB), `frontend/dist` (~4.4 MiB), Python caches, and other excluded dependency/build caches were inspected but retained: they are excluded from snapshot accounting and some are needed to keep local testing available. Other user-level cache roots (`~/.cache`, `~/.local`, `~/.npm`) were not purged wholesale.

## Owner disposition and quota status

The owner selected **provision a larger workspace**. The remaining overage is dominated by the separate clean `ruflo` repository, while the Dar project itself is larger than the 128 MiB quota because its source, current audit documents, and Git history must be preserved. No safe disposable project artifact remains whose removal would satisfy both limits. A workspace quota of at least about **1.2 GiB and 15,000 files** would accommodate the current contents, with additional headroom advisable for project growth.

No quota-provisioning control was available in this session; therefore, a quota increase is **not confirmed**. No unrelated repository or Dar Git history was moved or deleted. Exact platform-reported unsaved file identities remain unavailable, and snapshot completeness cannot be certified while over quota.

## Recurrence prevention

- Go module and compiler caches were cleared; Go will need to re-download toolchain/modules if that build is needed again.
- The expensive broad pytest attempt left no completed JUnit artifact; future work should use targeted test groups and preserve only complete, unique evidence.
- Existing caches/dependencies excluded from snapshot accounting were not copied into the project or duplicated.
- Keep one canonical final engineering report and the current owner guide/checkpoint; preserve historical ledgers/JUnit rather than regenerating or overwriting them.

**Recovery status: project files locally intact; platform-level storage recovery remains unverified and blocked by the remaining quota overage.**