# R11-E.3.5 · 读者要做什么，哪些词只说明前提或用途

[洛县清障公告](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/3e1ae7b)中，有一组业主因退出政府项目或未交表格而需要另办许可并聘请承包商。旧词表能找到提交表格的词组。若把它也记作这组业主现在的任务，读者得到的步骤就错了。

本版继续使用[行动定义](guidance.md)和[篇级统计办法](measurement.md)。[主程序](../actiondict/focus.py)及[防护措辞](../actiondict/protection.py)在既有词表之外检查直接关系。旧版和默认入口不变。结果是供复读的提名。

## 处理顺序

1. 先保留 E.2 对同一材料的判断。按 [E.3.4](choices.md) 核对选项，识别有限的、可以指回具体来源的动作结构。检查执行者、受事、指引语气和与目标火灾的关联。单独的机构称谓不能替代受众或项目。
2. 分开记录主要行动、必要条件、参与办理的其他人、用途和并列对象。目的中的行动名词、未做的事和假定前提可能只是辅助说明。一个受事短语有两种许可时，保留其结构，步骤数留空。
3. 对重叠记录检查是否只有一种可解释的对应。动词所在处与原受事都要能由同一行动说明。原有的日期、受众争议和独立支持保留。识别到重复项时只撤销重复的自动提名，并保留原先的坐标和版本记录。歧义影响哪个受众就在哪一列复读。

[PropBank](https://aclanthology.org/J05-1004/) 区分谓词所需论元和修饰语。[条件范围研究](https://aclanthology.org/W07-1015.pdf#page=5)提示需确定条件由哪一项承接。[名词性行为表达](https://aclanthology.org/L16-1628/)与[并列关系](https://universaldependencies.org/u/dep/conj.html)解释同一词形、同一动词可能承担的不同功能。以上研究支持要核对的区别。这里的英语形式、字段和保守的送审方式由本项目选择，没有新增词距、分值、比例或频数要求。

## 可回查的措辞

| 公开来源 | 代码与适用边界 |
| --- | --- |
| [受灾房产问答，保险和损失记录](https://admin.publichealth.lacounty.gov/media/wildfire/docs/properties_burned_areas/FAQs_PROPERTIES_IN_BURNED_AREAS-English.pdf#page=16) | `photograph_damage` 将拍摄与照片分开。即使咨询的主题是提交索赔，`consult_insurer` 也只记咨询。没有独立提出索赔的证据时不另立一项。 |
| [清障项目选择](https://www.news.caloes.ca.gov/deadline-to-submit-right-of-entry-forms-extended-to-april-15-for-survivors-of-la-wildfires/)和[另行清障的条件](https://content.govdelivery.com/accounts/CALACOUNTY/bulletins/3e1ae7b) | `submit_entry_choice` 保存提交、日期、加入或退出两个填写选项。另一种结构中的 `obtain_debris_permit` 和 `hire_debris` 共享业主的适用条件。末尾期限能否覆盖前项须另核。 |
| [重建许可中心](https://www.news.caloes.ca.gov/rebuilding-process-guidance-one-stop-permit-centers-available-for-property-owners-impacted-by-eaton-and-palisades-fires/) | `apply_permits` 保存并列的许可类型。申请许可不会因为中间出现临时住房而改成申请安置。 |
| [电力公司协议，Attorney Submissions](https://download.edison.com/406/files/20261/wildfire-recovery-compensation-program-protocol.pdf) | `utility_claim` 记录收表机构和无律师代理的限制。只凭该句仍要查具体项目，不能改记为申请一般援助或保险赔偿。 |
| [洛县公共工程署](https://pw.lacounty.gov/explore-public-works/burn-area-residents-urged-to-prepare-for-potential-mud-and-debris-flows/)、[封路通告](https://www.fire.ca.gov/incidents/2025/1/7/palisades-fire/updates/5910a24b-1af9-4e03-bf7c-dbac9f728d7a)和[强降雨通告](https://lacounty.gov/2025/12/22/la-county-residents-in-recent-burn-areas-urged-to-prepare-and-stay-aware/) | `heed_evacuation` 保留收到通知的条件。`clear_drainage` 与 `use_sandbags` 是两项动作，后者的引流和防护目的另存。`keep_off_street` 不推断已停的车辆必须移动。`heed_closures` 保留共同的遵守要求。`avoid_flood` 只将有明确否定的动词列为劝阻。 |
| [受影响区域外住宅问答](https://admin.publichealth.lacounty.gov/media/wildfire/docs/residentialproperties/FAQs_PROPERTIES_JUST_OUTSIDE_BURNED_AREAS-ResidentialProperties-English.pdf#page=10)、[间接受影响住宅问答](https://admin.publichealth.lacounty.gov/media/wildfire/docs/indirectly_residentialproperties/FAQs_PROPERTIES_IN_INDIRECTLY_AFFECTED_AREAS-ResidentialProperties-English.pdf) | `limit_outdoors` 的 `restriction=limit` 表示限制强度。`wear_protection` 单独核对必要性条件。`stay_indoors` 的程度限定不传给 `close_windows`。`wet_cleaning` 将工具和具体表面分开。`avoid_cleanup_alone` 保留有害物质与专业协助的限制。 |
| [受灾房产问答，庭院、用水与清理](https://admin.publichealth.lacounty.gov/media/wildfire/docs/properties_burned_areas/FAQs_PROPERTIES_IN_BURNED_AREAS-English.pdf) | `protect_from_ash` 保存受保护者和接触对象。`test_soil` 只解析明确的句内所指。`arrange_water_test` 不推断住户亲自化验。`raised_beds` 缺少防污染用途时送复读，`avoid_planting` 不扩大禁止对象。 |

## 核对结果

- `purpose_span`、`method_span`、`referent_span`、`examples_span` 和 `components` 是同一输入中的辅助位置。其单位与主要位置一致，采用 Unicode 字符的左闭右开区间。它们不能单独作为额外行动或步骤。主位置的交叠和语义上是否正确应分开记录。
- 若某条旧提示仅凭词形，或两个候选可能共指，先核对 `review_fields`、`e2`、`e2_index`、`condition_cues` 和 `scope_source`。当程序本身未能复原连接时，读者仍可能直接看懂。
- 以上措辞用于方法开发，无法估计新闻中的误判率或遗漏率。机构网页的指引可能有时效和当地适用范围。它们在这里仅用于语言分析。
- [结构测试](../tests/test_focus.py)核对共指、日期、限制语、历史兼容性和角色边界。[返回版本表](../README.md) · [保存版本](checkpoints.md)
