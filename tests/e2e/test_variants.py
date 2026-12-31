"""Generate projects and hold each one to its own definition of done."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml
from playwright.sync_api import Page, expect
from projects import (
    VARIANTS,
    docker_runs,
    environment,
    generate,
    run,
    run_steps,
    write_lock_files,
)

from copier_formwork.server import generate_project


def _service(tmp_path: Path) -> Path:
    return generate_project(tmp_path / "svc", {**VARIANTS["service-full"], "project_name": "svc"})


@pytest.mark.parametrize("name", VARIANTS)
def test_a_generated_project_passes_its_own_checks(name: str, tmp_path: Path) -> None:
    answers = VARIANTS[name]
    project = generate(name, tmp_path)
    rust = answers.get("language") == "rust"
    if answers["kind"] == "service" and not docker_runs():
        without = "lint" if answers["database"] == "postgres" else "check" if rust else "test"
        run(project, "just", without)
        pytest.skip("Docker is not running: no end-to-end test of the image")
    # A password of one's own, where Compose reads it, holds for the recipes too.
    password = "DB_PASSWORD=a1b2c3\n"
    if name == "service-data":
        (project / ".env").write_text(password, encoding="utf-8")
    run(project, "just", "check")
    if not rust:
        # The version that CI and the image take, not the newest one on this computer.
        used = run(project, "uv", "run", "python", "--version")
        assert f"Python {answers.get('python_version', '3.14')}." in used
    if rust and answers["kind"] == "service":
        if answers["database"] == "postgres":
            (project / ".env").write_text(password, encoding="utf-8")
        run(project, "just", "e2e-image")
    if answers.get("evals") == "pytest":
        run(project, "just", "eval")

    for path in [*project.rglob("*.yml"), *project.rglob(".git*/**/*.yml")]:
        if ".venv" not in path.parts:
            assert yaml.safe_load(path.read_text(encoding="utf-8")), path


@pytest.mark.parametrize("name", ["rust-mixed", "service-mixed", "service-web"])
def test_the_runbook_raises_the_packages_and_nothing_else(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    write_lock_files(project)
    # Versions of long ago.
    older = {
        "uv.lock": ("uv", "lock", "--resolution", "lowest-direct"),
        "Cargo.lock": ("cargo", "update", "unicode-ident", "--precise", "1.0.12"),
    }
    old = [(lock, command) for name, command in older.items() for lock in project.rglob(name)]
    for lock, command in old:
        run(lock.parent, *command)
    run_steps(project, "git init -q && git add -A && git commit -qm Old")

    runbook = (project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
    chapter = runbook.split("## Newer versions of the packages")[1].split("\n## ")[0]
    (steps,) = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
    raises, check = steps.rstrip().rsplit("\n", 1)
    assert check == "just check"
    run_steps(project, raises)

    changed = {project / path for path in run(project, "git", "diff", "--name-only").splitlines()}
    assert changed == {lock for lock, _ in old}


def test_a_clone_on_windows_has_the_same_files(tmp_path: Path) -> None:
    project = generate_project(tmp_path / "rust-sqlite", dict(VARIANTS["rust-sqlite"]))
    run_steps(project, "git init && git add -A && git commit -m first")
    # As Git for Windows does if nobody tells it otherwise. A migration with other line ends has
    # another checksum, and the program would refuse a colleague's database.
    run_steps(tmp_path, "git clone -c core.autocrlf=true rust-sqlite clone")
    changed = [
        line
        for line in run(tmp_path / "clone", "git", "ls-files", "--eol").splitlines()
        if "w/crlf" in line
    ]
    assert not changed


def test_one_command_starts_a_python_service_with_its_page(tmp_path: Path, page: Page) -> None:
    project = generate("service-sqlite", tmp_path)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    env = {**environment(), "UVICORN_PORT": port}
    with subprocess.Popen(["just", "run"], cwd=project, env=env, start_new_session=True) as program:
        try:
            deadline = time.monotonic() + 60
            while subprocess.run(["curl", "-sf", f"http://127.0.0.1:{port}/api/ready"]).returncode:
                assert program.poll() is None and time.monotonic() < deadline
                time.sleep(0.2)
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_label("Name").fill("Ada")
            page.get_by_role("button", name="Greet").click()
            expect(page.get_by_role("listitem")).to_have_text("Ada")
        finally:
            if program.poll() is None:
                os.killpg(program.pid, signal.SIGINT)


@pytest.mark.parametrize("name", VARIANTS)
def test_the_agent_rules_fit_the_integration_branch(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    ci = ".github/workflows/ci.yml"
    ci = ci if VARIANTS[name]["git_host"] == "github" else ".gitlab-ci.yml"
    two_branches = VARIANTS[name]["integration_branch"] == "dev"
    for file in ("AGENTS.md", "CONTRIBUTING.md"):
        text = (project / file).read_text(encoding="utf-8")
        assert ("`dev`" in text) == two_branches, file
        assert "`main` or `main`" not in text, file
    jobs = yaml.safe_load((project / ci).read_text(encoding="utf-8"))
    jobs = jobs.get("jobs", jobs)
    assert ("target-branch" in jobs) == two_branches
    if two_branches and VARIANTS[name]["git_host"] == "github":
        # GitHub's own expressions come through the template as they are.
        gate = jobs["target-branch"]["steps"][0]
        assert gate["env"] == {"BASE": "${{ github.base_ref }}", "HEAD": "${{ github.head_ref }}"}


@pytest.mark.parametrize(
    ("name", "file", "good", "bad"),
    [
        # What a user meets but no other test of the project looks at.
        (
            "library-github",
            "pyproject.toml",
            "[tool.hatch.build.targets.wheel]",
            '[tool.hatch.build.targets.wheel]\nexclude = ["hello.py"]',
        ),
        ("agent-github", "src/{package}/__main__.py", "    print(run(query))", "    run(query)"),
        ("service-full", "Dockerfile", "ENV WEB_DIR=/web", "ENV WEB=/web"),
        ("service-full", "src/{package}/adapters/http/page.py", '"no-cache"', '"max-age=600"'),
        ("service-full", "frontend/src/style.css", "max-width: 40rem", "min-width: 40rem"),
        ("service-bare", "Dockerfile", ".api:app", ".app:api"),
        ("service-sqlite", "frontend/src/App.tsx", "now ?? before", "now"),
        ("rust-page", "web/src/api.ts", "'/api/settle'", "'/api/settled'"),
        ("rust-page", "web/src/style.css", "max-width: 40rem", "min-width: 40rem"),
        ("rust-sqlite", "web/src/App.tsx", "load(name)", "load('trip')"),
        ("rust-mixed", "crates/dates/src/lib.rs", "{}/meant", "{}/mean"),
        # The day in Greenwich, which is not always the one where the person is.
        (
            "rust-mixed",
            "web/src/api.ts",
            "toLocaleDateString('sv')",
            "toISOString().slice(0, 10)",
        ),
    ],
)
def test_the_end_to_end_tests_find_what_the_others_miss(
    name: str, file: str, good: str, bad: str, tmp_path: Path
) -> None:
    if name.startswith(("service", "rust-mixed")) and not docker_runs():
        pytest.skip("Docker is not running")
    project = generate(name, tmp_path)
    path = project / file.format(package=name.replace("-", "_"))
    text = path.read_text(encoding="utf-8")
    assert good in text
    path.write_text(text.replace(good, bad), encoding="utf-8")

    if name.startswith(("library", "service")):
        run(project, "uv", "sync", "--extra", "dev")  # The changed file may be about the package.
    run(project, "just", "test")
    with pytest.raises(AssertionError, match=r"test_greeting\.py|(settle|dates)\.spec\.ts"):
        run(project, "just", "e2e")


@pytest.mark.parametrize(
    ("crate", "line", "complaint"),
    [
        ("settle", "use axum::Router;", "axum"),
        ("settle", "pub fn shallow() {}", "missing documentation"),
        ("server", "use sqlx::Row;", "sqlx"),
    ],
)
def test_the_compiler_keeps_a_rust_module_behind_its_interface(
    crate: str, line: str, complaint: str, tmp_path: Path
) -> None:
    project = generate("rust-sqlite", tmp_path)
    module = project / "crates" / crate / "src" / "lib.rs"
    module.write_text(module.read_text(encoding="utf-8") + f"\n{line}\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=complaint):
        run(project, "just", "lint")


# A module that has grown from a file to a folder: what it offers, and how it works that out.
TRIPS = {
    "__init__.py": 'from .money import split\n\n__all__: list[str] = ["split"]\n',
    "money.py": '''
def split(cents: int, people: int) -> list[int]:
    """What each one pays. The first ones pay the cents that are left."""
    share, left = divmod(cents, people)
    return [_more(share, number < left) for number in range(people)]


def _more(share: int, more: bool) -> int:
    return share + more
'''.lstrip(),
}


@pytest.mark.parametrize(
    ("name", "module", "user"),
    [
        ("service-bare", "domain/trips", "src/{package}/adapters/http/trips.py"),
        ("library-gitlab", "trips", "tests/test_trips.py"),
        ("agent-github", "tools/trips", "src/{package}/agent.py"),
    ],
)
def test_a_python_module_is_used_only_through_its_interface(
    name: str, module: str, user: str, tmp_path: Path
) -> None:
    project, package = generate(name, tmp_path), name.replace("-", "_")
    folder = project / "src" / package / module
    folder.mkdir()
    for file, code in TRIPS.items():
        (folder / file).write_text(code, encoding="utf-8")
    chapter = project / "docs" / "architecture" / "05-building-blocks.md"
    line = f"| `src/{package}/{module}/` | Trips | How a sum is split |\n"
    chapter.write_text(chapter.read_text(encoding="utf-8") + line, encoding="utf-8")
    caller = project / user.format(package=package)
    before = caller.read_text(encoding="utf-8") if caller.exists() else ""
    dotted = f"{package}.{module.replace('/', '.')}"

    def use(line: str) -> None:
        caller.write_text(f"{line}  # noqa: F401\n{before}", encoding="utf-8")
        run(project, "just", "fmt")

    use(f"from {dotted} import split")
    run(project, "just", "lint")
    run(project, "just", "test")
    for past in (f"from {dotted}.money import split", f"from {dotted}.money import _more"):
        use(past)
        with pytest.raises(AssertionError, match=f"imports {dotted}.money.* hides"):
            run(project, "just", "test")


def test_a_python_module_says_what_its_caller_needs_to_know(tmp_path: Path) -> None:
    project = generate("library-gitlab", tmp_path)
    module = project / "src" / "library_gitlab" / "hello.py"
    text = module.read_text(encoding="utf-8")
    module.write_text(f"{text}\n\ndef _own() -> None:\n    pass\n", encoding="utf-8")
    run(project, "just", "lint")
    module.write_text(f"{text}\n\ndef shallow() -> None:\n    pass\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="Missing docstring in public function"):
        run(project, "just", "lint")


@pytest.mark.parametrize(
    ("name", "file", "bad", "rule"),
    [
        (
            "service-bare",
            "src/service_bare/domain/hello.py",
            "def _bad() -> str:\n    return 123\n",
            "invalid-explicit-return",
        ),
        (
            "library-github",
            "tests/test_names.py",
            'def _bad() -> None:\n    closest(123, ["Ada"])\n',
            "invalid-argument-type",
        ),
        (
            "library-gitlab",
            "tests/test_area.py",
            'def _bad() -> None:\n    covered("not outlines")\n',
            "invalid-argument-type",
        ),
        # SQL that is put together from what somebody typed.
        (
            "service-sqlite",
            "src/service_sqlite/adapters/storage/storage.py",
            "async def _bad(database: Database, name: str) -> None:\n"
            "    await database.run(f\"DELETE FROM guest WHERE name = '{name}'\")\n",
            "invalid-argument-type",
        ),
    ],
)
def test_ty_catches_type_errors_in_python_and_native_stubs(
    name: str, file: str, bad: str, rule: str, tmp_path: Path
) -> None:
    project = generate(name, tmp_path)
    target = project / file
    target.write_text(target.read_text(encoding="utf-8") + f"\n\n{bad}", encoding="utf-8")
    with pytest.raises(AssertionError, match=rule):
        run(project, "just", "lint")


@pytest.mark.parametrize(
    ("name", "file", "good", "bad"),
    [
        ("library-github", "parts/names/src/lib.rs", "x != y", "x == y"),
        ("library-gitlab", "parts/area/src/area.cpp", "return c2::Area(", "return -c2::Area("),
        ("rust-geometry", "crates/area/src/area.cpp", "return c2::Area(", "return -c2::Area("),
    ],
)
def test_a_change_in_a_part_reaches_the_code_that_uses_it(
    name: str, file: str, good: str, bad: str, tmp_path: Path
) -> None:
    project = generate(name, tmp_path)
    run(project, "just", "test")
    source = project / file
    text = source.read_text(encoding="utf-8")
    assert good in text
    source.write_text(text.replace(good, bad), encoding="utf-8")
    with pytest.raises(
        AssertionError, match=r"test_(names|area)\.py|ground_counts_once\w* \.\.\. FAILED"
    ):
        run(project, "just", "test")


@pytest.fixture(scope="module")
def mermaid(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What GitHub and GitLab draw the diagrams with."""
    folder = tmp_path_factory.mktemp("mermaid")
    run(folder, "npm", "pack", "--silent", "mermaid@11.17.2")
    run(folder, "tar", "xf", "mermaid-11.17.2.tgz")
    return folder / "package" / "dist" / "mermaid.min.js"


