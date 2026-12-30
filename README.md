# Copier Formwork

Start a Rust or Python project that is ready for real work. A questionnaire in your browser asks what you want to build. Then you have a project whose tests, documentation, CI and container already work.

```bash
uvx --from git+https://github.com/andretheile/copier-formwork copier-formwork wizard
```

You need [uv](https://docs.astral.sh/uv/) and git for this. The wizard runs only on your computer. What the new project needs, such as Docker or Rust, depends on your answers.

## What you can build

| | In Rust | In Python |
|---|---|---|
| **Service** | One program for the API and, if you like, a React page | FastAPI, with a page and Postgres if you like |
| **Command** for the terminal | Yes | |
| **Library** | A workspace of crates | An installable package |
| **AI agent** | | A command with a registry of tools |

A Python project can have parts in Rust, for fast code of your own, and in C++, for work that sits in a C++ library.

## What each project has

- **One command that says whether it is good.** `just check` runs format, lint and all tests. CI on GitHub or GitLab runs the same, side by side.
- **End-to-end tests first.** They use the finished product as a person does: in a browser, over HTTP or in a terminal. Only they show that it works for that person.
- **Deep modules with small interfaces.** `AGENTS.md` has the rules. What a module hides stays hidden: in Rust the compiler sees to that, in Python a test. The idea comes from John Ousterhout's book *A Philosophy of Software Design*, which is well worth reading.
- **An architecture you can read.** It follows [arc42](https://arc42.org), with only the chapters that a new project can fill. `just check` fails when a part of the code is missing there.
- **A guide for coding agents.** `AGENTS.md` tells them how to work in the project, and is as useful to people. Claude Code, Codex, Grok Build (until November 2026: Cursor), Antigravity, GitHub Copilot, opencode, Kiro and Zed find it by themselves, also when you run them in T3 Code. In a project with a page, `docs/ui.md` says how a page looks and speaks.
- **A look at known holes.** [Trivy](https://trivy.dev) checks packages, files and images in CI, and on your computer with `just scan`.
- **A small example** that goes through all parts. Remove it when your own first part stands.

## Without the wizard

Copier asks the same questions in the terminal:

```bash
uvx copier copy gh:andretheile/copier-formwork ./my-project
```

A coding agent can do it as well. Tell it what you want to build and give it the address of this repository. It passes the answers with the command:

```bash
uvx copier copy --defaults --data project_name=trips --data language=rust --data kind=cli gh:andretheile/copier-formwork ./trips
```

[copier.yml](copier.yml) has all questions and their possible answers. Always name the language: without it, the project is in Python.

## Update a project

A project can take later versions of this template. Commit your work first, then run this in the project:

```bash
uvx copier update
```

Your own changes stay. Where both sides changed the same lines, you get a conflict to resolve.

- This takes the newest [release](https://github.com/andretheile/copier-formwork/releases). If your project is already newer than that, Copier says that you are downgrading, and changes nothing. Add `--vcs-ref HEAD` for what is on `main`.
- Keep `.copier-answers.yml`: Copier finds the template and your answers in it.
- To add a part in another language later: `uvx copier update --data native=rust` (or `cpp`, or `both`).
- A project made with the wizard before 2026-12-30 names a temporary folder there. Set `_src_path` to `https://github.com/andretheile/copier-formwork.git` and `_commit` to `f692ba9`, commit, and update.

## Contributing

Feedback and contributions are welcome, from a typo to a new kind of project.

- Is something wrong, missing or hard to understand? [Open an issue](https://github.com/andretheile/copier-formwork/issues/new).
- Do you want to change something? [CONTRIBUTING.md](CONTRIBUTING.md) says how to run the tests and what a pull request needs.

## License

Apache License 2.0. See [LICENSE](LICENSE).
