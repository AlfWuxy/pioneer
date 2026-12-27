# Action Dictionary

What can readers do after a wildfire, according to a news article? This project tracks two separate questions. **Does the article offer any guidance to affected residents? Which actions does it describe, and where?**

The repository includes sixteen exploratory matchers. [R11-E.3.8](docs/contact.md) checks who is asking the reader to contact which service, for what purpose and through which channel. From E.3 onward, the analyzer reports guidance for residents and guidance for any reader separately. A program can leave a clear instruction unresolved when it cannot link the supporting words. Independent human review is necessary before using these nominations as research estimates.

The default remains R11-E.1 for existing scripts. Only the rules, code, tests and provenance are public. Article text, identifying metadata, human judgments, original workbooks and document-level traces stay outside the repository.

## Run locally

Python 3.9+ with the standard library. Run commands from the repository root. Supply one authorized article body in UTF-8 through standard input. The analysis runs offline.

```sh
python3 -B -m actiondict --list
python3 -B -m actiondict --version R11-E.3.8 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.8 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.3.7 --version R11-E.3.8 < /path/to/your/article.txt
python3 -B tools/build_catalog.py --check
python3 -B -m unittest discover -s tests
```

Use `--details` only in an authorized local workspace. It returns positions and rule IDs. Keep those outputs private. `Check` is unresolved. `No` means the program found no qualifying evidence. A blank or unreadable input fails instead of producing a negative label.

After independent coding is locked, the optional [reader-cue review](docs/review_cues.md) can flag possible shared omissions in E.2 and E.3.8. It produces a separate list of locations and leaves the matchers unchanged.

## Find a version

| Name | Contents |
| --- | --- |
| [V2](actiondict/legacy/rules_v2.json) | 339 rules, within a clause |
| [V3-A and V3-B](actiondict/legacy/rules_v3.json) | 416 shared rules for 339 parent concepts. X3 can inherit an audience cue from a preceding segment. X2 omits that route. |
| [R10](actiondict/modern/_r10.py) | Final R10.4 development snapshot, including 170 action–object frames |
| [R11](actiondict/modern/_r11.py) | Additional context checks and 16 supplemental rules |
| [R11-E.1](actiondict/modern/__init__.py) | Rechecks service access. Supplemental matches go to a separate review queue. |
| [R11-E.2](docs/boundaries.md) | Separates complaint recipients from actions and uncertain dates from otherwise usable service locations. |
| [R11-E.3](docs/guidance.md) | Checks specific actions and their recipients. Reports resident guidance, public participation and any reader guidance separately. [55 priority decisions](docs/priority.md) |
| [R11-E.3.1](docs/revision.md) | Checks competing roles, withdrawals, dates, public invitations and service providers. |
| [R11-E.3.2](docs/evidence.md) | Distinguishes public invitations from section headings. Preserves separate choices, shared conditions and unresolved links. |
| [R11-E.3.3](docs/grounding.md) | Rechecks the action behind inherited context cues. Flags missing links and keeps the previous position available for comparison. |
| [R11-E.3.4](docs/choices.md) | Checks rights, complaint roles and public invitations. Distinguishes an alternative from a way of carrying out one action. |
| [R11-E.3.5](docs/focus.md) | Checks whether terms express an instruction, a condition, a shared object or the purpose of a task. |
| [R11-E.3.6](docs/headings.md) | Separates registration, interest and notices. Keeps isolated headings and unresolved purposes for review. |
| [R11-E.3.7](docs/access.md) | Links deadlines to beneficiary groups. Separates access details from provider response times, qualifying dates and headings. |
| [R11-E.3.8](docs/contact.md) | Links contact options to individual services and their conditions. Separates provider activity from instructions to readers. |
| [Earlier states](history/README.md) | 24 reconstructable dictionary states and [five September rule iterations](actiondict/legacy/archive/README.md). Availability of an old rule table does not imply that its full matcher has been reconstructed. |

The [searchable rule table](dictionary/rules.csv) is generated from 91 core concepts, 1,310 templates, 170 frames and 16 review rules. For the contextual checks, see [the operation register](docs/guidance.md#operation-register), [E.3.1 revisions](docs/revision.md), [E.3.2 evidence notes](docs/evidence.md), [E.3.3 link checks](docs/grounding.md), [E.3.4 reader choices](docs/choices.md), [E.3.5 conditions and purposes](docs/focus.md), [E.3.6 registrations](docs/headings.md), [E.3.7 service access](docs/access.md) and [E.3.8 helplines](docs/contact.md). Read [the measurement notes](docs/measurement.md) for definitions, source limits and interpretation.

## 中文使用说明

从 [1,496 条可读规则](dictionary/rules.csv) 查编号，用 [历史索引](history/README.md) 回看旧版。运行时用 `--version` 指定版本，`--compare` 指定左侧基准。从 R11-E.3 起，各版的 `decisions.resident` 统计居民指引，`decisions.any` 另纳入公众参与等读者指引。比较结果将篇级变动、证据位置和机器归并的步骤分列。`null` 表示步骤无法完整归并。完整步骤、首次出现和主题仍需真人核对。

[语气反查](docs/review_cues.md)用于封存后复读。在仓库根目录运行 `python3 -B tools/review_cues.py`，从标准输入传入同一篇正文。它检查 E.2 和 E.3.8 都可能漏掉的位置，不改篇级结果。

[R11-E.3.8](docs/contact.md) 分开居民求助、机构对外发布信息和记者联络。逐项记录可用的方式和共用受众，不能仅凭受理机构名称推定投诉、申请或办结。

[R11-E.3.7](docs/access.md) 逐项核对可用时间、资格日期和机构响应时间。只有受益人和各自期限都能定位、且没有其他疑点时，才把这类多期限提示转为服务提名。

[R11-E.3.6](docs/headings.md) 区分栏目、登记意向、接收消息和报名。若本次火灾的归属仍须结合上下文确认，新识别的意向或订阅动作只提示公众复读。

[R11-E.3.5](docs/focus.md) 区分主要动作、前提、条件和受事。例如，业主此前未提交表格可能是办理下一项手续的前提，不能据此认定报道要求这些业主现在交表。

[R11-E.3.4](docs/choices.md) 继续核对旧动词是否只是名词的一部分，区分起诉与申请、投诉事项与受理人，并记录并列选择。`machine_form` 表示程序无法确认旧动词的用法。

建议并读 [R11-E.3.2](docs/evidence.md) 和 [R11-E.3.3](docs/grounding.md)。后者会把只定位到主题、无法核实具体行为的旧提名送去复读。`review_basis` 为 `machine_link` 表示程序没能确认关系，读者仍可能看得懂。是否采用某个版本作研究估计，须另做独立验证。

这里只发布独立整理的词表、代码和来源索引。历史联系方式只用于匹配措辞。请勿在 issue、提交或讨论中贴报道、个人资料或逐篇结果。这个独立的研究工具没有获得任何机构背书。仓库目前未另行指定开源许可。

## Keeping a checkpoint

See the [中文保存与发布指南](docs/checkpoints.md) for the manual preview, local save and separate publish commands. The [public file list](PUBLIC_FILES.txt) is deliberately narrow. No record is uploaded by the analyzer or by the preview command.
