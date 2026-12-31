# Copier Formwork

Start a new project in Rust or Python whose tests, documentation, CI and container already work. You answer a few questions and get a folder with a small working example. Then you, or your coding agent, put your own code in its place.

**Can it help you?** Yes, if you start something new: a service, a command for the terminal, a library or an AI agent. The subject does not matter, because a photo sorter and a booking service need the same good start. No, if you have a project already, or want a JavaScript backend, a mobile app or a desktop app.

## Start a project

**With a coding agent.** Give this to Claude, Codex or the one that you use, and finish the sentence. It finds the rest [below](#for-coding-agents):

```text
Start a new project with https://github.com/andretheile/copier-formwork. I want to build
```

**In your browser.** The wizard runs on your computer and explains each question:

```bash
uvx --from git+https://github.com/andretheile/copier-formwork copier-formwork wizard
```

**In your terminal.** Copier asks the same questions there:

```bash
uvx copier copy gh:andretheile/copier-formwork ./my-project
```

All three need [uv](https://docs.astral.sh/uv/) and git. The new project's own README says what else it needs, such as Rust or Docker. On Windows, run the project's commands in Git Bash, which comes with [Git](https://git-scm.com).

## What you can build

| | In Rust | In Python |
|---|---|---|
| **Service** | One program for the API, with a React page and SQLite or Postgres if you like | FastAPI, with a React page and SQLite or Postgres if you like |
| **Command** for the terminal | Yes | |
| **Library** | A workspace of crates | An installable package |
| **AI agent** | | A command with a registry of tools |

One project can mix languages, and each part hides behind a small interface:

- **C++** in both, for work that sits in a C++ library.
- **Rust** in a Python project, for fast code of your own.
- **Python** beside a Rust service, as a second program for work that only a Python library can do.

## What each project has

- **One command that says whether it is good.** `just check` runs format, lint and all tests. CI on GitHub or GitLab runs the same, side by side.
- **End-to-end tests first.** They use the finished product as a person does: in a browser, over HTTP or in a terminal. Only they show that it works for that person.
- **Deep modules with small interfaces.** `AGENTS.md` has the rules. What a module hides stays hidden: in Rust the compiler sees to that, in Python a test. The idea comes from John Ousterhout's book *A Philosophy of Software Design*, which is well worth reading.
- **An architecture you can read.** It follows [arc42](https://arc42.org), with only the chapters that a new project can fill. `just check` fails when a part of the code is missing there: `docs/architecture/05-building-blocks.md has no line for crates/trips/`.
- **A guide for coding agents.** `AGENTS.md` tells them how to work in the project, and is as useful to people. Claude Code, Codex, Grok Build (until November 2026: Cursor), Antigravity, GitHub Copilot, opencode, Kiro and Zed find it by themselves, also when you run them in T3 Code.
- **A look at known holes.** [Trivy](https://trivy.dev) checks packages, files and images in CI, and on your computer with `just scan`. On GitHub, Dependabot opens pull requests with newer packages each week.
- **A licence.** Each project starts under the Apache License 2.0. Put your own in place of `LICENSE` and `NOTICE` if it is not meant to be open.
- **A small example** that goes through all parts. Remove it when your own first part stands.

## Update a project

A project can take later versions of this template. Commit your work first, then run this in the project:

```bash
uvx copier update
```

Your own changes stay. Where both sides changed the same lines, you get a conflict to resolve.

- This takes the newest [release](https://github.com/andretheile/copier-formwork/releases). If your project is already newer than that, Copier says that you are downgrading, and changes nothing. Add `--vcs-ref HEAD` for what is on `main`.
- Keep `.copier-answers.yml`: Copier finds the template and your answers in it.
- To add a part in C++: `uvx copier update --data native=cpp`. In a Python project also `rust` or `both`.
- To add a worker in Python to a Rust service: `uvx copier update --data worker=python`.
- To change the database of a service: `uvx copier update --data database=postgres` (or `sqlite`). Only one module knows which one it is. What is already stored does not move by itself.

<details>
<summary>If the wizard made your project before 2026-12-30</summary>

`.copier-answers.yml` names a temporary folder then. Set `_src_path` to `https://github.com/andretheile/copier-formwork.git` and `_commit` to `f692ba9`, commit, and update.

</details>

## For coding agents

You were given this address to start a project. This page is enough for that.

1. Choose the answers from what the human wants to build. Ask about what you cannot tell, at least the name, and GitHub or GitLab. Say which answers you chose for them.
2. Make the project in a folder that does not exist yet, with one `--data` for each answer:

   ```bash
   uvx copier copy --defaults --data project_name=trips --data language=rust --data kind=cli --data git_host=github --data integration_branch=main gh:andretheile/copier-formwork ./trips
   ```

   Take this address even if you have a clone: the project keeps it, and gets later versions from there.

3. Do what Copier prints then, until `just check` is green. `uv tool install rust-just` installs `just`. Rust projects need [Rust](https://rustup.rs), and with a page [Node](https://nodejs.org) too. Python services need Docker, and so does Postgres. On Windows, `just` works only in Git Bash; from PowerShell: `& 'C:\Program Files\Git\bin\bash.exe' -c 'just check'`.
4. Read the project's `AGENTS.md`. It says how to work there, and how to replace the example. A service has no sign-in: tell the human, and add one before it holds what not everybody may see.

| Question | Answers | If you say nothing |
|---|---|---|
| `project_name` | Lowercase letters, digits and hyphens | `my-service` |
| `language` | `rust`: the first choice. `python`: when most of the work sits in Python libraries, or for an AI agent | `python` |
| `kind` | `service`: answers over HTTP. `cli`: a command, only in Rust. `package`: a library. `agent`: an AI agent, only in Python | `service` |
| `git_host` | `github`, `gitlab` | `gitlab` |
| `integration_branch` | `main`: every change is merged there, which is simpler. `dev`: changes collect there until a release | `dev` |
| `frontend` | Only for a service. `vite`: a React page in the browser. `none` | `vite` |
| `database` | Only for a service. `sqlite`: one file, and enough while one program on one machine writes. `postgres`: when several write, or the machine does not keep its files. `none` | `sqlite` in Python, `none` in Rust |
| `native` | `cpp`: a part for a C++ library. Only in Python: `rust`, a part for fast code, and `both`. `none` | `none` |
| `worker` | Only for a service in Rust. `python`: a second program, for work that only a Python library can do. `none` | `none` |
| `evals` | Only in Python. `pytest`: a folder for tests that rate a model's answers. `off` | `pytest` for an agent, `off` otherwise |

So always name the language: it is `python` without an answer only because an update gives that answer to projects from before the question, and all of those are in Python.

[copier.yml](copier.yml) also asks for `description`, `author_name` (`TODO` until you give one), and in Python `package_name` and `python_version`.

## Contributing

Feedback and contributions are welcome, from a typo to a new kind of project.

- Is something wrong, missing or hard to understand? [Open an issue](https://github.com/andretheile/copier-formwork/issues/new).
- Do you want to change something? [CONTRIBUTING.md](CONTRIBUTING.md) says how to run the tests and what a pull request needs.

## License

Apache License 2.0. See [LICENSE](LICENSE).
