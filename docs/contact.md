# R11-E.3.8 · 给谁打电话，能办什么事

[211 LA 对自身工作的说明](https://www.211la.org/211-la-wildfire-response)把电话列为机构发布消息的途径。[加州参议员办公室的紧急住宿信息](https://sd27.senate.ca.gov/news/important-health-advisory-protect-yourself-wildfire-smoke)则明确引导读者拨打 211 或访问网页。第一处记机构工作 B。第二处记居民联络 A，保留电话与网站两种方式。不推断读者已经申请或获得住宿。

本版沿用[项目的行动定义](guidance.md)。被明确引向某项具体服务时，可以用联络本身确认 A。若只说明能得到什么服务、谁能使用及有效入口，另行按 [S](access.md) 核对。通用热线、机构名、联络名单和媒体电话单独不够。一个电话可以有多个用途，不能靠号码补填咨询、投诉、申请或提交。

## 三个可以复核的问题

**谁在联系谁。** [211 LA 对处理量的回顾](https://www.211la.org/2025-la-wildfires)和[县政府信息处的联系方式](https://lacounty.gov/2025/01/08/eaton-fire-january-8-2025-morning-update/)没有在这些位置给居民分配任务。只在能把旧动词位置定位到机构发布渠道中的名词、旧对象定位到发布机构时，才标为 `B.provider_channel`。同页别处的居民建议单列。

**能联系谁办哪件事。** [Malibu 灾后资源](https://recovery.lacounty.gov/malibu-fire-recovery-information-resources/)中查询或为 M&C 申报致电，只支持 `property_claim_inquiry`。没有直接说明电话能办结。清障热线支持 `fire_debris_contact`，若程序在星期缩写处切开，接听时段待核。[Eaton 火灾指南](https://chu.house.gov/EatonFire)中，保险厅求助与 FEMA 咨询各保留联络对象、条件和号码，不据此推断投诉或重新申请。[Cal OES 的服务转移通告](https://www.news.caloes.ca.gov/state-and-fema-in-person-support-to-end-at-survivor-support-locations-in-los-angeles-county/)把网站和致电专员列在相邻句。词法分析若在 .gov 之后没有断句，只在新的明确目的、动词、热线和完整号码能分别定位时补充致电证据。

**哪些说明能给后面的选项共用。** [县政府通告](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/40e9793)和[县心理卫生局通告](https://dmh.lacounty.gov/blog/2026/02/lacdmh-continues-offering-mental-health-support-to-fire-impacted-residents-through-state-partnership/)都把山火专线与下一句全天支持分开。下一句有三项。第一项只明说打电话，另两项分别给出电话或短信。只有同一句各项都匹配受理方和号码、首项的唯一疑点确属时段连接、各项旧证据都齐全且没有互相冲突，后项才能沿用首项的受众和时段。缺项、重复机构或号码、插入新事项、跨行和撤回均不能据此放行。

| 字段 | 读法 |
| --- | --- |
| `contact_methods` | 受核对的电话、短信或访问网站的动作词位置。带有电话和短信两个动词的同一热线保留两种方式。 |
| `route_target`、`recipient_span` | 号码和明确受理方各自的位置。并列的网页另保存在 `information`。仅有旧 `access` 仍可能是同一分句里其他任务的渠道。 |
| `purpose_span`、`condition_cues` | 明示用途和适用条件。只给咨询机会时不补投诉事项。 |
| `availability_span`、`support` | 服务时段和实际引用的支持区间。新识别的多项联络不据此生成独立步骤数。 |

[LAFLA 法律援助通告](https://lafla.org/stories-events/free-legal-help-available-for-california-wildfire-survivors/)的同一段先说明受益人及资格，再给拨号选项。只有紧邻完整说明与同一类受益者相符、且没有竞争号码时才接回这项具体用途。程序仍须核实目标事件。该页的受控英文段能明确法律援助，却没有通过原有的本地事件识别，故保留 `U.event`。不以网站名补事件。

## 来源支持到哪一步

[语义角色标注](https://aclanthology.org/P00-1065/)与[并列中的共享成分](https://universaldependencies.org/u/dep/conj.html#shared-dependents-and-effective-parents-in-coordination)支持分开查执行者、接收者和共用信息。[Finkelstein 与 Notowidigdo 第 1509 页](https://economics.mit.edu/sites/default/files/2022-08/aaFinkelstein_Noto_QJE_August_2019%20%281%29.pdf#page=5)列出办理与获得协助两种电话用途。[NANPA 号码结构](https://nanpa.com/sites/default/files/2026-03/2025_NANPA_AnnualReport_FINAL.pdf#page=19)用于辨认北美十位号码。[ITU-T E.161 §2.2 选项 A](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-E.161-199505-S%21%21PDF-E&lang=e&type=items#page=7)用于核对明写的字母和数字是否相符。程序不拨号，也不核实号码当前归属。

具体英文结构、只接回同段紧前说明、同一组所有项目须无冲突，都是本研究的保守实现。传递共同受众仍有漏检风险。旧版部分直接联络已经提名，但圈在谈话目的或帮助类型上。将动词移到拨号位置不能直接解释为新增行动。两个县通告高度相似。版式变体不构成独立新闻验证。

[联络核对代码](../actiondict/contact.py) · [结构测试](../tests/test_contact.py) · [55 条优先规则](priority.md) · [版本表](../README.md)

~~~sh
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.8 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.3.7 --version R11-E.3.8 < /path/to/your/article.txt
python3 -B -m unittest tests.test_contact
~~~