@pytest.mark.parametrize("name", VARIANTS)
def test_the_guide_for_agents_speaks_of_what_is_there(name: str, tmp_path: Path) -> None:
    """An agent takes each line at its word, also one about a part that this project lacks."""
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    text = (project / "AGENTS.md").read_text(encoding="utf-8")

    recipes = json.loads(run(project, "just", "--dump", "--dump-format", "json"))["recipes"]
    named = set(re.findall(r"`just ([\w-]+)", text))
    assert "check" in named
    assert not named - set(recipes)

    package = f"src/{name.replace('-', '_')}"
    made_later = ("feat/", "fix/", "chore/", "origin/", "test-results/", "e2e/test-results/")
    for path in re.findall(r"`([\w.*/-]+(?:/|\.(?:md|py|rs|toml|ts)))`", text):
        if path.startswith(("/", *made_later)):
            continue
        places = [path, f"{package}/{path}", f"**/{path}"]
        assert any(any(project.glob(place)) for place in places), path

    parts = {
        "registry": f"{package}/registry.py",
        "storage/": "crates/storage" if "crates/" in text else f"{package}/adapters/storage",
        "FastAPI": f"{package}/api.py",
        "frontend": "frontend",
        "crates/area": "crates/area",
        "crates/dates": "crates/dates",
        "workers/dates": "workers/dates",
        "hooks": ".pre-commit-config.yaml",
    }
    for word, path in parts.items():
        assert (word in text) == (project / path).exists(), word
    assert ("Postgres" in text) == (VARIANTS[name].get("database") == "postgres")
    page = VARIANTS[name].get("frontend") == "vite"
    assert ("(docs/ui.md)" in text) == (project / "docs" / "ui.md").is_file() == page


