# R11-E.3.7 · 服务给谁，什么时候能用

在 [洛杉矶县就业服务说明](https://www.opportunity.lacounty.gov/wp-content/uploads/2026/07/WORKSITE-Brown-Brown.pdf#page=1) 的 GET STARTED 部分，第二步给出读者打电话或到场的时段，第三步说机构多久会联系读者。两处都含时间，只有前一处告诉读者何时可办理。这个区别也适用于心理支持、物资领取与灾后办事服务。

沿用[行动定义](guidance.md)和[日期疑点处理](boundaries.md)。先确认服务内容和受益者，再确认至少一个能使用该服务的入口。每次只修改已经定位到的服务记录，保留旧版对应位置，时间仍按文字所描述的情境判读。程序不能核实服务今天是否可用。

## 一项服务可以有几个相关日期

| 证据 | 项目判读和程序边界 |
| --- | --- |
| [NLSLA 灾后援助说明](https://nlsla.org/services/disaster-assistance/)将同一项援助的延长期限分给租户和业主。 | 只有两组对象不同、两个日期分别紧跟所属项目且能和旧疑点位置逐项对应，才解除这类期限疑点。`beneficiary_limits` 保存每组受益人和期限。记一个 S，`deadline_only` 为真。不得推断能重新申请。 |
| [JFEDLA 救助清单](https://www.jewishla.org/wildfire-crisis-relief/)中的 Suay 和 Fair Oaks Laundry 分别写出相对时间、周期时段和受益人。 | 保留本周末或每周开放时段。无发稿日期不补公历日期。不把洗衣量当作步骤数。若时间倒置、上午与下午标记冲突、出现撤回或其他未决关系，维持复读。 |
| [SCE 项目规程第 3 页脚注 8](https://download.edison.com/406/files/20261/wildfire-recovery-compensation-program-protocol.pdf#page=3)与[第 5 页](https://download.edison.com/406/files/20261/wildfire-recovery-compensation-program-protocol.pdf#page=5)分别涉及租户定义和办理程序。 | 协议生效日限定资格，`eligibility_dates` 将它与提交日分开。只据资格日期不能提名服务。另有独立入口则单独保留。 |
| 上述救助清单的 Maple 条目将评估、接听、回拨和联系方式放在一起。[SFA 食品领取说明](https://www.jobs4jacks.sfasu.edu/thehub/pantry)则把领取期限交给用户。 | `turnaround` 记录已与机构工作对应的时长。只有同名提供方、连续同一行的接听声明、回拨说明和完整号码同时成立，才从这一紧接片段补录电话及支持位置。跨行、异名、公共短号都不借用。读者预约、取件或提交所受的期限不按机构时长剔除。 |

## 地点、身份和重复提名

- [县迁址和清障公告](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/3e1ae7b)的概括性服务名与日期先保留待核。持有许可的要求只支持复读业主义务，不足以证明可以登记政府清障服务。[州政府列出的现场许可中心](https://www.news.caloes.ca.gov/rebuilding-process-guidance-one-stop-permit-centers-available-for-property-owners-impacted-by-eaton-and-palisades-fires/)有明确办事地点。
- [灾后污染](https://www.resilientpalisades.org/eco-recovery-consortium)和[灾后租户权益](https://www.altadenatenantsunion.org/remediation)中的前缀、救助清单中提供庇护的目的、[SMC 列出的学区归属](https://www.smc.edu/news/2025/2025-01-18-smc-foundation-to-hold-a-four-day-fire-disaster-support-distribution-event.php)都可能被误读成服务地址。用 `rejected_places` 保留排除位置。移除后若只能依赖归属不明的日期，整项待核。已有独立地点仍在时，日期疑点单列。疑点涉及服务失效则整项待核。
- [Cal OES 恢复中心](https://www.news.caloes.ca.gov/disaster-recovery-centers-to-remain-open-memorial-day-may-26/)按办事地点处理。[Mission Viejo 的淋浴服务](https://www.missionviejo.gov/news/help-victims-la-wildfires)与清单中的线上导航、洗衣分别记录，避免引出领取家用品的主题。组织专用的工作空间不增加居民或公众提名。
- [Pasadena Humane 领取说明](https://pasadenahumane.org/wp-content/uploads/2025/01/25_1_Fire-update-flyer_V7.pdf#page=1)的栏目名和具体领取项可能重复。只在领取时段覆盖标题关联的全部时间、两者同分句且没有额外入口或未决证据时排除标题。

## 依据和限度

[XRCE-T 的时间关系研究](https://aclanthology.org/S07-1110.pdf#page=2)说明识别时间表达与连接事件各有任务。[Open Referral 的服务目录结构](https://docs.openreferral.org/en/3.0/hsds/schema_reference.html#schedule)可用于区分服务、地点及日程。[英国政府服务手册](https://www.gov.uk/service-manual/helping-people-to-use-your-service/set-up-and-manage-user-support)分别讨论支持渠道与响应耗时。这些来源说明为什么要检查关系。上面的具体英文结构、两组对象配对与回拨电话接续方式均为项目实现，尚无独立准确性估计。

本研究针对 2025 年洛杉矶火灾。局部明确说其他事发年份，或截止年份早于目标火灾时，不能借本条解除疑点。没有设定词距、天数、置信分数或数量阈值。时间核对只覆盖已列的英文表达，不跨段落拼接。缺乏唯一关系时保留复读。旧服务记录中的其他错误仍有可能存在。举例而言，[县心理支持公告](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/40e9793)里的全天热线仍可能只得到提示。

[服务检查](../actiondict/access.py) · [日期配对](../actiondict/schedules.py) · [结构测试](../tests/test_access.py) · [版本表](../README.md)

~~~sh
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.7 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.3.6 --version R11-E.3.7 < /path/to/your/article.txt
python3 -B -m unittest tests.test_access
~~~
