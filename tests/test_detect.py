"""What the scan finds in a repository, and the profile it recommends from it."""

import tempfile
import unittest
from pathlib import Path

from helpers import CONVENTIONAL, Repo

import config
import scan

KEEPS_OFF_HOST = (
    "Never install Node or run tests on the host.",
    "Do not run npm or pnpm on your machine; use the dev container.",
    "There is no node on the host: everything goes through docker compose.",
    "All commands must be run inside the api container.",
    "Always run every command inside the container.",
    "- Tests only run in Docker (`docker compose run --rm api pytest`).",
    "Don't run pytest\nlocally, the database is missing.",
    "The host has no pnpm.",
    "不要在本機安裝 node 或跑測試，一律用 Docker。",
    "host 上沒有 node 和 pnpm。",
    "所有指令都必須在容器內執行。",
    "测试只能在容器里运行。",
    "禁止在宿主机上运行 npm。",
    "Never run npm outside the container.",
    "Node is not installed on the host.",
    "測試不可在本機執行。",
    "npm 指令禁止在本機執行",
    "這台 host 上沒有 node、pnpm、npm。任何 node 的套件指令都要在容器裡跑：",
)
LEAVES_HOST_ALONE = (
    "Wrap every page in the `Container` component.",
    "Content must always be placed in a container element.",
    "Use container queries, no media queries.",
    "Run `docker compose up` to start the database container, then `npm test`.",
    "You can also run the tests in a container.",
    "The image is built and pushed to the container registry.",
    "There is no npm package for this yet.",
    "Never commit node_modules.",
    "Do not run the deploy script locally.",
    "Run the tests locally before you push.",
    "Do not push without running the tests locally.",
    "版面一律使用 container 元件包住內容。",
    "沒有 node_modules 時先執行 npm install。",
    "推送前先在本機跑測試。",
    "不要在本機執行部署指令。",
    "不要把金鑰存在本機。",
    "Don't forget to run the tests locally before pushing.",
    "Do not open a PR until you have run the tests locally.",
    "Do not run the deploy job before the tests pass locally.",
    "If you cannot run the tests locally, say so in the PR.",
    "If Node is not installed on the host, install it with nvm.",
    "Postgres must run in Docker before you start the tests.",
    "All tests run in a container on CI.",
    "別忘了在本機跑測試。",
    "在本機跑完測試前不要推送。",
    "不要在本機跑完測試前就推送。",
    "特別注意：先在本機執行測試。",
    "所有服務都在容器中執行。",
    "資料庫必須在容器中執行。",
    "如果本機沒有 node，先安裝。",
)


class HostRuleTest(unittest.TestCase):
    def test_a_rule_that_keeps_tools_off_the_host_is_heard(self):
        for text in KEEPS_OFF_HOST:
            self.assertTrue(scan.keeps_tools_off_host("# Rules\n\n%s\n" % text), text)

    def test_a_container_in_another_sense_is_not_one(self):
        for text in LEAVES_HOST_ALONE:
            self.assertFalse(scan.keeps_tools_off_host("# Rules\n\n%s\n" % text), text)
        self.assertFalse(scan.keeps_tools_off_host("\n".join("- " + t for t in LEAVES_HOST_ALONE)))

    def test_a_project_with_a_container_component_keeps_its_checks(self):
        repo = Repo(CONVENTIONAL, {"CLAUDE.md": "Wrap pages in the Container component.\n",
                                   "package.json": '{"scripts": {"test": "vitest"}}',
                                   ".github/workflows/ci.yml": "on: pull_request\njobs:\n  t:\n    steps:\n"
                                                               "      - run: make check\n"})
        try:
            profile = config.defaults(repo.scan())
            self.assertIn("npm run test", [v["run"] for v in profile["verify"]])
            self.assertEqual(profile["worktree_setup"], ["npm install --no-package-lock"])
        finally:
            repo.close()