@pytest.mark.parametrize("name", VARIANTS)
def test_the_architecture_can_be_read(name: str, tmp_path: Path, mermaid: Path, page: Page) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    page.add_script_tag(path=mermaid)
    drawn = 0
    for chapter in (project / "docs").rglob("*.md"):
        text = chapter.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)", text):
            assert "://" in target or (chapter.parent / target).exists(), (chapter.name, target)
        for diagram in re.findall(r"```mermaid\n(.*?)```", text, flags=re.DOTALL):
            drawn += 1
            page.evaluate("([id, text]) => mermaid.render(id, text)", [f"d{drawn}", diagram])
    service, worker = VARIANTS[name]["kind"] == "service", "worker" in VARIANTS[name]
    assert drawn == 3 + service + worker


@pytest.mark.parametrize(
    ("name", "part", "recipe"),
    [
        ("rust-library", "crates/trips", "docs"),
        ("rust-api", "workers/trips", "docs"),
        ("service-bare", "src/service_bare/trips", "test"),
    ],
)
def test_a_new_part_needs_its_line_in_the_architecture(
    name: str, part: str, recipe: str, tmp_path: Path
) -> None:
    project = generate(name, tmp_path)
    (project / part).mkdir()
    (project / part / "__init__.py").touch()
    with pytest.raises(AssertionError, match=f"has no line for[^$]*{part}|{part}[^$]*has no line"):
        run(project, "just", recipe)

    chapter = project / "docs" / "architecture" / "05-building-blocks.md"
    line = f"| `{part}/` | Trips | How they are kept |\n"
    chapter.write_text(chapter.read_text(encoding="utf-8") + line, encoding="utf-8")
    run(project, "just", recipe)

    shutil.rmtree(project / part)
    with pytest.raises(AssertionError, match="which is gone|is out of date"):
        run(project, "just", recipe)


