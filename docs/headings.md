# R11-E.3.6 · 看到志愿栏目，读者得到什么选择

[洛杉矶的一份志愿资源清单](https://www.pasadena-chamber.org/blog/altadena-fire-info-new-grants-and-more)并列多个表名，部分表名带机构或火灾名称。[Eaton Fire Collaborative 的报名说明](https://www.eatonfirecollaborative.org/volunteer)明确指出个人与团体可以报名参加恢复工作，还给出平台名称。这两处对“本次行动是谁在做、是否提供给读者”提供了不同证据。

本版沿用[行动定义](guidance.md)、[公众参与口径](evidence.md)和[既有的对象与条件检查](focus.md)。本次调整限于 [公众参与的部分英文结构](../actiondict/headings.py)。没有改变居民入选要求，也没有引入词距或分数门槛。

| 可查的材料 | 本版判法 |
| --- | --- |
| [伯班克市](https://www.burbankca.gov/redflagupdates)用一个栏目名引出捐助与志愿事项。[Repair the World](https://werepair.org/get-involved/campaign/la-wildfire/)把意向表栏目和具体订阅说明分开。 | `U.heading` 保留可能的指令，等待核对。只在辨别独立栏目时忽略项目符、编号、引号、星号和横向空白。联列时每一项都必须还是栏目。不会因此删去请求、否定、对象、地点或时间词。 |
| [Habitat 的重建页面](https://sgvhabitat.org/rebuildaltadena/)在邀请有意加入的人登记后，另列求助者的联系名单。[Team Palisades](https://teampalisades.org/)以社区恢复规划问题引出顾问组志愿表。 | `register_volunteer_interest` 保存登记、名单或表格、条件与可见网址。普通求助名单不进入这条。若旧动词仅在前提中、旧受事落在同一名单名内且没有另一项支持或冲突，旧位置标为 `X.condition_only`，条件保留在登记项上。 |
| [Repair the World 的机会通知](https://werepair.org/get-involved/campaign/la-wildfire/)让读者登记接收志愿信息。 | `subscribe_volunteer_notices` 记录订阅动作。订阅、表达意向和实际报名分开保留。文本无法说明谁最终到岗。 |
| [Eaton 的报名页](https://www.eatonfirecollaborative.org/volunteer)和[洛杉矶野火应急志愿表](https://actionnetwork.org/forms/wildfire-relief-volunteer-opportunities/?nowrapper=true)将报名同火灾恢复或应急工作直接相连。 | `register_volunteer` 记录报名。在已核实的构式中，`purpose_span` 标明用途，`method_span` 和 `route_target` 分别标明经办方式和表格或平台。使用同一表格去报名只算一项。 |

**哪些地方仍要读全文。** 第一组材料中的两项意向登记和一项通知订阅都能圈到动作。它们同目标火灾的联系可能依赖标题、上文的组织介绍或前一句问题。人的全文判断允许明确回指。程序对这类新形式只在对象本身指出火灾救助用途、共同事件检查也通过时才自动提名。其余标为 `U.participation_purpose`，旧有事件冲突等原因优先。对同一地区的其他活动，不靠地名、网址或邻句的恢复字样放行。读者可能一看就懂的指引仍会进入复读。

**这个决定的依据和限度。** [W3C 对标题与标签的说明](https://www.w3.org/WAI/WCAG22/Understanding/headings-and-labels.html)指出标题可以概述主题或用途。[链接目的的说明](https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html)解释了上下文为何有用。两份规范帮助辨别网页结构。[TREC Incident Streams 表 1](https://trec.nist.gov/pubs/trec29/papers/OVERVIEW.IS.pdf#page=4)区分志愿与捐助请求，[语义角色研究](https://aclanthology.org/P00-1065.pdf#page=2)支持核对谁执行什么任务。具体词形、保留待核的范围和同位合并条件是本研究的实现选择。这些来源没有测量本程序对新闻的准确性。

[结构测试](../tests/test_headings.py)核对位置、条件、版式、歧义和历史调用。正文按传入的字符定位，程序不打开链接。机关及社区页面只用于检查措辞。正式新闻判断仍须独立验证。

~~~sh
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.6 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.3.5 --version R11-E.3.6 < /path/to/your/article.txt
python3 -B -m unittest tests.test_headings
~~~

[版本表](../README.md)　·　[55 条规则](priority.md)　·　[保存检查点](checkpoints.md)
