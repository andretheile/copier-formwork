# AGENTS.md

This repository is the Copier Formwork *template and wizard*, not a generated app.

## Commands

- `just check` — ruff + pytest; `uv run just check` if `just` is not installed. The tests generate projects and run their own checks
- `just wizard` — localhost questionnaire on 127.0.0.1:8765
- `uv run copier-formwork wizard --no-browser`

## Layout

- `copier.yml` — questions (source of truth)
- `template/` — files rendered into new projects
- `src/copier_formwork/` — CLI + Starlette wizard
- `src/copier_formwork/static/wizard.html` — single-file UI; field names must match `copier.yml`
- `tests/` — generate variants into tmp dirs, assert their layout, run their own `just check`, and update one

## Do not

- Put architecture mermaid in the generated README (keep it in `template/docs/architecture/`)
- Add wizard questions that are not Copier answers
- Add a question whose answer changes no generated file besides the record of the answers
- Bind the wizard to a public interface (localhost only)
- Invent a second template root

## Definition of done

`just check` is green. If you change `copier.yml`, update the wizard and the variants in `tests/test_variants.py`.
