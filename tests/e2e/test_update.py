"""A project made with the wizard can take later changes of the template."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from copier import run_copy, run_update
from projects import VARIANTS, docker_runs, environment, run, run_steps

from copier_formwork import server
from copier_formwork.paths import REPOSITORY, template_commit, template_root

ANSWERS = {"project_name": "demo", "kind": "package", "git_host": "github"}


def _git(folder: Path, *arguments: str) -> str:
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    done = subprocess.run(
        ["git", *identity, *arguments], cwd=folder, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def _commit_all(folder: Path) -> str:
    _git(folder, "add", "-A")
    _git(folder, "commit", "-q", "-m", "A change")
    return _git(folder, "rev-parse", "HEAD")


def _answers(project: Path) -> dict[str, str]:
    return yaml.safe_load((project / ".copier-answers.yml").read_text(encoding="utf-8"))


def test_the_answers_name_the_public_repository_and_a_commit(tmp_path: Path) -> None:
    answers = _answers(server.generate_project(tmp_path / "demo", ANSWERS))
    assert answers["_src_path"] == REPOSITORY
    assert answers["_commit"] == template_commit() == _git(template_root(), "rev-parse", "HEAD")


def test_without_a_known_commit_the_answers_name_no_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "template_commit", lambda: None)
    answers = _answers(server.generate_project(tmp_path / "demo", ANSWERS))
    assert "_src_path" not in answers and "_commit" not in answers


@pytest.fixture
def template(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """This template in a repository of its own, which the wizard names as the source."""
    folder = tmp_path / "template"
    folder.mkdir()
    shutil.copy2(template_root() / "copier.yml", folder)
    shutil.copytree(template_root() / "template", folder / "template")
    _git(folder, "init", "-q")
    commit = _commit_all(folder)
    monkeypatch.setattr(server, "REPOSITORY", str(folder))
    monkeypatch.setattr(server, "template_commit", lambda: commit)
    return folder


def test_a_project_from_before_the_language_question_stays_in_python(
    template: Path, tmp_path: Path
) -> None:
    project = server.generate_project(tmp_path / "demo", ANSWERS)
    answers = project / ".copier-answers.yml"
    text = answers.read_text(encoding="utf-8")
    assert "language: python\n" in text
    answers.write_text(text.replace("language: python\n", ""), encoding="utf-8")
    _git(project, "init", "-q")
    _commit_all(project)

    run_update(project, defaults=True, overwrite=True, quiet=True)

    assert _answers(project)["language"] == "python"
    assert (project / "pyproject.toml").is_file() and not (project / "Cargo.toml").exists()


def test_a_python_project_that_has_grown_gets_a_part_in_rust(
    template: Path, tmp_path: Path
) -> None:
    project = server.generate_project(tmp_path / "demo", ANSWERS)
    _git(project, "init", "-q")
    _commit_all(project)
    assert not (project / "parts").exists()

    run_update(project, data={"native": "rust"}, defaults=True, overwrite=True, quiet=True)

    env = environment()
    program = "from demo import closest; print(closest('adda', ['Ben', 'Ada']))"
    command = ["uv", "run", "python", "-c", program]
    done = subprocess.run(command, cwd=project, env=env, check=True, capture_output=True, text=True)
    assert done.stdout == "Ada\n"


# What a project adds to its storage by itself: a method before the last one, and its test.
COUNT = {
    "rust-sqlite": """    /// How many expenses a group has.
    pub async fn count(&self, group: &str) -> Result<i64, Error> {
        let query = "SELECT count(*) FROM expense WHERE group_name = $1";
        sqlx::query_scalar(query).bind(group).fetch_one(&self.0).await.map_err(Error)
    }

""",
    "service-sqlite": """    async def count(self, name: str) -> int:
        \"\"\"How often somebody was here.\"\"\"
        query = "SELECT count(*) FROM guest WHERE name = $1"
        [(count,)] = await self._database.run(query, name)
        return count

