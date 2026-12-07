# 05 · Growth

How the library creates folders, sub-folders, files, families and categories, and how it keeps the INDEX readable as it
grows. The aim: stay findable without anyone reorganising in bulk.

## Two axes: folders and families

| Axis | Groups by | Example | Decided by |
|---|---|---|---|
| **Folder** | who mainly *uses* a subject | `Project-A/` vs `Shared-Topics/` | placement rule |
| **Family** | what *kind* of subject it is | slug prefix `bench-` | the first word of the slug |

A family may span folders. Folders never mean ownership: every write goes through filing.

## Placement: which folder

- A subject **one project** uses → that project's folder (Kind `desk`).
- A subject **several projects or the whole workspace** use → a subject-matter folder (Kind `subject matter`).
- No listed folder fits → ask the owner for a **new top-level folder**. Never create one on your own. It is added as a row
  in the README folders table in the same filing.

## Files: new subject vs update

- **Update first.** If an INDEX row already covers the question, update that file.
- **New file** only when nothing fits. Name: lowercase-hyphen slug of the subject.
- **12 KB split rule.** A subject over 12 KB (C5 fails) is split into narrower subjects, each with its own INDEX row. Text that
  moves is logged as `text-out` and audited; a pointer line is left under the old heading if anything links there.
- **Move-on-overlap.** Existing slugs are never renamed in bulk. A subject joins a new family or category the first time a
  filing touches it anyway.

## Families (slug prefixes)

- A family is declared in the README families table only when **a second subject of the same kind** needs it. No empty
  families, no skeleton subjects.
- **Same kind** test: one short phrase with no "and" names what both subjects are about, and no existing family row covers it.
- A subject whose first word has no row is a one-off.
- **Limit (W2, warning):** a family above 10 subjects or 3,000 INDEX bytes is crowded. The filer proposes one action: a new
  narrower family, a merge of the narrowest members, or asking the owner to raise the limit.
- **Review:** an independent agent that did not write the proposal reads only the proposal, INDEX and the families table,
  and returns `approve` / `amend` / `ask the owner`. Without an approval, the subject is filed under its natural slug and
  the LOG note says `family proposal pending`.

## Desk categories (sub-folders)

A project folder may be split into categories so its subjects stay findable.

- **When:** the folder holds, or this filing would make it hold, **two or more subjects of one kind** that a reader would
  look for together, and no category covers them.
- **One level only**, only under a folder of Kind `desk`, **never fewer than two subjects** (C11 checks all three).
- Proposed in a few lines, reviewed like a family. Approved → the README row (Kind `desk category`), the folder, an INDEX
  heading right after the project's own, and at least two members, all in one filing under Verify.
- Existing subjects join by move-on-overlap, never in bulk. A filing that would leave a category with one subject moves it
  back and removes the category.
- An owner-approved sub-folder (Kind `desk sub-folder`) has no minimum.

## Who decides what

| Change | Who |
|---|---|
| New subject, update, supersede | any filing thread, under Verify |
| New family, desk category | a filing, after an independent review |
| INDEX prune and raising the prune budget | a filing, after review (below) |
| New top-level folder, raising a family limit, bulk rename, purging STALE | **the owner** |

## INDEX prune

INDEX has no hard cap: every subject keeps its row. Instead there is a **prune budget** (120 lines or 12,000 bytes by
default). Above it the checker warns (W3), and the next filing runs a prune.

1. **Snapshot.**
2. **Candidates** (only these): a scope line that no longer matches its subject's Summary, runs past one line, or only
   restates the slug → rewrite it · narrow subjects of one kind always opened together → merge (a normal filing with an
   audit) · a crowded family or folder → propose a family or category · a row whose subject has been superseded → its text
   to STALE, row removed. **Never drop or shorten a row just to save space.** In doubt, leave it.
3. **Review** by an independent agent: `approve` / `amend` / `ask the owner`, per item.
4. **Execute** under Verify. The LOG note starts `INDEX prune:` (for example `INDEX prune: 3 scope lines rewritten`):
   the checker's W5 reads it, so a prune that hides W3 still reminds the filer to latch search-first on.
5. **Budget:** if INDEX is still over budget and the reviewer found nothing more that keeps quality, raise the budget to the
   current size plus 25% (rounded up) in `factstone.toml` and the README Limits line, with a LOG line saying so.

The prune keeps the INDEX *good*. Keeping it *cheap to read* at large sizes is search's job ([06](06-search-and-scaling.md)).

## Limits are settings, mirrored in the README

The size limit, the family limits, the prune budget and the search-first switch are library settings in
`factstone.toml` (built-in defaults when the file or a key is missing; template: `templates/factstone.toml`). The
library README's "Limits" section mirrors them. Unit tests fail if the template README disagrees with the defaults or the
demo library's README with its own settings; keep the same check for your library when you change a limit. Wider limits
for a declared family go under `[limits.families]`, e.g. `recipe = [30, 6000]`.
