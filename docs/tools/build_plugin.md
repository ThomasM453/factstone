# scripts/build_plugin.py (and the plugin manifests)

Last verified: 2026-12-08 against f671c40 (branch feat/launch-readiness; the code this doc describes is unchanged after it).

## Purpose
Makes this repository installable as a Claude Code plugin (`/plugin marketplace add factstone/factstone`, then
`/plugin install factstone@factstone`) without keeping two hand-written copies of the skill.

## How it works
- `.claude-plugin/marketplace.json` names the marketplace `factstone` and lists one plugin, `factstone`, whose source
  is the repository root (`"./"`). `.claude-plugin/plugin.json` is that plugin's manifest: version, description, the
  skills folder `./plugin/skills/`, and four options (`userConfig`) asked when the plugin is enabled:
  `library_path` (required, a folder), `python` (default `python`), `never_filed` (default: the list in the library
  README) and `owner` (default `owner`, the `[log] purge_approver` default).
- `skill/factstone/` stays the source and keeps its `{{...}}` placeholders for a manual copy. `build_plugin.py` writes
  `plugin/skills/factstone/` from it: each placeholder in the body becomes `${user_config.<key>}` or, for the tools
  folder, `${CLAUDE_PLUGIN_ROOT}/tools`, which Claude Code fills in when it loads the skill. The frontmatter is not
  filled in by Claude Code, so its one placeholder becomes plain words. The setup comment becomes a "generated, do not
  edit" note. An unknown placeholder is an error, and so is a source file that is not `.md` (decision D39,
  [13](../13-decisions.md)).
- Claude Code fills references only in the skill it loads (SKILL.md), not in FILING.md, which the agent opens later
  as a plain file. So the plugin SKILL.md ends with "Plugin values for FILING.md": each reference used in FILING.md,
  with its filled value.
- In the generated copy, a tools script path or the library path used as a command argument is put in double quotes,
  so a path that holds a space still works; a path written in prose is left as it is. The Python command is not quoted
  (it may be two words, such as `py -3`).
- `--check` writes nothing and exits 1 when the copy differs from what the source would give, so a source edit without
  a rebuild fails the tests and CI.
- The plugin copies the whole repository, so the skill finds the tools at `${CLAUDE_PLUGIN_ROOT}/tools`.

## Connects to
Reads `skill/factstone/*.md`; writes `plugin/skills/factstone/`. Its constants must match `.claude-plugin/plugin.json`
(the tests check the skills path and that every `${user_config.*}` used is declared). Run by CI
(`.github/workflows/ci.yml`, step "Plugin skill copy in sync"). The version lives only in `plugin.json` (D40).

## Command
`python scripts/build_plugin.py` (rebuild) or `python scripts/build_plugin.py --check`. Exit 0 in sync or written,
1 out of date, 2 error. With Claude Code installed: `claude plugin validate . --strict`.

## Tests
`scripts/test_build_plugin.py`; run `python -m unittest discover -s scripts -p "test_*.py"`.

## Not verified
- That Claude Code fills `${user_config.*}` and `${CLAUDE_PLUGIN_ROOT}` in the loaded skill as documented, and uses an
  option's default when the user never set it: no session was run against the installed plugin. Checked:
  `claude plugin validate . --strict` passes (Claude Code 2.1.334; one plugin-directory warning, no icon, which does
  not affect the result), and a local `marketplace add` + `install` into a throwaway config folder succeeded and listed
  the skill `factstone`.
- Install from GitHub (`factstone/factstone`): only a local folder was tried.
- A plugin or library path that contains spaces in a live session (the quoting is tested only as generated text).
- `claude plugin validate` is not run in CI (it would need Claude Code installed there).
