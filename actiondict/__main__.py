"""从标准输入读取一篇 UTF-8 正文，默认只打印汇总。"""
import argparse
import json
import sys

from . import DEFAULT, VERSIONS, analyze, compare_outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="列出可执行版本")
    parser.add_argument("--version", choices=VERSIONS, default=DEFAULT, help="指定运行版本")
    parser.add_argument("--compare", choices=VERSIONS, metavar="BASE", help="与同篇的基准版本比较")
    parser.add_argument("--details", action="store_true", help="显示位置和规则编号。请将结果留在本机")
    parser.add_argument("--review", choices=("through_6", "only_7_to_9", "extras"),
                        help="独立二读。显示位置，不改变任何版本的篇级提名")
    args = parser.parse_args()
    if args.list:
        print("\n".join(VERSIONS))
        return
    if sys.stdin.isatty():
        parser.error("请通过标准输入传入一篇 UTF-8 正文")
    try:
        text = sys.stdin.buffer.read().decode("utf-8")
        if not text.strip():
            parser.error("未读到非空正文")
        result = analyze(text, args.version)
        data = {k: v for k, v in result.items() if k != "trail" or args.details}
        if args.compare:
            before = analyze(text, args.compare)
            data["comparison"] = compare_outputs(before, result)
            if args.details:
                data["baseline_trail"] = before["trail"]
        if args.review:
            from .context import review
            data["independent_review"] = review(text, args.review)
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, IndexError, UnicodeError):
        parser.exit(2, "输入或分析失败。未将失败归为阴性。请检查 UTF-8 数据和规则版本。\n")


if __name__ == "__main__":
    main()
