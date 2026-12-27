# R11-E.3.4 · 选择、对象和办理方式

[洛县消费者事务部门](https://dcba.lacounty.gov/newsroom/dcba-stories-preventing-rental-price-gouging/)让怀疑租金被哄抬的读者选择在线举报或联系消费者保护团队。一个位置命中了举报这个词，仍然可能漏掉另一个选择。反过来，[AltadenaWILD](https://www.altadenawild.org/stories-and-actions/help-us-prioritize-our-next-steps)邀请读者通过填写社区优先事项调查表达意见。这里的反馈和填表描述同一次参与。

[程序](../actiondict/choices.py)沿用[居民与任何读者的定义](guidance.md)和 [E.3.3 对原有语境提名的检查](grounding.md)。先确定是不是给读者的具体选择，再记录必要对象、直接条件和可选细节。一个动作只能凭自身证据通过。遇到项目归属、动作所指或读者身份不清，送对应列复读。只有角色不明、行动本身已确定给读者时，才可保留任何指引的肯定。

## 判读依据

[Bonial 与 Palmer，2016](https://aclanthology.org/L16-1628/)讨论由动词和名词共同表达行为时的标注问题。[Universal Dependencies 对受事](https://universaldependencies.org/u/dep/obj.html)和[复合成分](https://universaldependencies.org/u/dep/compound.html)的区分说明，同一拼写可能承担不同的句法功能。[条件从句的范围](https://aclanthology.org/W07-1015.pdf#page=5)和[并列中的共享成分](https://universaldependencies.org/u/dep/conj.html)提示应分别核对前件和并列项。这里采用小范围、可读的匹配程序。文献没有规定本项目的英语词形、具体决定或一个通用的词距阈值。

| 可查的用法 | 本项目怎样处理 |
| --- | --- |
| [加州保险局烟损投诉说明](https://www.insurance.ca.gov/0400-news/0100-press-releases/2025/release054-2025.cfm)、[洛县公共卫生部门对业主和租户的通知](https://publichealth.lacounty.gov/eh/docs/about/revised-notice-to-altadena-area-property-owners.pdf#page=1)、[租户资源页](https://recovery.lacounty.gov/renters/) | `complaint` 分开记录先前拒赔条件、损失事由、被投诉方和明确受理方。烟灰损害可以直接说明事项。受理人缺失不会否决清楚的行动，机构名称单独不能补出损失事由。投诉对象是保险提供者时，保存被投诉方，不自动推定收件人。 |
| [加州应急部门的申诉问答](https://www.news.caloes.ca.gov/myths-vs-facts-fema-disaster-assistance/)、[另一种条件次序](https://www.news.caloes.ca.gov/details-matter-when-filing-a-fema-appeal/)、[FEMA 问答第 4 页](https://www.fema.gov/print/pdf/node/651146#page=4) | `appeal_fema` 区分申诉权、对决定不服的条件和直接申诉的对象。相邻的代词必须与前件主体相符。不会从一处申诉权另造首次申请。 |
| [承保状况证明](https://www.news.caloes.ca.gov/insured-dont-miss-out-on-fema-assistance-todays-the-last-day-to-apply/) | `submit_insurance_proof` 限于交给 FEMA 的文书。提交保险证明与向保险公司索赔分开。事件联系仍需通过。 |
| [东区租户指南](https://www.eastsideleads.org/currenttenantprotections)、[洛县押金说明](https://dcba.lacounty.gov/portfolio/security-deposits/) | `end_lease` 与 `return_to_rental` 可并列，修复完成这一条件只修饰后项。`sue_landlord` 需要租户与房东关系。小额法庭名称中的复数名词不能用作索赔动词。 |
| [洛县消费者事务部门](https://dcba.lacounty.gov/newsroom/dcba-stories-preventing-rental-price-gouging/) | `report_gouging` 的动词是提交，举报是所提交的事项。对同一问题另给明确联系选项时另记 `contact_consumer_office`。保留共同条件和并列关系。 |
| [恢复工作报名](https://www.wildfirela.org/volunteer/)、[Irving 图书馆参与方式](https://irvingtx.gov/get-involved)、[洛杉矶区域食物银行](https://www.lafoodbank.org/fire/) | `register_volunteer` 只说明登记。`volunteer` 在直接邀请中可为动词，也可为招募对象。与捐款并列时分别保存。用途无法确认为此次火灾时，两项均待核。图书馆材料只用来核查词性。 |
| [洛杉矶消防部门的送物限制](https://lafd.org/news/wildfire-donations-your-generosity-inspiring)、[United Way 募款](https://unitedwayla.org/wildfire-response-resources/)、[Mission Viejo 接收说明和后续回复](https://www.missionviejo.gov/news/help-victims-la-wildfires)、[俱乐部救济基金](https://www.labgc.org/fire-relief/) | `donate` 保留参与或劝阻方向。限定地点的禁止不推及其他地点。将会收取物资的被动句和泛称捐赠的标题，单列待核，防止跨段借错时间、项目和用途。 |
| [AltadenaWILD 具体问卷](https://www.altadenawild.org/stories-and-actions/help-us-prioritize-our-next-steps) | `participate` 只合并明确连接的反馈与问卷。沿用客户体验、个案登记等用途排除。标题或作用范围不清仍需复读。 |

## 哪些变化可以据此断言

- 一般词形、地名和机构名均可有其他用法。仅当原动词确实嵌在名词短语里才复核。能由同向行动的明确受事完整解释且没有另列支持或风险时，旧位置保留为 `X.embedded_noun`。证据不足时保留 `U.nominal_link` 和 `machine_form`，不把名词再当成已确认的动词。
- 同一篇中旧提名及新位置都可查。版本对照保留逐项和篇级两种结果，不按词距、相似度或结果比例选版。步骤不完整时仍返回空值。
- 资料来自英语机构页面，用来追溯表达和复现问题。没有把页面当作新闻抽样或合格线依据。对新闻的有效性与完整性须另做独立判读，不能把程序能处理的例子当作实际准确率。

[回到版本表](../README.md)　·　[结构测试](../tests/test_choices.py)　·　[保存新版本](checkpoints.md)
