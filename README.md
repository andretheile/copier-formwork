# Copier Formwork

Copier templates with a mechanical architecture harness, plus a localhost questionnaire so you do not start from a blank folder.

Coding agents (Cursor, Claude Code, Codex) get a project that already has `just check`, architecture tests, living mermaid under `docs/architecture/`, and merge requests into `dev`.

## Quick start

```bash
uv sync --extra dev
uv run copier-formwork wizard
```

That binds **127.0.0.1**, opens the HTML wizard, and calls Copier when you click Generate.

Or from the CLI without the wizard:

```bash
uvx copier copy gh:andretheile/copier-formwork ./my-new-project
```

## Update a project

A generated project can take later changes of this template. Commit your work first, then run this in the project:

```bash
uvx copier update
```

Your own changes stay; where both sides changed the same lines, you get a conflict to resolve. Copier finds the template through `_src_path` and `_commit` in `.copier-answers.yml`, so keep that file. The wizard writes both lines from its git checkout or its install from git.

Projects made with a wizard from before 2026-12-30 name a temporary folder there and cannot be updated as they are. Set `_src_path` to `https://github.com/andretheile/copier-formwork.git` and `_commit` to `f692ba9`, commit, and update.

## What a generated project includes

- `AGENTS.md` (Claude Code reads `CLAUDE.md` → `@AGENTS.md`)
- `just check` as the definition of done (ruff + pytest)
- End-to-end tests that use the finished project as its user does, and rules for coding agents that put them before all other tests: a service's whole stack in a browser or over HTTP, a command or library from its installed package
- Architecture tests: no root `ARCHITECTURE.md`; mermaid lives in `docs/architecture/`; in a service, `domain/` imports nothing else of the project
- Registry tests for services/agents (every tool has `tests/test_tool_<name>.py`)
- GitHub or GitLab CI, including a job that rejects feature MRs aimed at `main` if you chose `dev`
- One green example (`hello()`, and an `echo` tool when kind is not a library)
- Service default: Vite frontend talks only through `frontend/src/api.ts`; Postgres is a Compose service behind FastAPI
- Service internals: modular monolith — `domain/` (rules) + `adapters/http/` (HTTP) + `adapters/postgres/` (data). Not a microservice mesh.

## Kinds

| Kind | You get |
|------|---------|
| Library | Installable package, smoke test, docs |
| Service | Modular FastAPI (domain + adapters), Compose, optional Vite SPA, optional Postgres |
| Agent | Tool registry, CLI, `echo` example |

Copier questions in `copier.yml` are the source of truth. The wizard must keep the same field names.

## Develop this repo

```bash
uv run just check
```

End-to-end tests come first here too (`uv run just e2e`): one clicks through the wizard, and others generate a project of each kind and run that project's own checks. They need the network, npm, Docker and, once, `uv run playwright install chromium`. Without npm or Docker the tests that need them are skipped, but not in CI.

`template/` is what Copier renders. `src/copier_formwork/` is the wizard and CLI.

## License

Apache License 2.0. See [LICENSE](LICENSE).
