"""只向一次性本地裸仓库写入，禁用网络协议与个人 Git 配置。"""
import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import checkpoint as cp


class AuditTests(unittest.TestCase):
    def test_public_text_and_rule_arrays(self):
        cp.scan("table.json", b'{"anchors":["hand", "body", "face"]}')
        cp.scan("table.csv", b"url,action\nhttps://agency.gov/,call 211\n")
        cp.scan("h", ("a" * 64).encode())

    def test_suspicious_content(self):
        cases = [
            ("a.csv", b"title,body" + b"_clean_v1,score\n"),
            ("a.json", b'{"blind' + b'_id":"x"}'),
            ("a.html", b'{"raw' + b'_text":1}'),
            ("a.py", b"/Users" + b"/test/project"),
            ("a.md", b"test@" + b"example.org"),
            ("a.md", b"ghp_" + b"0" * 30),
            ("a.md", b"D" + b"A1" * 6),
            ("a.md", b"a\x00b"),
            ("a.md", b"\xff"),
        ]
        for name, data in cases:
            with self.subTest(name=name), self.assertRaises(ValueError):
                cp.scan(name, data)

    def test_manifest(self):
        cp.audit({cp.LIST: (cp.LIST + "\n").encode()})
        for data in [b"", b"docs/../file.md", b"docs/private.md", b"/tmp/demo.zip",
                     b"local/notes.md", b"docs/user.env", b"tools/.hidden.py", b"docs/*.md"]:
            with self.subTest(name=data), self.assertRaises(ValueError):
                cp.audit({cp.LIST: cp.LIST.encode() + b"\n" + data + b"\n", data.decode(): b""})
        with self.assertRaises(ValueError):
            cp.audit({cp.LIST: cp.LIST.encode(), "README.md": b""})


