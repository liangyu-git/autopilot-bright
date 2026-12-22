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
    "Run every command inside the container.",
    "- Tests only run in Docker (`docker compose run --rm api pytest`).",
    "Don't run pytest\nlocally, the database is missing.",
    "The host has no pnpm.",
    "不要在本機安裝 node 或跑測試，一律用 Docker。",
    "host 上沒有 node 和 pnpm。",
    "所有指令都必須在容器內執行。",
    "测试只能在容器里运行。",
    "禁止在宿主机上运行 npm。",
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


if __name__ == "__main__":
    unittest.main()
