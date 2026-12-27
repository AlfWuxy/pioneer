"""预览、核对和逐次发布公开词典。默认只读本地，不访问远端。"""
from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = "PUBLIC_FILES.txt"
MAIN = "refs/heads/main"
PUBLIC = {
    "https://github.com/AlfWuxy/pioneer.git", "https://github.com/AlfWuxy/pioneer",
    "git@" + "github.com:AlfWuxy/pioneer.git", "git@" + "github.com:AlfWuxy/pioneer",
}
# 只识别明显信号。规则内的公共热线、政府网址和规则表哈希有合法用途。
PROTECTED = (r"(?:blind_id|family_id|article_id|doc_id|row_key|human_code|body(?:_clean\w*)?"
             r"|raw_text|snippet|excerpt|evidence_sentence|article_text|full_text|coder_id|原文|报道正文|盲号)")
RISK = {
    "本机路径": r"(?i)(?:file:[/]+|/(?:users|home|private|volumes)/[^/\s]+/|[a-z]:[\\/]+users[\\/])",
    "凭证": (r"(?i)(?:gh[pousr]_[a-z0-9]{20,}|github_pat_[\w]{20,}|sk-(?:proj-)?[\w-]{20,}|"
           r"AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|https?://[^/\s]+@|"
           r"(?:api[_-]?key|access[_-]?token|password|secret|authorization)['\"]?\s*[:=]\s*['\"]?[\w+/.-]{8,})"),
    "邮箱": r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    "文章或稿族编号": r"(?i)\b[DG][a-f0-9]{12}\b",
    "受限字段": r"(?im)(?:^|[,\t{])\s*['\"]?" + PROTECTED + r"['\"]?\s*:",
    "报道元数据": r"(?im)^\s*(?:byline|dateline|lexisnexis|load-date|publication-type)\s*:",
}
PATTERNS = {k: re.compile(v) for k, v in RISK.items()}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def git(*args, data=None):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    result = subprocess.run(["git", *args], cwd=ROOT, input=data, capture_output=True, env=env)
    need(result.returncode == 0, f"Git {args[0]} 失败，请核对状态与权限。")
    return result.stdout


def line(*args):
    return git(*args).decode().strip()


