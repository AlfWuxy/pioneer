# R11-E.3.3 · 核对主题词究竟指向什么行为

在[洛县返区通知](https://recovery.lacounty.gov/2025/01/21/6th-update-for-palisades-fire-tuesday-january-21-2025-repopulation-and-safety-guidelines/)中，公路名是检查站地址的一部分，居民得到的选择是进入已经开放的区域。[加州消防部门的返区说明](https://www.fire.ca.gov/incidents/2025/1/7/palisades-fire/updates/5910a24b-1af9-4e03-bf7c-dbac9f728d7a)也给出公路名，要求居民先到指定集结点报到。只保留公路名会丢掉读者要做什么。

这是一个**可选的保守筛查版本**。它只复查 [E.3.2](evidence.md) 已判为居民行动、规则名为 `A.context` 且未保留动词位置的记录。其他路径、原词表、服务、公众参与和默认版本不变。查明一个程序为何暂缓提名，与证明文章没有行动指引是两件事。

## 如何判断

1. **先看对象属于谁的哪项行为。** 在原句中找建议、命令、许可或保护性禁止，连回行为、必要对象和条件。允许独立表达行为的撤离用语。名词化和间接建议仍适用[原定义](guidance.md)，没有普遍要求每个肯定项都必须写出动词。
2. **核对旧位置与新证据的关系。** 只承认能够完整落在该行为、对象或有直接连接的用途、例子、地点及条件中的旧位置。原分句不能从别处借用行为。一个明确的材料并列清单可跨越清单内部的切分。并列选择只有具备共同的指引语气才能承接前项。已经占用、部分重叠或有多种解释的动词均留待复读。
3. **保存当前能确认的内容。** 可以辨认行动时保留 A，位置移到实际行为。无法证明细分主题时留空，步骤另核。明确的机构职责为 B，纯描述、泛泛警示、单独被误认成指令的条件前件为 X。程序无法确认关键关系时，经 U 送相应受众列复读。另有肯定证据的文章仍可为 Yes。

不增设词距、文章长度、频率或得分门槛。不会根据一个案例自动向整批文章添加同类行动。[识别程序](../actiondict/grounding.py)只对既有提名重新核对。它不承担穷尽全文所有行为的功能，也不保证能读懂机构材料的所有改写。

## 为什么如此取证

| 区分 | 依据和实现边界 |
| --- | --- |
| 行动、对象和附加信息 | [PropBank，表 1 附近的修饰成分](https://aclanthology.org/J05-1004.pdf#page=7)分别记录地点、时间、方式和目的。[Gerber 与 Chai](https://aclanthology.org/P10-1160.pdf#page=2)研究名词谓词的隐含论元。两者说明为什么应重读相关内容。缺少动词坐标不等于人也找不到行动。 |
| 短语动词和条件 | [UD 的动词小品词关系](https://universaldependencies.org/en/dep/compound-prt.html)解释为何参与与退出要保留完整短语。[并列及共享成分](https://universaldependencies.org/u/dep/conj.html#shared-dependents-and-effective-parents-in-coordination)有助区分共同的语气和各项专有的对象。[MinIE，第 5.1–5.2 节](https://aclanthology.org/D17-1278.pdf#page=5)将否定和情态与命题内容分开检查。 |
| 某项行动与具体的办理方法 | [PEMAT 第 20–22 项](https://www.ahrq.gov/health-literacy/patient-education/pemat9.html)分别考察能否识别行动和是否交代执行步骤。具体任务清楚后，不因缺少完整办事方法而否决该任务。|
| 判读不确定与程序缺证 | 人工判读的分歧应来自文本。程序缺证还可能源于未收录的句型、切分或回指。将这类记录单列为机器复读项，是本项目的保守选择。比较时保留 E.3.2 和全部未决篇。 |

这些文献提供分析依据。具体英文搭配、词形变体、所需的限定语和复读规则由项目制定，仍需独立核查。

## 可回查的用法

下表按行为归组。一个来源可以支持区分两种做法，即使它没有使用程序枚举的全部词形。下面也列出仅用来判定语气能否承接的前项。

| 程序中的行为 | 对应的原始材料与区分 |
| --- | --- |
| `reentry`、`check_in`、`evacuate`、`prepare_evacuation` | 开头两份返区通知、[CAL FIRE 疏散术语](https://www.fire.ca.gov/incidents/)和[洛县撤离预警第 1 页](https://lacounty.gov/wp-content/uploads/2026/02/Feb-15-Evacuation-Warning-Handout-English-and-Spanish.pdf#page=1)。分别判断准入、报到、撤离和为撤离作准备。 |
| `download_alert_app`、`alert_site` | [洛县 11 月 14 日](https://lacounty.gov/2025/11/14/residents-in-recent-burn-areas-urged-to-prepare-and-stay-aware/)和[12 月 22 日](https://lacounty.gov/2025/12/22/la-county-residents-in-recent-burn-areas-urged-to-prepare-and-stay-aware/)的两份通告。下载预警应用或访问网站确认撤离状态，不据此推定已下达撤离命令。 |
| `join_cleanup`、`decline_cleanup`、`choose_cleanup`、`submit_form` | [清障项目问答](https://recovery.lacounty.gov/debris-removal-original/phase-2/)、[选择退出的后果](https://recovery.lacounty.gov/debris-removal-original/options/)和[州应急部门的表格说明](https://www.news.caloes.ca.gov/three-days-left-to-submit-your-right-of-entry-roe-form-to-la-county/)。有明确选项与只描述条件后果的语句分开。缺回指对象时保留疑问。 |
| `debris_inquiry`、`visit_information` | [清障咨询](https://www.news.caloes.ca.gov/wildfire-debris-nearly-cleared-in-southern-california-cleanup-mission/)、[办理地点和查询页面](https://www.news.caloes.ca.gov/fema-and-sba-resources-available-at-locally-run-survivor-support-locations/)和[电力公司赔偿计划](https://newsroom.edison.com/releases/now-available-wildfire-recovery-compensation-program-for-eaton-fire)。咨询清障、查看说明和递交申请分开。说明资料齐全属于描述。 |
| `apply`、`update_application`、`inform_agency` | [恢复中心通告](https://www.news.caloes.ca.gov/los-angeles-county-disaster-recovery-centers-open-tuesday-for-hurricane-force-firestorm-survivors/)、[更新申请的条件](https://www.news.caloes.ca.gov/disaster-recovery-centers-to-permanently-close-may-31-resources-transitioning-to-new-locations/)及[告知 FEMA 收到的文件](https://www.news.caloes.ca.gov/as-wildfire-survivors-receive-their-insurance-settlements-fema-disaster-assistance-can-bridge-financial-gaps/)。保险结算可能只是更新另一项申请的条件。 |
| `visit_pantry`、`contact_program`、`call_service`、`clinic_appointment` | [洛县资源通告](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/40e9793)及[县经济机会部门清单](https://opportunity.lacounty.gov/how-we-help/emergency-resources/)。区分领取点、咨询、电话和预约，保留并列选项。 |
| `contact_landlord`、`request_repairs`、`mortgage_options`、`request_relief` | [租户与房东指南](https://dcba.lacounty.gov/after-the-disaster-information-for-landlords-and-tenants/)、[总检察长灾后资源](https://oag.ca.gov/LAfires)及[房贷宽限说明](https://www.gov.ca.gov/2026/02/05/governor-newsom-announces-the-commitment-of-over-160-lenders-to-extend-mortgage-relief-for-la-fire-survivors/)。分别记联系房东、提出维修要求、了解选项与申请宽限。 |
| `photograph`、`keep_receipts`、`ask_appeal`、`denial_reason`、`check_assistance` | [加州总检察长的租赁、保险和援助各节](https://oag.ca.gov/LAfires)。拍照和留收据可各有证据。索要书面拒赔理由、询问申诉程序与提出申诉分开。核实援助是否提供也是具体的信息行为。 |
| `hire_contractor`、`contractor_license`、`submit_proof`、`check_support` | [洛县公共卫生问答](https://admin.publichealth.lacounty.gov/media/wildfire/faq.htm)与[州承包商执照查询](https://www2.cslb.ca.gov/onlineservices/checklicenseII/checklicense.aspx)。雇用、查资质、提交证明和咨询援助各自判断。 |
| `wear_protection`、`wet_cleaning`、`close_windows`、`inspect_damage`、`inspect_ash` | [返家及清洁信息](https://recovery.lacounty.gov/health-and-safety-after-fire/)、[受影响区域外住宅问答第 3 页](https://admin.publichealth.lacounty.gov/media/wildfire/docs/residentialproperties/FAQs_PROPERTIES_JUST_OUTSIDE_BURNED_AREAS-ResidentialProperties-English.pdf#page=3)与[房屋受损检查说明](https://admin.publichealth.lacounty.gov/media/wildfire/faq.htm)。区分穿戴和清洗，保存适用条件。 |
| `handle_materials`、`soil_treatment`、`avoid_ash`、`consult_source`、`follow_guidance`、`review_guidance`、`protect_belongings`、`protect_documents` | [县公共卫生问答的花园、泳池、文件和物品段落](https://admin.publichealth.lacounty.gov/media/wildfire/faq.htm)。覆土材料与清理动作、已假定的行为与后件、查看指南和执行步骤要分开。 |
| B、X 与待核项 | [物资清单](https://www.redcross.org/about-us/news-and-events/press-release/2025/red-cross-helping-in-southern-california-as-wildfires-force-thousands-from-their-homes.html)和[政府措施说明](https://www.news.caloes.ca.gov/one-year-after-los-angeles-firestorms-california-continues-all-of-government-community-recovery-efforts/)可含动作词。只有机构的职责或目标，不能直接计为居民选项。角色或语境仍有疑问的送复读。 |

## 在同一篇文章上复核

~~~sh
python3 -B -m actiondict --compare R11-E.3.2 --version R11-E.3.3 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.3 < /path/to/your/article.txt
python3 -B -m unittest tests.test_grounding
~~~

- `decisions` 报告六列判断。只用二元值会合并 Check 和 No。参见[计量说明](measurement.md)。
- 在授权环境加 `--details` 可核对 `candidate_span`、`e2_index` 和 `e2`。主坐标改变可以来自同一行动的重新定位。不要按坐标的增减直接计新增步骤。
- `review_basis=machine_link` 标识程序暂时不能确认的关系。`verb_candidates` 标出词形，`directive_candidates` 标出保留完整前文仍命中的指引语气。`part_only_candidates` 标出仅在切开分句后才出现的提示。这三组坐标不能替代已确认的动宾关系。
- `condition_cues` 为条件复读位置，可能需要补足列表或指代。方向、角色、陈述时间和生效状态仍须对照全文。坐标与历史轨迹仅供本地复核。