@unittest.skipUnless(shutil.which("git"), "需要 Git")
class LocalGitTests(unittest.TestCase):
    def setUp(self):
        ctx = contextlib.ExitStack()
        self.addCleanup(ctx.close)
        tmp = Path(ctx.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.repo = tmp / "example"
        self.remote = tmp / "mirror.git"
        self.repo.mkdir()
        ctx.enter_context(patch.object(cp, "ROOT", self.repo))
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0", HOME=str(tmp))
        ctx.enter_context(patch.dict(os.environ, env, clear=True))
        ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))
        cp.git("init", "-b", "main")
        cp.git("init", "--bare", "-b", "main", str(self.remote))
        cp.git("config", "--local", "user.name", "research-test")
        cp.git("config", "--local", "user.email", "research-test@" + "users.noreply.github.com")
        self.readme = self.repo / "README.md"
        self.readme.write_text("A\n", encoding="utf-8")
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "test_smoke.py").write_text(
            "import unittest\nclass Smoke(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n",
            encoding="utf-8")
        (self.repo / "tools").mkdir()
        self.builder = self.repo / "tools" / "build_catalog.py"
        self.builder.write_text("import sys\nassert sys.argv[1:] == ['--check']\n", encoding="utf-8")
        approved = [cp.LIST, "README.md", "tools/build_catalog.py", "tests/test_smoke.py"]
        (self.repo / cp.LIST).write_text("\n".join(approved) + "\n", encoding="utf-8")
        cp.git("add", "--", *approved)
        self.assertEqual(set(cp.snapshot()), set(approved))
        cp.git("commit", "-m", "Initial")
        cp.git("remote", "add", "origin", str(self.remote))
        cp.git("push", "origin", "main")
        self.first = cp.line("rev-parse", "HEAD")
        self.readme.write_text("B\n", encoding="utf-8")

    def test_atomic_round_trip(self):
        (self.repo / "tests" / "test_untracked.py").write_text("raise RuntimeError\n", encoding="utf-8")
        self.assertEqual(cp.working()[2], ["README.md"])
        cp.save("v2", "第二次变更")
        tip = cp.line("rev-parse", "HEAD")
        self.assertNotEqual(tip, self.first)
        self.assertEqual(cp.line("cat-file", "-t", "refs/tags/v2"), "tag")
        self.assertEqual(cp.snapshot(), cp.snapshot(tip))
        self.assertNotIn("tests/test_untracked.py", cp.snapshot(tip))
        self.assertEqual(cp.line("ls-remote", "--refs", "origin", cp.MAIN).split()[0], self.first)
        with self.assertRaises(ValueError):
            cp.save("v2", "禁止覆盖")
        with self.assertRaises(ValueError):
            cp.target()
        # 仅允许本测试自己创建的文件路径。生产代码仍绑定目标仓库。
        with patch.object(cp, "PUBLIC", {str(self.remote)}):
            cp.publish("v2")
            self.assertEqual(cp.line("rev-parse", "origin/main"), tip)
            with self.assertRaises(ValueError):
                cp.publish("v2")

    def test_safety_rails(self):
        cp.git("add", "--", "README.md")
        with self.assertRaises(ValueError):
            cp.save("v2", "暂存区有内容")
        self.assertEqual(self.first, cp.line("rev-parse", "HEAD"))

    def add_to_list(self, *names):
        with (self.repo / cp.LIST).open("a", encoding="utf-8") as stream:
            stream.writelines(name + "\n" for name in names)

    def test_explicit_additions(self):
        new = ["tools/example.py", "tests/test_example.py"]
        self.add_to_list(*new)
        for name in new:
            (self.repo / name).write_text("# 新增文件\n", encoding="utf-8")
        decoy = "tests/test_unlisted.py"
        (self.repo / decoy).write_text("raise RuntimeError\n", encoding="utf-8")
        flags = ["--include", new[0], "--include", new[1]]
        with patch("sys.argv", ["checkpoint", "preview", *flags]):
            cp.main()
        self.assertEqual(cp.snapshot(), cp.snapshot(self.first))
        with patch("sys.argv", ["checkpoint", "save", "v2", "-m", "新增两个文件", *flags]):
            cp.main()
        with patch.object(cp, "PUBLIC", {str(self.remote)}):
            cp.publish("v2")
        saved = cp.snapshot("origin/main")
        self.assertEqual(set(saved) - set(cp.snapshot(self.first)), set(new))
        self.assertNotIn(decoy, saved)

    def test_requires_both_approvals(self):
        name = "tools/example.py"
        (self.repo / name).write_text("# 新增文件\n", encoding="utf-8")
        self.assertNotIn(name, cp.working()[1])
        with self.assertRaises(ValueError):
            cp.working([name])
        self.add_to_list(name)
        for args in [[], [name, name], [name, "tools/EXAMPLE.py"], [name, "tools/build_catalog.py"]]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                cp.working(args)

    def test_rejects_unapproved_kinds(self):
        manifest = self.repo / cp.LIST
        old = manifest.read_bytes()
        for name in ["docs/private.md", "docs/../README.md", "dictionary/data.csv",
                     "tools/*.py", "tools/extra.json", "tests/other.py", "tools"]:
            manifest.write_bytes(old)
            self.add_to_list(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                cp.working([name])

    def test_rechecks_new_contents(self):
        name = "tools/example.py"
        self.add_to_list(name)
        item = self.repo / name
        item.symlink_to(self.readme)
        with self.assertRaises(ValueError):
            cp.working([name])
        item.unlink()
        item.write_bytes(b"test@" + b"example.org")
        with self.assertRaises(ValueError):
            cp.working([name])
        item.write_bytes(b"A\n")
        with patch.object(cp, "tests", side_effect=lambda _: item.write_bytes(b"B\n")), self.assertRaises(ValueError):
            cp.save("v2", "测试期间有变更", [name])
        self.assertEqual(cp.snapshot(), cp.snapshot(self.first))
        self.assertEqual(cp.line("tag", "--list"), "")

    def test_symbolic_link(self):
        self.readme.rename(self.repo / "other.md")
        self.readme.symlink_to("other.md")
        with self.assertRaises(ValueError):
            cp.working()

    def test_failed_build(self):
        self.builder.write_text("raise SystemExit(1)\n", encoding="utf-8")
        with self.assertRaises(subprocess.CalledProcessError):
            cp.save("v2", "测试不通过")
        self.assertEqual(cp.snapshot(), cp.snapshot(self.first))
        self.assertEqual(cp.line("tag", "--list"), "")

    def test_no_extra_history(self):
        cp.git("commit", "--only", "-m", "Unrelated", "--", "README.md")
        self.readme.write_text("C\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            cp.save("v2", "阻止附带已有提交")
        cp.git("commit", "--only", "-m", "New", "--", "README.md")
        cp.git("tag", "-a", "v2", "-m", "New")
        with patch.object(cp, "PUBLIC", {str(self.remote)}), self.assertRaises(ValueError):
            cp.publish("v2")
        self.assertEqual(cp.line("ls-remote", "--refs", "origin", cp.MAIN).split()[0], self.first)

    def test_unsafe_identity(self):
        cp.git("config", "--local", "user.email", "someone@" + "example.com")
        with self.assertRaises(ValueError):
            cp.save("v2", "拒绝私人邮箱")
        self.assertEqual(cp.line("rev-parse", "HEAD"), self.first)
