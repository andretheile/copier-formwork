# Contributing

Thank you for looking in here. Feedback and contributions are welcome, and you do not have to write code to help: where you got stuck is worth an issue too.

## Tell us something

[Open an issue](https://github.com/andretheile/copier-formwork/issues/new). If a generated project does not work, add its `.copier-answers.yml`, the command you ran and what it printed. Issues are public, so take out names and addresses that should not be.

## Change something

For more than a fix, please open an issue first. Then we agree on the direction before you put work into it.

1. Fork the repository and branch from `main`.
2. Install what the tests use:

   ```bash
   uv sync --extra dev
   uv run playwright install chromium
   ```

3. Make the change, with an end-to-end test that shows it as its user meets it. These tests matter more than all others: they click through the wizard, generate each kind of project and run its own checks.
4. Run the tests:

   ```bash
   uv run just check
   ```

   All of them need Docker, Rust, a C++ compiler and npm, and take more than ten minutes. Without one of these programs, the tests that need it are skipped, and CI runs them for you. `uv run just test` gives a quick answer while you work, and `uv run pytest tests/e2e -k service-bare` tests one kind of project.
5. Open a pull request into `main`. CI has to be green.

[`AGENTS.md`](AGENTS.md) says what is where and which rules hold. It is written for coding agents and just as true for people.

What you contribute is under the [Apache License 2.0](LICENSE), like the rest.

## For maintainers

**Releases.** Projects take the newest release, so a change on `main` reaches them only with the next one. Raise the last number of `version` in `pyproject.toml` in the pull request, as from 0.9.0 to 0.9.1. The middle one is Andre's to raise. After the merge, a workflow makes the release and its tag.

**Instructions for agents.** When a new generation of models comes out, type `/doctor prompt-audit` in Claude Code, here and in a freshly generated project: the audit does not read `template/AGENTS.md.jinja`. Then bring what it finds there into the template.
