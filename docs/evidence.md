# R11-E.3.2 · 公众得到的具体选择

先看一个会改变证据位置的例子。[伯班克市资源页](https://www.burbankca.gov/redflagupdates)的志愿与捐助栏目列出捐助意向表。旧版已提名公众指引，依据落在栏目名上。新版把栏目名送去复读，把填写意向表记为公众行动。这支持“有一个登记选择”。它不能说明读者捐了款、取得了援助或已经报上名。

## 读什么，怎样决定

[指引定义](guidance.md)、[55 条优先规则](priority.md)和[前次修订](revision.md)继续适用。先确认事件、读者角色、具体行为和改变其含义的条件，再记录渠道、时间等细节。A 和 S 属于居民，P 属于公众参与。确认有具体读者指引且只剩 A 与 P 的分歧时，任何指引列可以为有。关键关系未明时保留 U。

| 核对问题 | 处理及可追溯示例 |
| --- | --- |
| 同一处是否给了不同选择 | [加州政府](https://www.ca.gov/lafires/)的同一动词带两个对象。分别保留付出时间和金钱的证据，标出共享动词和选择关系。时间贡献的具体工作还要读全文。[Mt. SAC 资料第 3 页](https://www.mtsac.edu/president/cabinet-notes/2024-25/01-jan/4_Wildfire_Udates-SGVEP.pdf#page=3)列了多种捐助和参与方式。单纯列物品不增设动词。只取帮助一节时，目标火灾证据不足，保留待核。 |
| 多个网址是否都能办理 | [Eaton 资源页的食品援助段](https://chu.house.gov/EatonFire)同时邀请捐助和志愿服务，随后给出两个信息页面。程序记录两个动作、完整条件和信息位置。哪个页面可办理哪个动作仍待核。相反，[Santa Monica College](https://www.smc.edu/news/2025/2025-01-18-smc-foundation-to-hold-a-four-day-fire-disaster-support-distribution-event.php)将两个目的引向同一入口。[异地灾害的共同渠道](https://www.monroecounty-fl.gov/DocumentCenter/View/13425/FEMA-Resources-for-Unmet-Needs-of-Hurricane-Irma-Survivors-3718?bidId=#page=3)只用于核对措辞，不证明目标事件。 |
| 谁在行动 | [Cal State LA](https://news.calstatela.edu/2025/01/15/how-to-help-those-impacted-by-the-wildfires/)把参与邀请和机构工作列在同一页。机构已经做过的事不能自动成为读者行动。若明确说正在接收指定捐助且有方式、收集地点或救援用途，可构成间接邀请。受理者或火灾归属不清仍复读。 |
| 关键对象能否从正文确认 | [洛县教育局](https://www.lacoe.edu/about/newsroom/emergency-resources/wildfire-and-windstorm)同时提到日常服务、其他灾种与本次火灾。在合并读取捐助及营地两节时，需核各处受理属于何事。指示语所指的营地、报名对象及其条件跨段才可判清，保留报名和访问地点，不推定家庭已经符合资格。 |
| 标题、限制和停办分别说明什么 | [学院基金会](https://foundation.smc.edu/areas-to-support/smc-disaster-support.php)的单词栏目名、暂无志愿安排、停止接收衣物和资金捐赠方式各有作用域。暂未安排不能推出同页所有支持都已结束。只凭栏目名不判肯定。[洛市交通局周报](https://ladot.lacity.gov/dotnews/weekly-update-january-16-2025)同时涉及不同火灾，保留物品限制，紧接活动说明的日期地点邀请只提示复读。 |

## 文献能支持到哪一步

- [TREC Incident Streams 2020，表 1](https://trec.nist.gov/pubs/trec29/papers/OVERVIEW.IS.pdf#page=4)区分志愿请求与捐赠请求。该研究面向灾害信息流。这里借用角色和行为的区分，另外纳入明确许可和可辨认的选择。
- [Universal Dependencies 并列依存说明](https://universaldependencies.org/u/dep/conj.html#shared-dependents-and-effective-parents-in-coordination)区分并列项共享的成分和只属于一项的修饰语。[语义角色标注](https://aclanthology.org/P00-1065.pdf#page=2)说明一项行为可涉及多个角色。两者支持分开检查动词、对象和共用信息。
- [Richter 的电视新闻编码](https://files.eric.ed.gov/fulltext/ED447546.pdf#page=17)和 [PEMAT 第 20–22 项](https://www.ahrq.gov/health-literacy/patient-education/pemat9.html)支持区分行动机会与执行细节。将具体受理说明算作间接邀请、对孤立标题暂缓判定，以及哪些英文形式由程序识别，均属本项目可回查的判断。上述研究没有验证本项目的具体词形、距离或准确率。

## 程序与比较

[邀请识别](../actiondict/invitation.py)只处理能定位的有限英文形式。跨句活动、名单指代只能触发复读。[合并检查](../actiondict/evidence.py)在同一主位置保留互补信息。申请窗口与明确的同一 FEMA 申请只计一次。对象、时间、方向等发生关键冲突时转复读，保存争议位置。信息页与办理渠道重合时，保留信息来源及渠道疑点。[定位](../actiondict/links.py)仅在明确的捐助登记和旧泛指待核项位置完全相同、旧项没有单独动宾和支持时接回该行。

| 输出 | 如何使用 |
| --- | --- |
| `contribute_time`、`donation_interest` | 分别指贡献时间、登记捐赠意向。与 `donate` 和 `volunteer` 分开读。 |
| `information`、`acceptance` | 信息链接和受理方式或用途的位置。不会自动变成办理网址。 |
| `verb`、`obj`、`alternative_cue`、`condition_cues` | 共享一个动词的选项可以有不同的主位置。用于复核备选关系和条件，不按行数推断步骤数。 |
| `support`、`review_fields` | 复读支持位置和待核字段。对照某行原先的状态时，`e2_index` 始终指向同一次输入的 E.2 原行。 |

~~~sh
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.2 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.3.1 --version R11-E.3.2 < /path/to/your/article.txt
python3 -B -m unittest tests.test_evidence
~~~

[结构测试](../tests/test_evidence.py)只检验程序在给定证据下的行为。公开机构材料用于识别和重现措辞问题。两者均不能替代独立新闻判读。多场火灾、活动有效期、历史叙事与含蓄表达仍可能漏检或误判。