""",
}
COUNTED = {
    "rust-sqlite": """
#[tokio::test]
async fn expenses_are_counted() {
    let storage = storage().await;
    storage.add("counted", &paid("Ada", 100)).await.unwrap();
    assert_eq!(storage.count("counted").await.unwrap(), 1);
}
""",
    "service-sqlite": """

def test_visits_are_counted(database_url: str) -> None:
    async def visits() -> int:
        async with Storage.open(database_url) as storage:
            await storage.add("counted")
            return await storage.count("counted")

    assert asyncio.run(visits()) == 1
""",
}


def _grown(name: str, tmp_path: Path) -> Path:
    """A project that has written something itself, and committed it."""
    answers = {**VARIANTS[name], "project_name": "demo", "frontend": "none"}
    project = server.generate_project(tmp_path / "demo", answers)
    rust = name.startswith("rust")
    storage = project / ("crates/storage" if rust else "src/demo/adapters/storage")
    code = storage / ("src/lib.rs" if rust else "storage.py")
    tests = storage / "tests/storage.rs" if rust else project / "tests/test_storage.py"
    text = code.read_text(encoding="utf-8")
    last = "    /// Whether the database answers" if rust else "    async def is_ready"
    assert last in text
    code.write_text(text.replace(last, COUNT[name] + last), encoding="utf-8")
    tests.write_text(tests.read_text(encoding="utf-8") + COUNTED[name], encoding="utf-8")
    note = storage / "migrations" / "0002_note.sql"
    note.write_text("CREATE TABLE note (text TEXT NOT NULL);\n", encoding="utf-8")
    if not rust:
        run(project, "uv", "sync", "--extra", "dev")
    run(project, "just", "lint")
    _git(project, "init", "-q")
    _commit_all(project)
    return project


@pytest.mark.parametrize("name", COUNT)
def test_a_service_that_has_grown_moves_to_another_database(
    name: str, template: Path, tmp_path: Path
) -> None:
    """Without a change to what the project has written itself."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    project = _grown(name, tmp_path)
    rust = name.startswith("rust")

    run_update(project, data={"database": "postgres"}, defaults=True, overwrite=True, quiet=True)

    driver = "crates/storage/src/lib.rs" if rust else "src/demo/adapters/storage/database.py"
    assert ("PgPool" if rust else "psycopg") in (project / driver).read_text(encoding="utf-8")
    for recipe in ("lint", "docs", "test", "e2e") if rust else ("lint", "test", "e2e"):
        run(project, "just", recipe)


def test_a_rust_service_that_has_grown_gets_parts_in_other_languages(
    template: Path, tmp_path: Path
) -> None:
    project = _grown("rust-sqlite", tmp_path)

    parts = {"native": "cpp", "worker": "python"}
    run_update(project, data=parts, defaults=True, overwrite=True, quiet=True)

    run(project, "just", "check")
    tests = (project / "crates/server/tests/e2e.rs").read_text(encoding="utf-8")
    assert "covered" in tests and "vor drei Tagen" in tests