def test_a_new_worker_is_found_by_the_recipes(tmp_path: Path) -> None:
    project = generate("rust-api", tmp_path)
    worker = project / "workers" / "club-trips"
    shutil.copytree(project / "workers" / "dates", worker)
    addresses = ["$DATES_URL/health", "$CLUB_TRIPS_URL/health"]
    answers = run(project, "just", "with-workers", "curl", "--fail-with-body", *addresses)
    assert answers.count('{"status":"ok"}') == 2

    # One that does not start says why, and which one it is. Nothing after that hides it.
    main = (worker / "main.py").read_text(encoding="utf-8")
    (worker / "main.py").write_text("import trains\n", encoding="utf-8")
    with pytest.raises(AssertionError) as told:
        run(project, "just", "with-workers", "true")
    assert "No module named 'trains'" in str(told.value)
    assert "workers/club-trips/ does not start" in str(told.value)
    assert "kill: " not in str(told.value)
    (worker / "main.py").write_text(main, encoding="utf-8")

    (worker / "trips.py").write_text("import os\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="`os` imported but unused"):
        run(project, "just", "lint")
    (worker / "tests" / "test_trips.py").write_text("def test_trips():\n    assert 0\n", "utf-8")
    with pytest.raises(AssertionError, match=r"FAILED tests/test_trips\.py"):
        run(project, "just", "test")


def test_a_route_takes_a_large_request_once_it_says_so_as_the_guide_does(tmp_path: Path) -> None:
    answers = {"language": "rust", "kind": "service", "frontend": "none", "database": "none"}
    project = generate_project(tmp_path / "large", {**answers, "project_name": "large"})
    expense = {"payer": "Ada", "cents": 100, "shared_by": ["Ada", "Ben"]}
    large = tmp_path / "large.json"
    large.write_text(json.dumps([expense] * 50_000), encoding="utf-8")
    assert large.stat().st_size > 3_000_000

    def answer() -> str:
        run(project, "cargo", "build", "--quiet", "--package", "server")
        command = ["cargo", "run", "--quiet", "--package", "server"]
        env = {**environment(), "PORT": "0"}
        with subprocess.Popen(
            command, cwd=project, env=env, stdout=subprocess.PIPE, text=True
        ) as program:
            try:
                assert program.stdout
                address = program.stdout.readline().removeprefix("listening on ").strip()
                sent = ["--data-binary", f"@{large}", "--header", "content-type: application/json"]
                return run(
                    project, "curl", "--silent", "--show-error", *sent, f"{address}/api/settle"
                )
            finally:
                program.terminate()

    assert "length limit exceeded" in answer()

    guide = (project / "AGENTS.md").read_text(encoding="utf-8")
    (limit,) = re.findall(r"`post\(\w+\)(\.layer\(.+?\))`", guide)
    api = project / "crates" / "server" / "src" / "api.rs"
    text = api.read_text(encoding="utf-8").replace("post(settle)", f"post(settle){limit}")
    text = text.replace("extract::State;", "extract::{DefaultBodyLimit, State};")
    api.write_text(text, encoding="utf-8")
    assert json.loads(answer()) == [{"from": "Ben", "to": "Ada", "cents": 2_500_000}]


@pytest.mark.parametrize(
    ("name", "library", "home"),
    [
        ("rust-api", 'axum = { version = "0.8", default-features = false }', "server"),
        # Under another name too.
        ("rust-api", 'ask = { package = "reqwest", version = "0.13" }', "dates"),
        ("rust-sqlite", 'sqlx = { version = "0.9", default-features = false }', "storage"),
    ],
)
def test_a_rule_cannot_reach_for_http_or_the_database(
    name: str, library: str, home: str, tmp_path: Path
) -> None:
    project = generate(name, tmp_path)
    rules = project / "crates" / "settle" / "Cargo.toml"
    text = rules.read_text(encoding="utf-8")
    rules.write_text(text.replace("[dependencies]", f"[dependencies]\n{library}"), encoding="utf-8")
    with pytest.raises(AssertionError, match=f"crates/settle uses .*only crates/{home} may"):
        run(project, "just", "test")


def test_a_second_worker_gets_a_crate_that_may_ask_it(tmp_path: Path) -> None:
    project = generate("rust-api", tmp_path)
    crate = project / "crates" / "trips"
    shutil.copytree(project / "crates" / "dates", crate)
    about = (crate / "Cargo.toml").read_text(encoding="utf-8")
    (crate / "Cargo.toml").write_text(about.replace('"dates"', '"trips"'), encoding="utf-8")
    look = ["cargo", "test", "--quiet", "--package", "server", "--test", "borders"]
    with pytest.raises(
        AssertionError, match="crates/trips uses `reqwest`, which only crates/dates"
    ):
        run(project, *look)

    # As the guide says.
    borders = project / "crates" / "server" / "tests" / "borders.rs"
    text = borders.read_text(encoding="utf-8").replace('&["dates"]', '&["dates", "trips"]')
    borders.write_text(text, encoding="utf-8")
    run(project, *look)


@pytest.mark.parametrize(
    "line",
    [
        "from svc.adapters.storage import Storage",
        "from svc.adapters import storage",
        "import svc.settings",
        "from ..adapters import storage",
        "from .. import api",
        "import httpx",
    ],
)
def test_the_domain_cannot_import_outward(line: str, tmp_path: Path) -> None:
    project = _service(tmp_path)
    tests = [sys.executable, "-m", "pytest", "-q", "tests/test_microarchitecture.py"]
    tests.append("--noconftest")  # That one needs the project's own packages.
    leak = project / "src" / "svc" / "domain" / "leak.py"

    # The words alone are no import.
    leak.write_text('"""Knows nothing of fastapi, psycopg or svc.adapters."""\n', encoding="utf-8")
    assert subprocess.run(tests, cwd=project, check=False, capture_output=True).returncode == 0
    leak.write_text(f"{line}\n", encoding="utf-8")
    assert subprocess.run(tests, cwd=project, check=False, capture_output=True).returncode == 1
