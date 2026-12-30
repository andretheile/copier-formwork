# Copier Formwork

Copier templates for projects in Rust or Python, plus a localhost questionnaire so you do not start from a blank folder.

You and your coding agents (Cursor, Claude Code, Codex) get a project that already has one gate (`just check`), an end-to-end test of the finished product, boundaries between modules that a tool holds, and a living description of its architecture.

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

## Ideas behind it

- **End-to-end tests come first.** Only they show that the product works for the person who uses it.
- **Modules are deep, with small interfaces.** This idea and the rules for it in a Rust project's `AGENTS.md` come from John Ousterhout's book *A Philosophy of Software Design*, which is well worth reading.
- **The architecture is written down, and stays true.** It follows [arc42](https://arc42.org), whose chapters are the same for every system. A new project has only those that it can fill, and says when the others come. `just check` fails when a part of the code has no line among the building blocks.
- **Rust where it is possible.** The compiler holds the boundaries that Python needs tests for, and a service is one small program in an otherwise empty image. Python stays for work whose libraries are there, and for AI agents. A Python project can have parts in Rust, for its own fast code, and in C++, for work that sits in a C++ library. Each is a package of its own behind a small Python interface.

## What a generated project includes

- `AGENTS.md` (Claude Code reads `CLAUDE.md` → `@AGENTS.md`)
- `just check` as the definition of done (Rust: rustfmt, Clippy and Cargo's tests; Python: ruff and pytest)
- End-to-end tests that use the finished project as its user does, and rules for coding agents that put them before all other tests: a service in a browser or over HTTP, a command in a terminal, a library from a program of its own
- Rust: a crate for each module. The compiler refuses what a crate's `Cargo.toml` does not name, and `just check` refuses a `pub` item without a sentence about it
- arc42 in `docs/architecture/`: goals, context, building blocks, runtime and, for a service, deployment, each with a diagram where one helps; decisions in `docs/decisions/`
- Python with parts in other languages: a Rust part (PyO3), a C++ part (nanobind and the library Clipper2), or both, in `parts/`. `uv` builds them, and again after each change; the image that runs has no compiler. A project gets one later with `copier update --data native=rust` (or `cpp`, `both`)
- Python: architecture tests. In a service, `domain/` imports nothing else of the project
- Python: registry tests for services/agents (every tool has `tests/test_tool_<name>.py`)
- GitHub or GitLab CI that runs the parts of `just check` side by side, and a job that rejects feature MRs aimed at `main` if you chose `dev`
- [Trivy](https://trivy.dev) on both: known holes in packages and in the image, secrets in files, mistakes in Dockerfiles. It stands beside the gate, because a hole found today is no fault of today's change
- One green example. Rust: who pays whom after a trip, a deep module behind one function. Python: `hello()`, and an `echo` tool when kind is not a library
- Rust service: one program serves the API and a React page, in one image that `just e2e-image` tests too
- Python service: Vite frontend talks only through `frontend/src/api.ts`; Postgres is a Compose service behind FastAPI
- Python service internals: modular monolith — `domain/` (rules) + `adapters/http/` (HTTP) + `adapters/postgres/` (data). Not a microservice mesh.

## Kinds

| Kind | In Rust | In Python |
|------|---------|-----------|
| Library | Workspace of crates | Installable package |
| Command | Program for the terminal | — |
| Service | axum, Compose, optional React page | Modular FastAPI (domain + adapters), Compose, optional Vite SPA, optional Postgres |
| Agent | — | Tool registry, CLI, `echo` example |

The wizard starts with Rust. Copier alone starts with Python, so that an update leaves the projects from before this question as they are.

Copier questions in `copier.yml` are the source of truth. The wizard must keep the same field names.

## Develop this repo

```bash
uv run just check
```

When a new generation of models comes out, type `/doctor prompt-audit` in Claude Code, here and in a freshly generated project: the audit does not read `template/AGENTS.md.jinja`. Then bring what it finds there into the template.

End-to-end tests come first here too (`uv run just e2e`): one clicks through the wizard, and others generate a project of each kind and run that project's own checks. They need the network, Rust, a C++ compiler, npm, Docker and, once, `uv run playwright install chromium`. Without Rust, a C++ compiler, npm or Docker the tests that need them are skipped, but not in CI.

`template/` is what Copier renders. `src/copier_formwork/` is the wizard and CLI.

## License

Apache License 2.0. See [LICENSE](LICENSE).