class OneSuiteOnceTest(unittest.TestCase):
    def verify(self, project, ci):
        return [v["run"] for v in config.defaults({
            "commands": [{"folder": ".", "commands": {"test": project}}],
            "ci_steps": [{"cwd": ".", "run": ci}]})["verify"]]

    def test_one_suite_written_two_ways_is_one_check(self):
        for project, ci in (
                ("python3 -m unittest discover -s tests -t .", "python -m unittest discover -s tests -v"),
                ("python3 -m unittest discover -s tests", "python -m unittest discover -v -s tests"),
                ("pytest", "python -m pytest -q"), ("python3 -m pytest", "pytest --verbose"),
                ("go test ./...", "go test -v ./..."), ("npm run test", "npm test"),
                ("mvn -q test", "mvn -B test"), ("./gradlew test", "./gradlew test --no-daemon"),
                ("dotnet test", "dotnet test --no-build --verbosity normal"), ("dotnet test", "dotnet test -c Release --nologo"),
                ("vendor/bin/phpunit", "./vendor/bin/phpunit"), ("./mvnw -q test", "mvn -B test"),
                ("sh gradlew test", "gradle test")):
            self.assertEqual(self.verify(project, ci), [project], ci)

    def test_another_suite_stays_a_check_of_its_own(self):
        for project, ci in (("pytest", "pytest tests/e2e"), ("npm run test", "npm run test:e2e"),
                            ("python3 -m unittest discover -s tests", "python -m unittest discover -s checks"),
                            ("make test", "docker run -v .:/app app test")):
            self.assertEqual(self.verify(project, ci), [project, ci])

    def test_a_step_that_installs_and_tests_is_a_check(self):
        for ci in ("yarn ci:test", "pnpm ci:lint", "npm ci; npm run test:ci", "pip install -r requirements.txt; pytest tests/api"):
            self.assertEqual(self.verify("pytest", ci), ["pytest", ci])

    def test_what_ci_runs_stays_when_the_project_commands_go(self):
        for project, ci in (("npm run test", "npm test"), ("pytest", "python -m pytest")):
            profile = config.defaults({"rule_hints": {"never_on_host": True},
                                       "commands": [{"folder": ".", "commands": {"test": project}}],
                                       "ci_steps": [{"cwd": ".", "run": ci}, {"cwd": ".", "run": ci + " -q"}]})
            self.assertEqual([v["run"] for v in profile["verify"]], [ci])

    def test_installing_what_the_tests_need_is_no_check(self):
        self.assertEqual(self.verify("pytest", "pip install -r requirements-test.txt"), ["pytest"])
        self.assertEqual(self.verify("pytest", 'python -m pip install -e ".[test]"'), ["pytest"])


class TrailerTest(unittest.TestCase):
    def attribution(self, count, body=""):
        repo = Repo(["feat: change %d%s" % (i, body) for i in range(count)])
        try:
            found = repo.scan()
            return found["commit"]["ai_attribution"]["value"], config.defaults(found)["commit"]["ai_attribution"]
        finally:
            repo.close()

    def test_a_history_without_a_trailer_recommends_none(self):
        self.assertEqual(self.attribution(10), ("none", "forbidden"))

    def test_a_short_history_or_one_with_trailers_does_not(self):
        self.assertEqual(self.attribution(9), ("unknown", "allowed"))
        self.assertEqual(self.attribution(10, "\n\nCo-Authored-By: Claude <noreply@anthropic.com>"), ("used", "allowed"))


