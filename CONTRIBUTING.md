# Contributing to Factstone

Thanks for helping. This project is small and deliberate; the rules below keep it that way.

## Before you start

- Open an issue for anything larger than a typo, so we can agree on the approach first.
- Read [docs/13-decisions.md](docs/13-decisions.md): many rules that look arbitrary have a reason. If yours conflicts with
  one, say which and why.

## Code

- **Test first.** Write the failing test before the change and mention it in the pull request.
- Tools stay **standard-library Python 3.11+**, read-only (except the snapshot's temp file), with **no network access**.
- Library settings belong in `factstone.toml` (`tools/factstone_config.py`), never in code; no hard-coded dates or paths
  (a unit test checks the shipped tools).
- A limit or setting that the README mirrors changes in both places; the mirror test must pass.
- Run before opening a PR:
  ```
  python -m unittest discover -s tools -p "test_*.py"
  python -m unittest discover -s scripts -p "test_*.py"
  python tools/check_library.py examples/demo-library
  python scripts/build_plugin.py --check
  python scripts/deny_scan.py .
  ```
- The skill's source is `skill/factstone/`. After changing it, run `python scripts/build_plugin.py` to regenerate the
  plugin copy in `plugin/skills/factstone/`; never edit the copy by hand. If you have Claude Code, also run
  `claude plugin validate . --strict`.

## Docs

- Plain language, short sections, tables where they help.
- Any cost or savings figure is labelled an **estimate** and states its assumptions. Don't add a total that sums token cost
  and error cost with a made-up error price; give the break-even instead.
- A decision with no recorded reason is written "Reason not recorded", never guessed.

## Examples and fixtures

- **Synthetic or public-source content only.** No real names, emails, home-directory paths, client data, keys or
  internal project names. CI runs `scripts/deny_scan.py` (e-mail addresses, key shapes, home-folder paths); add your
  own names with `--terms <file>`, keeping that file outside the repository.
- Every example subject passes the checker.

## Pull requests

- One topic per PR. Describe what changed, why, and how you tested it.
- Be kind in reviews. Assume good intent.

By contributing you agree your contribution is licensed under the project's license.