def scan(name, raw):
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{name} 不是 UTF-8 文本。") from None
    need(not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", s), f"{name} 含二进制或控制字符。")
    if name.endswith(".csv"):
        header = next(csv.reader(s.splitlines()), [])
        need(not any(re.fullmatch(PROTECTED, k.lstrip("\ufeff").strip(), re.I) for k in header),
             f"{name} 有受限列。")
    for reason, pattern in PATTERNS.items():
        match = pattern.search(s)
        if match:
            number = s.count("\n", 0, match.start()) + 1
            raise ValueError(f"{name} 第 {number} 行可能含{reason}。请在本机人工核对。")
    return s


def check_paths(names):
    # 限定相对路径，禁止隐式目录、参数、路径通配符和本机工作区。
    allowed = {LIST, ".gitignore", ".gitattributes", "review.html", "README.md", "CHANGELOG.md"}
    for name in names:
        path_ok = re.fullmatch(
            r"(?:actiondict|dictionary|history|tests|tools|docs|review)/(?:[A-Za-z0-9_-]+/)*"
            r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:py|csv|json|html|md)", name)
        need(name in allowed or path_ok, "有非公开路径或扩展名。")
        need(not re.search(r"(?i)(?:^|[/_.-])(?:private|local|secrets?|holdout|corpus|"
                           r"sealed|raw|reports?|messages|notes|credentials|answers)(?:[/_.-]|$)", name),
             "包含受限文件名。")


def check_manifest(raw, names):
    manifest = scan(LIST, raw).splitlines()
    check_paths(manifest)
    need(len({s.casefold() for s in manifest}) == len(manifest), "清单存在重复路径。")
    need(set(manifest) == set(names), "文件集合与公开清单不同，请逐项核对增删和 --include。")


def audit(files):
    need(LIST in files, "缺少公开文件清单。")
    check_manifest(files[LIST], files)
    for name, raw in files.items():
        scan(name, raw)


def snapshot(ref=None):
    # 直接检查将被提交或推送的 Git 对象，不拿工作目录替代它们。
    rows = git("ls-tree", "-rz", "--full-tree", ref) if ref else git("ls-files", "-sz")
    files = {}
    for item in rows.rstrip(b"\0").split(b"\0"):
        if not item:
            continue
        meta, path = item.decode().split("\t", 1)
        mode, second, third = meta.split()
        need(mode == "100644" and (second == "blob" if ref else third == "0"),
             "只接受普通非可执行文件，拒绝链接、子模块或未解决的冲突。")
        files[path] = git("cat-file", "blob", third if ref else second)
    audit(files)
    return files


def read_file(name):
    path = ROOT
    for part in name.split("/"):
        path = path / part
        need(not path.is_symlink(), "拒绝符号链接。")
    need(path.is_file() and not path.stat().st_mode & 0o111, "缺少普通非可执行文件。")
    return path.read_bytes()


def working(include=(), *, report=True):
    need(line("symbolic-ref", "HEAD") == MAIN, "请在 main 分支操作。")
    head = line("rev-parse", "--verify", "HEAD")
    old = snapshot(head)
    need(snapshot() == old, "暂存区已有改动，请先单独处理。")
    # 新增项须在命令和公开清单两处逐个确认。先核对路径，再读取文件内容。
    check_paths(include)
    for name in include:
        need(re.fullmatch(r"(?:(?:actiondict|tools)/\w+\.py|tests/test_\w+\.py|docs/[\w.-]+\.md)", name),
             "只可点名新增公开模块、工具、测试或说明。")
    names = [*old, *include]
    need(len({s.casefold() for s in names}) == len(names), "新增项重复或已受跟踪。")
    check_manifest(read_file(LIST), names)
    new = {name: read_file(name) for name in names}
    audit(new)
    changes = [k for k in names if old.get(k) != new[k]]
    if report:
        print(f"已核对 {len(new)} 个公开文件。变更 {len(changes)} 个，其中点名新增 {len(include)} 个。")
        for name in changes:
            print("  修改" if name in old else "  新增", name)
    return head, new, changes


def tests(files):
    # 将核准的版本复制到临时目录，避免未跟踪脚本参与测试、隔离本机资料。
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in files.items():
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for args in (["tools/build_catalog.py", "--check"], ["-m", "unittest", "discover", "-s", "tests"]):
            subprocess.run([sys.executable, "-B", *args], cwd=tmp, check=True)


def identity(ident):
    need(re.fullmatch(r"[A-Za-z0-9-]+ <(?:[0-9]+\+)?[\w-]+@users\.noreply\.github\.com> \d+ [+-]\d{4}", ident),
         "请核实 Git 提交名使用公开账号名，邮箱使用 GitHub noreply。")


def metadata(kind, oid):
    header, message = git("cat-file", kind, oid).split(b"\n\n", 1)
    fields = header.decode().splitlines()
    for who in (["author", "committer"] if kind == "commit" else ["tagger"]):
        identity(next((v[len(who)+1:] for v in fields if v.startswith(who + " ")), ""))
    scan("提交或标签说明", message)
    return fields


def tag_ref(tag):
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", tag), "标签仅允许字母、数字、点、横线和下划线。")
    ref = "refs/tags/" + tag
    git("check-ref-format", ref)
    scan("标签", tag.encode())
    return ref


def save(tag, message, include=()):
    ref = tag_ref(tag)
    need(not git("tag", "--list", tag), "同名标签已存在。")
    need(message.strip() and len(message) <= 180 and len(message.splitlines()) == 1, "请用一行短说明。")
    scan("说明", message.encode())
    head, files, changes = working(include)
    need(changes, "当前没有需要保存的改动。")
    need(head == line("rev-parse", "--verify", "refs/remotes/origin/main"),
         "请先处理已有本地提交，需从已同步的 main 创建下一个 checkpoint。")
    for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        identity(line("var", who))
    tests(files)
    need(working(include, report=False) == (head, files, changes), "测试期间文件或 Git 状态已改变，未暂存。")
    git("add", "--", *changes)
    tree = line("write-tree")
    need(snapshot(tree) == files, "测试后文件内容有变化，未提交。请核对暂存区。")
    commit = git("commit-tree", tree, "-p", head, "-F", "-", data=(message + "\n").encode()).decode().strip()
    tagger = line("var", "GIT_COMMITTER_IDENT")
    text = f"object {commit}\ntype commit\ntag {tag}\ntagger {tagger}\n\n{message}\n"
    annotation = git("mktag", data=text.encode()).decode().strip()
    metadata("commit", commit)
    metadata("tag", annotation)
    # 主分支仍须在原位置，且只能创建新标签。两项引用在同一事务中生效。
    git("update-ref", "--stdin", data=f"update {MAIN} {commit} {head}\ncreate {ref} {annotation}\n".encode())
    print(f"已在本地保存 {tag} ({commit[:12]})，尚未推送。")


def target():
    fetch = line("remote", "get-url", "--all", "origin")
    push = line("remote", "get-url", "--push", "--all", "origin")
    need(fetch == push and push in PUBLIC, "origin 不是预期的单一 GitHub 仓库。")


def publish(tag):
    ref = tag_ref(tag)
    head, files, changes = working()
    need(not changes, "工作目录仍有未保存改动。")
    oid = line("rev-parse", "--verify", ref)
    fields = metadata("tag", oid)
    need(fields[:3] == ["object " + head, "type commit", "tag " + tag], "注解标签未直接指向当前 main。")
    parents = [s[7:] for s in metadata("commit", head) if s.startswith("parent ")]
    need(len(parents) == 1, "只支持单个普通提交。")
    tests(files)
    target()
    remote = line("ls-remote", "--refs", "origin", MAIN, ref)
    need(remote == parents[0] + "\t" + MAIN, "远端 main 不是唯一父提交，或标签已存在。未推送。")
    git("-c", "remote.origin.mirror=false", "push", "--atomic", "--no-follow-tags",
        "--recurse-submodules=no", "origin", f"{head}:{MAIN}", f"{oid}:{ref}")
    remote = set(line("ls-remote", "--refs", "origin", MAIN, ref).splitlines())
    need(remote == {head + "\t" + MAIN, oid + "\t" + ref}, "推送后核对未通过，请先检查远端。")
    print(f"已核对 origin/main 和 {tag}，提交 {head[:12]}。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    audit_opts = sub.add_parser("check").add_mutually_exclusive_group(required=True)
    audit_opts.add_argument("--ref")
    audit_opts.add_argument("--staged", action="store_true")
    preview = sub.add_parser("preview")
    local = sub.add_parser("save")
    for command in (preview, local):
        command.add_argument("--include", action="append", default=[], metavar="PATH",
                             help="点名新增清单中的一个公开文件，可重复使用")
    local.add_argument("tag")
    local.add_argument("-m", "--message", required=True)
    sub.add_parser("publish").add_argument("tag")
    args = parser.parse_args()
    if args.action == "save":
        save(args.tag, args.message, args.include)
    elif args.action == "preview":
        working(args.include)
    elif args.action == "publish":
        publish(args.tag)
    elif args.action == "check":
        commit = None
        if args.ref:
            oid = line("rev-parse", "--verify", "--end-of-options", args.ref)
            if line("cat-file", "-t", oid) == "tag":
                metadata("tag", oid)
            commit = line("rev-parse", "--verify", oid + "^{commit}")
            metadata("commit", commit)
        print(f"PASS {len(snapshot(commit))} 个公开文件。")
    else:
        working()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"停止。{exc}")