class ToolchainTest(unittest.TestCase):
    def found(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in files.items():
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
                if rel.endswith(("gradlew", "mvnw")):
                    path.chmod(0o755)
            cmds, _ = scan.commands(Path(tmp))
            return config.defaults({"commands": cmds})

    def checks(self, files):
        return [(v["cwd"], v["run"]) for v in self.found(files)["verify"]]

    def test_pytest_without_a_pyproject(self):
        test = {"tests/test_app.py": "def test_x(): pass\n"}
        for name, text in (("pytest.ini", "[pytest]\n"), ("tests/conftest.py", ""), ("setup.cfg", "[tool:pytest]\n"),
                           ("tox.ini", "[tox]\n\n[pytest]\n"), ("requirements-dev.txt", "ruff\npytest>=8\n"),
                           ("requirements/test.txt", "pytest-cov\npytest\n")):
            self.assertEqual(self.checks(dict(test, **{name: text})), [(".", "python3 -m pytest")], name)
        self.assertEqual(self.checks(dict(test, **{"requirements.txt": "flask\n"})),
                         [(".", "python3 -m unittest discover -s tests")])

    def test_pytest_in_a_folder_of_its_own(self):
        self.assertEqual(self.checks({"api/requirements.txt": "flask\npytest\n", "api/tests/test_a.py": ""}),
                         [("api", "python3 -m pytest")])
        self.assertEqual(self.checks({"services/api/pytest.ini": "[pytest]\n", "services/api/test_a.py": ""}),
                         [("services/api", "python3 -m pytest")])

    def test_pytest_only_where_there_are_tests(self):
        for name in ("requirements.txt", "requirements/requirements-dev.txt", "docs/requirements.txt", "pytest.ini"):
            self.assertEqual(self.checks({name: "pytest\n", "app.py": ""}), [], name)
        self.assertEqual(self.checks({"tests/requirements.txt": "pytest\n", "tests/unit/test_a.py": ""}),
                         [(".", "python3 -m pytest")], "the folder of the tests is no project of its own")
        self.assertEqual(self.checks({"pytest.ini": "[pytest]\n", "shop/orders/tests.py": ""}), [(".", "python3 -m pytest")])

    def test_a_pyproject_that_does_not_name_pytest(self):
        self.assertEqual(self.checks({"pyproject.toml": "[project]\nname = 'x'\n", "uv.lock": "", "tests/conftest.py": "",
                                      "tests/test_a.py": ""}), [(".", "uv run pytest")])
        self.assertEqual(self.checks({"pyproject.toml": "[project]\nname = 'x'\n", "tests/test_a.py": ""}),
                         [(".", "python3 -m unittest discover -s tests")])

    def test_a_python_project_installs_its_packages_in_the_worktree(self):
        for files, test, install in (
                ({"Pipfile": '[dev-packages]\npytest = "*"\n'}, "pipenv run pytest", "pipenv install --dev"),
                ({"pyproject.toml": "[tool.poetry.group.dev.dependencies]\npytest = '8'\n", "poetry.lock": ""},
                 "poetry run pytest", "poetry install")):
            profile = self.found(dict(files, **{"tests/test_a.py": ""}))
            self.assertEqual([v["run"] for v in profile["verify"]], [test])
            self.assertEqual(profile["worktree_setup"], [install])

    def test_gradle(self):
        module = {"settings.gradle.kts": "", "build.gradle.kts": "", "app/build.gradle.kts": "",
                  "app/src/test/java/ATest.java": ""}
        self.assertEqual(self.checks(dict(module, gradlew="")), [(".", "./gradlew test")])
        self.assertEqual(self.checks(module), [(".", "gradle test")])
        self.assertEqual(self.checks({"build.gradle": "", "gradlew": ""}), [], "no tests, no test command")
        self.assertEqual(self.checks({"build.gradle.kts": "", "gradlew": "", "src/commonTest/kotlin/A.kt": ""}),
                         [(".", "./gradlew check")])

    def test_a_wrapper_that_lost_its_executable_bit(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("pom.xml", "mvnw"):
                (Path(tmp) / rel).write_text("")
            self.assertEqual(scan.commands(Path(tmp))[0][0]["commands"]["test"], "sh mvnw -q test")

    def test_maven(self):
        self.assertEqual(self.checks({"pom.xml": "", "mvnw": "", "core/pom.xml": ""}), [(".", "./mvnw -q test")])
        self.assertEqual(self.checks({"pom.xml": ""}), [(".", "mvn -q test")])
        self.assertEqual(self.checks({"server/pom.xml": ""}), [("server", "mvn -q test")])

    def test_dotnet_tests_every_test_project_once(self):
        test = '<PackageReference Include="Microsoft.NET.Test.Sdk" />'
        names = 'Project("{F}") = "%s", "%s.csproj"\n'
        both = names % ("A.Tests", "A.Tests") + names % ("B.Tests", "B.Tests")
        self.assertEqual(self.checks({"App.sln": names % ("A.Tests", "A.Tests"), "test/A.Tests/A.Tests.csproj": test}),
                         [(".", "dotnet test")])
        self.assertEqual(self.checks({"backend/App.sln": both, "backend/src/x/A.Tests/A.Tests.csproj": test,
                                      "backend/src/x/B.Tests/B.Tests.csproj": test}), [(".", "dotnet test backend/App.sln")])
        self.assertEqual(self.checks({"src/App/App.csproj": "", "test/A.Tests/A.Tests.csproj": test,
                                      "test/B.Tests/B.Tests.csproj": test}),
                         [(".", "dotnet test test/A.Tests/A.Tests.csproj"), (".", "dotnet test test/B.Tests/B.Tests.csproj")])
        self.assertEqual(self.checks({"App.sln": names % ("A.Tests", "A.Tests"), "All.sln": both,
                                      "A.Tests/A.Tests.csproj": test, "B.Tests/B.Tests.csproj": test}),
                         [(".", "dotnet test All.sln")], "the one that holds them all")
        self.assertEqual(self.checks({"App.sln": names % ("Data.Tests", "Data.Tests"), "Tests/Tests.csproj": test}),
                         [(".", "dotnet test Tests/Tests.csproj")], "Data.Tests is not Tests")
        self.assertEqual(self.checks({"App.sln": names % ("A.Tests", "A.Tests"), "A.Tests/A.Tests.csproj": test,
                                      "B.Tests/B.Tests.csproj": test}),
                         [(".", "dotnet test App.sln"), (".", "dotnet test B.Tests/B.Tests.csproj")])
        self.assertEqual(self.checks({"App.sln": names % ("App", "App"), "App/App.csproj": "",
                                      "node_modules/x/X.Tests.csproj": test}), [], "no tests, no test command")

    def test_ruby(self):
        self.assertEqual(self.checks({"Gemfile": "gem 'rspec'\n", "spec/a_spec.rb": ""}), [(".", "bundle exec rspec")])
        self.assertEqual(self.checks({"Gemfile": "", "Rakefile": "", "test/a_test.rb": ""}), [(".", "bundle exec rake test")])
        self.assertEqual(self.checks({"Gemfile": "", "bin/rails": "", "Rakefile": "", "test/a_test.rb": ""}),
                         [(".", "bin/rails test")])

    def test_php_installs_its_packages_in_the_worktree(self):
        own = self.found({"composer.json": '{"scripts": {"test": "pest"}}', "composer.lock": "{}"})
        self.assertEqual([v["run"] for v in own["verify"]], ["composer test"])
        self.assertEqual(own["worktree_setup"], ["composer install"])
        self.assertEqual(self.checks({"composer.json": "{}", "phpunit.xml.dist": ""}), [(".", "vendor/bin/phpunit")])
        self.assertEqual(self.checks({"composer.json": "{}"}), [])

    def test_a_check_script_of_one_language_leaves_the_other_its_suite(self):
        files = {"package.json": '{"scripts": {"check": "tsc", "test": "vitest"}}', "composer.json": '{"scripts": {"test": "pest"}}'}
        self.assertEqual(self.checks(files), [(".", "npm run check"), (".", "composer test")])
        self.assertEqual(self.checks(dict(files, Makefile="check:\n\ttrue\n")), [(".", "npm run check"), (".", "composer test")])
        self.assertEqual(self.checks({"Makefile": "check:\n\ttrue\n", "composer.json": '{"scripts": {"test": "pest"}}'}),
                         [(".", "make check")])

    def test_projects_two_folders_down(self):
        for files, run in (({"pom.xml": ""}, "mvn -q test"), ({"build.gradle.kts": "", "src/test/a": ""}, "gradle test"),
                           ({"settings.gradle": "", "core/src/test/a": ""}, "gradle test"),
                           ({"Gemfile": "", "spec/a_spec.rb": ""}, "bundle exec rspec"),
                           ({"composer.json": '{"scripts": {"test": "pest"}}'}, "composer test"),
                           ({"Pipfile": "pytest = '*'\n", "tests/test_a.py": ""}, "pipenv run pytest")):
            self.assertEqual(self.checks({"services/api/" + k: v for k, v in files.items()}), [("services/api", run)])
        self.assertEqual(self.checks({"android/build.gradle": "", "android/app/build.gradle": "", "android/app/src/test/a": ""}),
                         [("android", "gradle test")], "a module is tested from the top of its build")

    def test_two_languages_in_one_folder_keep_both_suites(self):
        profile = self.found({"composer.json": '{"scripts": {"test": "phpunit"}}', "package.json": '{"scripts": {"test": "vitest"}}',
                              "package-lock.json": "{}"})
        self.assertEqual([v["run"] for v in profile["verify"]], ["npm run test", "composer test"])
        self.assertEqual(profile["worktree_setup"], ["npm ci", "composer install"])
        self.assertEqual(self.checks({"pyproject.toml": "[tool.pytest]\n", "package.json": '{"scripts": {"test": "jest"}}',
                                      "tests/test_a.py": ""}),
                         [(".", "npm run test"), (".", "pytest")])


if __name__ == "__main__":
    unittest.main()