@pytest.mark.parametrize(
    ("folder", "file", "command"),
    [
        ("docs/architecture", "runtime.md", "git show"),
        ("src/{{ package_name }}/adapters/postgres", "__init__.py", "git checkout"),
    ],
)
def test_an_update_that_takes_a_file_away_says_where_your_own_words_are(
    folder: str,
    file: str,
    command: str,
    template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = template / "template" / folder / file
    old.parent.mkdir(exist_ok=True)
    old.write_text("# As it came\n", encoding="utf-8")
    before = _commit_all(template)
    monkeypatch.setattr(server, "template_commit", lambda: before)
    answers = {**ANSWERS, "kind": "service", "database": "postgres"}
    project = server.generate_project(tmp_path / "demo", answers)
    place = folder.replace("{{ package_name }}", "demo")
    page = project / place / file
    page.parent.mkdir(exist_ok=True)
    page.write_text("# As it came\n\n# A worker sends the mail.\n", encoding="utf-8")
    _git(project, "init", "-q")
    _commit_all(project)
    old.unlink()
    _commit_all(template)

    update = [sys.executable, "-m", "copier", "update", "--defaults"]
    done = subprocess.run(update, cwd=project, check=True, capture_output=True, text=True)

    assert not page.exists()
    lines = [line.strip() for line in done.stderr.splitlines()]
    told = next(line for line in lines if line.startswith(command) and place in line)
    shown = _git(project, *told.split()[1:])
    assert "A worker sends the mail." in (page.read_text("utf-8") if page.exists() else shown)


def test_a_service_from_before_says_goodbye_to_the_tools_of_an_agent(
    template: Path, tmp_path: Path
) -> None:
    """Copier leaves a file where it is once the template excludes it: the message has to help."""
    questions = template / "copier.yml"
    now = questions.read_text(encoding="utf-8")
    # Up to 0.5.0 a service had them too.
    tools = r"kind != 'agent'( %}(?:src/{{ package_name }}/|tests/test_)(?:registry|tool))"
    questions.write_text(re.sub(tools, r"kind == 'package'\1", now), encoding="utf-8")
    before = _commit_all(template)
    questions.write_text(now, encoding="utf-8")
    _commit_all(template)
    project = tmp_path / "demo"
    answers = {"project_name": "demo", "database": "none", "frontend": "none"}
    run_copy(str(template), project, answers, vcs_ref=before, defaults=True, quiet=True)
    run(project, "uv", "sync", "--extra", "dev")
    _git(project, "init", "-q")
    _commit_all(project)

    command = [sys.executable, "-m", "copier", "update", "--defaults"]
    done = subprocess.run(command, cwd=project, check=True, capture_output=True, text=True)

    assert (project / "src" / "demo" / "registry.py").is_file()
    with pytest.raises(AssertionError, match="has no line for them"):
        run(project, "just", "test")
    told = next(line.strip() for line in done.stderr.splitlines() if "git rm" in line)
    _git(project, *told.split()[1:])
    run(project, "just", "lint")
    run(project, "just", "test")


CLUB = """from playwright.sync_api import Page, expect


def test_the_club_is_named(page: Page, address: str) -> None:
    page.goto(address)
    expect(page.get_by_role("heading", name="Our club")).to_be_visible()
"""


def _template_of(version: str, tmp_path: Path) -> tuple[Path, str]:
    """The template as it was released, and its commit. Without it here: `git fetch --tags`."""
    template = tmp_path / "template"
    template.mkdir()
    _git(template, "init", "-q")
    old = tmp_path / "old.tar"
    _git(template_root(), "archive", f"--output={old}", version, "copier.yml", "template")
    run(template, "tar", "xf", str(old))
    return template, _commit_all(template)


def _bring_up_to_date(template: Path) -> None:
    shutil.rmtree(template / "template")
    shutil.copytree(template_root() / "template", template / "template")
    shutil.copy2(template_root() / "copier.yml", template)
    _commit_all(template)


def test_the_holes_that_a_rust_service_knows_about_outlive_an_update(tmp_path: Path) -> None:
    template, before = _template_of("v0.9.1", tmp_path)
    project = tmp_path / "demo"
    answers = {**VARIANTS["rust-sqlite"], "project_name": "demo"}
    run_copy(str(template), project, answers, vcs_ref=before, defaults=True, quiet=True)
    known = project / "deny.toml"
    ours = '\n[advisories]\nignore = ["RUSTSEC-2026-0001"]\n'
    known.write_text(known.read_text(encoding="utf-8") + ours, encoding="utf-8")
    _git(project, "init", "-q")
    _commit_all(project)
    _bring_up_to_date(template)

    update = [sys.executable, "-m", "copier", "update", "--defaults"]
    done = subprocess.run(update, cwd=project, check=True, capture_output=True, text=True)

    assert ours in known.read_text(encoding="utf-8")
    assert (project / "crates" / "server" / "tests" / "borders.rs").is_file()
    told = done.stderr[done.stderr.index("Read `git status`") :]
    assert "`[bans]` in `deny.toml`" in told
    assert "\n\n\n" not in told


def test_a_page_from_before_react_goes_on_as_the_update_says(tmp_path: Path) -> None:
    """From the real version 0.8.0, whose page was one file and had an image of its own."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    template, before = _template_of("v0.8.0", tmp_path)
    project = tmp_path / "demo"
    answers = {"project_name": "demo", "git_host": "github"}
    run_copy(str(template), project, answers, vcs_ref=before, defaults=True, quiet=True)
    page = project / "frontend" / "src" / "main.ts"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace("<h1>demo</h1>", "<h1>Our club</h1>"), encoding="utf-8")
    own = project / "tests" / "e2e" / "test_club.py"
    own.write_text(CLUB, encoding="utf-8")
    _git(project, "init", "-q")
    _commit_all(project)
    _bring_up_to_date(template)

    update = [sys.executable, "-m", "copier", "update", "--defaults"]
    done = subprocess.run(update, cwd=project, check=True, capture_output=True, text=True)

    assert "Our club" in page.read_text(encoding="utf-8")
    keep = [line.strip() for line in done.stderr.splitlines() if " frontend/" in line]
    commands = [line for line in keep if line.startswith(("git checkout", "rm "))]
    assert len(commands) == 2, done.stderr
    run_steps(project, "\n".join(commands))
    run(project, "uv", "sync", "--extra", "dev")
    run(project, "uv", "run", "playwright", "install", "chromium")
    run(project, "just", "check")


def test_an_update_says_only_what_concerns_the_project(template: Path, tmp_path: Path) -> None:
    project = server.generate_project(tmp_path / "demo", {**VARIANTS["rust-command"]})
    _git(project, "init", "-q")
    _commit_all(project)
    command = [sys.executable, "-m", "copier", "update", "--defaults"]
    done = subprocess.run(command, cwd=project, check=True, capture_output=True, text=True)
    told = done.stderr[done.stderr.index("Read `git status`") :]
    assert "arc42" in told
    assert not re.search(r"Python|uv\.lock|__init__", told)
    assert "\n\n\n" not in told


def test_an_update_takes_the_newest_release_and_not_what_came_after(
    template: Path, tmp_path: Path
) -> None:
    """Also for a project from before the first release, whose answers name a bare commit."""
    project = server.generate_project(tmp_path / "demo", ANSWERS)
    _git(project, "init", "-q")
    _commit_all(project)
    for rule, tag in [("Released.", "v0.2.0"), ("Not released yet.", None)]:
        rules = template / "template" / "CONTRIBUTING.md.jinja"
        rules.write_text(rules.read_text(encoding="utf-8") + f"\n{rule}\n", encoding="utf-8")
        _commit_all(template)
        if tag:
            _git(template, "tag", tag)

    run_update(project, defaults=True, overwrite=True, quiet=True)

    text = (project / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "Released." in text and "Not released yet." not in text
    assert _answers(project)["_commit"] == "v0.2.0"


def test_an_update_brings_the_template_change_and_keeps_the_project_change(
    template: Path, tmp_path: Path
) -> None:
    folder = template
    project = server.generate_project(tmp_path / "demo", ANSWERS)
    readme = project / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\nOur own line.\n", encoding="utf-8")
    _git(project, "init", "-q")
    _commit_all(project)

    rules = folder / "template" / "CONTRIBUTING.md.jinja"
    rules.write_text(rules.read_text(encoding="utf-8") + "\nA new rule.\n", encoding="utf-8")
    newer = _commit_all(folder)
    run_update(project, defaults=True, overwrite=True, quiet=True)

    assert "A new rule." in (project / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "Our own line." in readme.read_text(encoding="utf-8")
    assert newer.startswith(_answers(project)["_commit"])
