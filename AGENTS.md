# AGENTS.md

This repository is the Copier Formwork *template and wizard*, not a generated app.

To start a project with it, follow [README.md](README.md#for-coding-agents). This file is for changing the template.

## Commands

- `just check` — ruff, ty and pytest; `uv run --extra dev just check` if `just` is not installed. Needs Docker, Rust, a C++ compiler, npm and, once, `uv run playwright install chromium`
- `just e2e` — the end-to-end tests; `just test` — the others, for a quick answer while you work
- `just scan` — Trivy: known holes, secrets, mistakes in Dockerfiles. Needs Docker
- `just durations` — when the groups that CI splits the tests into are no longer about even
- `just wizard` — localhost questionnaire on 127.0.0.1:8765
- `uv run copier-formwork wizard --no-browser`

## Layout

- `copier.yml` — questions (source of truth). Each answer changes a generated file besides the record of the answers, and the wizard asks no other questions
- `template/` — files rendered into new projects. Their architecture diagrams stand only in `template/docs/architecture/`, so that one place has to stay true. What only one language has is excluded in `copier.yml`; a file that both have branches on `language`
- `src/copier_formwork/` — CLI + Starlette wizard
- `src/copier_formwork/static/wizard.html` — single-file UI; field names must match `copier.yml`
- `tests/e2e/` — click through the wizard, generate the variants in `projects.py`, run their own `just check` and their CI jobs, and update one. Start here
- `.github/workflows/` and `template/.github/workflows/` name actions by commit. Dependabot raises only the first; raise the others with them
- `pyproject.toml` — its `version` makes a release when it is new on `main`. Projects update to the newest release, so raise it with a change to what they get: the last number, as from 0.9.0 to 0.9.1. The middle one moves only when Andre says so
- `tests/` — the other tests: layout of generated projects, the wizard's requests

## Do not

- Finish a change without an end-to-end test that shows it, or skip, retry or weaken one to get green
- Bind the wizard to a public interface: it writes files wherever a request says, and asks nobody to sign in
- Make `rust` the default of `language` in `copier.yml`: updates would turn Python projects into Rust ones

## Definition of done

End-to-end tests matter more than all others: one shows the change as its user meets it, in the wizard or in a generated project. `just check` is green. If you change `copier.yml`, update the wizard and the variants in `tests/e2e/projects.py`.
