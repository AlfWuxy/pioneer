# 给词典保存一个版本

在仓库根目录运行。需要 Python 3.9 或更高版本和 Git。每次只保存一组相关改动。先看本地差异，再决定是否公开。仓库根目录的 [公开清单](../PUBLIC_FILES.txt) 逐行列出允许发布的文件。

## 日常更新

1. 改动识别规则、来源或页面模板后，重新生成索引，再预览这次会保存哪些文件。核对差异时注意有没有带入文章内容或个人信息。

   ```sh
   python3 -B tools/build_catalog.py
   python3 -B tools/checkpoint.py
   git diff --stat
   git diff
   ```

2. 给这一版取一个没用过的标签，说明篇级判断和定位各有什么变化。下面的标签和说明仅作示范。

   ```sh
   python3 -B tools/checkpoint.py save review-001 -m "核对投诉对象的来源，篇级判定保持原样"
   git show --stat review-001
   ```

3. 确认可以公开，再将这一条提交和对应的注解标签一起推送到 [GitHub](https://github.com/AlfWuxy/pioneer)。这一步会对外公开内容，即使日后删除标签也无法撤回别人已下载的副本。

   ```sh
   python3 -B tools/checkpoint.py publish review-001
   ```

4. 日后可以直接查看旧版，不用切换工作目录。

   ```sh
   git tag --list
   git show review-001:dictionary/rules.csv
   git diff review-001 HEAD -- actiondict dictionary
   ```

## 需要新增公开文件时

新增的代码和说明要逐个查看内容。未跟踪的文件不会出现在普通的 `git diff` 中。确认文件用于公开后，先在 `PUBLIC_FILES.txt` 逐行加上相对路径，再用同一组 `--include` 分别预览和保存。以下用一个新模块和相应测试示范，实际使用时替换文件名、标签和说明。

```sh
python3 -B tools/checkpoint.py preview --include actiondict/extra.py --include tests/test_extra.py
python3 -B tools/checkpoint.py save review-002 -m "新增规则及其测试" --include actiondict/extra.py --include tests/test_extra.py
git show --stat review-002
python3 -B tools/checkpoint.py check --ref review-002
```

仅接受 `actiondict/*.py`、`tools/*.py`、`tests/test_*.py` 和 `docs/*.md` 下的单个新文件。命令中要写确切路径，不能用目录或通配符。模块名用字母、数字和下划线。缺少清单或缺少点名都会停止。核对提交后仍需单独运行 `python3 -B tools/checkpoint.py publish review-002` 才会推送。

## 检查范围

- 默认只预览和保存本地已跟踪、逐个列入公开清单的文件。未跟踪的文件不会自动加入。运行前应在 `main` 且暂存区为空。保存前本地 `main` 须与本机记录的 `origin/main` 一致。每次保存后先发布或单独处理，再建立下一个版本。
- 保存与发布分别在临时副本校验目录生成结果并运行单元测试。保存只生成本地提交和注解标签。发布只接受目标为 `AlfWuxy/pioneer` 的单一 `origin`，检查远端 `main` 正好是本次提交的唯一父提交，远端没有同名标签。推送采用原子操作，之后核对两个远端引用。
- 公开清单、普通文本格式、常见敏感字段、凭证、盲号、本机路径等都有检查。提交和标签应使用 GitHub 账号名和 noreply 邮箱。工具不会替你修改 Git 全局设置。自由文本中仍可能有未识别的私人信息和报道片段，发布前要自行读完差异。
- 删除、移动文件和新增数据表不在这条保存流程中，须另行核对公开清单和 Git 暂存内容。不要放进新闻原文、逐篇结果、坐标、个人意见、导出的判读文件或任何本机专用资料。不要把整个研究项目加入暂存区。
- 如临时测试失败，修正后再预览。若测试后文件发生改变或 Git 写入中断，应先用 `git status` 和 `git diff --cached` 核对现有暂存内容。推送失败后请先核对远端，避免覆盖别人的更新。

## 单独核对一个版本

```sh
python3 -B tools/checkpoint.py check --staged
python3 -B tools/checkpoint.py check --ref HEAD
python3 -B tools/checkpoint.py check --ref review-001
```

第一条检查暂存区中的实际文件。其余两条检查指定提交的完整文件树与提交信息，指定注解标签时也核对标签信息。检查只覆盖指向的这个版本。首次建立公开仓库时，若带入多条旧提交，需要逐条检查历史。
