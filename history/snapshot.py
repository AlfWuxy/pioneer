"""还原历史词表，可比较同一结构下的两个版本。"""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = json.loads((ROOT / "index.json").read_text(encoding="utf-8"))


def digest(snapshot):
    data = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def restore(version):
    """按父版本顺序应用差量，每次都核对完整词表指纹。"""
    path = []
    while version is not None:
        if version in path or version not in INDEX:
            raise ValueError("版本链异常")
        path.append(version)
        version = INDEX[version]["base"]
    result = {}
    for name in reversed(path):
        info = INDEX[name]
        filename = info["file"]
        if filename is not None:
            if filename != name + ".json" or Path(filename).name != filename:
                raise ValueError("差量文件名异常")
            changes = json.loads((ROOT / "versions" / filename).read_text(encoding="utf-8"))
            for table, rows in changes.items():
                current = result.setdefault(table, {})
                for key, fields in rows.items():
                    if fields is None:
                        del current[key]
                        continue
                    # 字典值和列表都整项替换，仅允许删除记录或其直接字段。
                    item = current.setdefault(key, {})
                    for field, value in fields.items():
                        if value is None:
                            del item[field]
                        else:
                            item[field] = value
        if digest(result) != info["sha256"]:
            raise ValueError(f"{name} 词表校验失败")
    return result


def compare(before, after):
    """以同一类规则的编号配对，避免跨结构强行匹配。"""
    if before.keys() != after.keys():
        raise ValueError("R08 更换了词表结构，只能在同一结构内逐条比较")
    changes = {}
    for table, new in after.items():
        old = before[table]
        changed = {}
        for key in sorted(old.keys() & new.keys()):
            left, right = old[key], new[key]
            if left != right:
                changed[key] = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
        changes[table] = {
            "added": sorted(new.keys() - old.keys()),
            "removed": sorted(old.keys() - new.keys()),
            "modified_fields": changed,
        }
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?", choices=INDEX)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--against", choices=INDEX, help="比较基准版本")
    options.add_argument("--id", help="只看指定规则或核心")
    args = parser.parse_args()
    if not args.version:
        if args.against or args.id:
            parser.error("请指定版本")
        for name, info in INDEX.items():
            print(name, info["counts"], info["change"])
        return
    current = restore(args.version)
    if args.against:
        try:
            current = compare(restore(args.against), current)
        except ValueError as error:
            parser.error(str(error))
    if args.id:
        current = {k: table[args.id] for k, table in current.items() if args.id in table}
        if not current:
            parser.error("该版本无此编号")
    print(json.dumps(current, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
