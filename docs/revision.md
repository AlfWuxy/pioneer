# R11-E.3.1 · 核对一项行动的证据

[指引定义](guidance.md)和[55 条优先规则的来历](priority.md)沿用 E.3。只在需要时指定修订版。命令在本机比较同一份授权输入。

~~~sh
python3 -B -m actiondict --compare R11-E.3 --version R11-E.3.1 < /path/to/your/article.txt
python3 -B -m actiondict --compare R11-E.2 --version R11-E.3.1 < /path/to/your/article.txt
~~~

## 哪些证据值得改变提名

机构网页说明某种措辞真实存在。下列处理是本项目对这些关系的解释。适用时间以报道中的叙述为准，网页更新不会追溯改变报道。开发时用到的公开材料不能用来估计新闻识别准确率。

| 读到的关系 | 机器处理与限度 | 依据 |
| --- | --- | --- |
| 家庭获得可申请的项目和明确的办理期 | `application_window` 保留申请动词、对象、受众和日期。单一手续不增加一次服务提名。明确开始日后的许可可以成立，未来可能批准或单纯说明资格仍不够。 | [洛县家庭补助](https://recovery.lacounty.gov/2025/02/14/la-county-launches-household-relief-grant-to-support-families-impacted-by-eaton-and-pacific-palisades-fires/) |
| 星期与年月日连续说明同一时限 | 按一个日期处理。若有完整年份，核对真实日历和星期。无年份只查月日是否可能，不使用运行当日推断过期。多个项目共用一个申请动词时，只确认存在申请选项，项目拆分待核。 | [州级延期通知](https://www.news.caloes.ca.gov/fema-extends-deadline-to-apply-for-wildfire-disaster-assistance/)及[洛县补充说明](https://ceo.lacounty.gov/2025/03/20/ardi-latest-news/extended-fema-deadlines-for-wildfire-recovery-assistance/) |
| 本地受影响的具体群体与火灾有明确修饰关系 | 增加洛杉矶居民、邻里或工作群体与火灾直接相关的少数形式。个人失业援助中的劳动者可以是实际申请人。不能由商户获益推出全体住户有资格。 | [县政府失业援助段](https://lacounty.gov/2025/03/31/update-last-day-to-apply-for-fema-individual-assistance-and-sba-disaster-loans/) |
| 申请条件列出曾所属的撤离区 | 区名不构成撤离指令。该项申请能否成立另看动词和项目。 | [工作救济基金](https://opportunity.lacounty.gov/worker-relief-fund/)与[青年资格条件](https://opportunity.lacounty.gov/how-we-help/emergency-resources/) |
| 既往领养的来源地点、不同机构前后相邻 | 过去从某处领养不能推出仍有一项服务可领。受益人证据跨过不同的具名机构时，相关服务转 U，保留检查位置。 | [洛县动物服务回顾](https://animalcare.lacounty.gov/news/the-los-angeles-county-firestorms/)及[服务中心迁址](https://www.news.caloes.ca.gov/disaster-recovery-centers-to-permanently-close-may-31-resources-transitioning-to-new-locations/) |
| 明确邀请、活动名和个人携物 | 识别条件后的捐赠邀请。志愿活动名称作主语时排除该读法。携带食物不直接认定为捐赠，结合个人使用、捐助用途和事件判断。 | [Mammoth Lakes 募捐](https://www.townofmammothlakes.ca.gov/List.aspx?MID=3873)、[州志愿活动回顾](https://www.californiavolunteers.ca.gov/community-climate-action-day-brings-la-county-volunteers-together-to-rebuild-and-strengthen-resilience-after-la-fires/)、[EPA 清理说明](https://www.epa.gov/wildfires/protect-yourself-ash)及[捐助提醒](https://www.news.caloes.ca.gov/smart-giving-helpful-ways-to-support-disaster-survivors/) |
| 并列词共享语气、条件或入口 | 两个明示的参与行为分列，渠道可共用。若并列后新写一个入口，绑定对应的目的。没有换人或延续语气的可靠证据时交复读。 | [Cal State LA](https://news.calstatela.edu/2025/01/15/how-to-help-those-impacted-by-the-wildfires/)、[Santa Monica College](https://www.smc.edu/news/2025/2025-01-18-smc-foundation-to-hold-a-four-day-fire-disaster-support-distribution-event.php)及[州志愿机会入口](https://www.californiavolunteers.ca.gov/california-service-corps-activates-for-mlk-day-of-service-and-giving/) |
| 否定的管辖范围 | 前件无法参加不取消后件另给的选择。区分共用一个否定的两个动作与警报名词中的否定。这里仅处理能认出的局部构式。 | City of Monrovia, *City Manager’s Update*, 2025-03-21, no. 3568，开场信的动物领养段、[CDC 水务通知](https://www.cdc.gov/water-emergency/about/drinking-water-advisories-an-overview.html)及[否定范围标注研究](https://aclanthology.org/S12-1035/) |
| 同一电话既有专线名也有号码 | 明确连在同一拨打动作上的名称与号码只算一次。共用动词的不同对象仍需分开。 | [州政府防欺诈段](https://www.news.caloes.ca.gov/protect-your-fema-assistance-eligibility-and-apply-now/) |

## 程序怎样保留冲突

- [证据匹配](../actiondict/links.py)与撤回检查使用同一套位置关系。确定属于同一项的撤回和豁免继续有效。可能相同的对象先保留未决及其支持位置。不同的明确对象不能只凭共用动词互相否决。
- 当相同位置仅有 A 和 P 的角色争议且指引确实成立时，`any` 保留肯定，其他列各自核实。方向冲突或连行动是否成立都没有把握时，不使用这项例外。独立的旧提示与新命中可以分占两行，行数本身不能代表任务数。
- [时限和邀请](../actiondict/options.py)提供证据位置。[补充核对](../actiondict/revision.py)只保留独立可用的时段，旧的待核日期不自动污染另一段明确的营业时间。`window_kind` 区分开办日和截止日，`window_span`、`condition_cues`、`route_target`、`scope_source` 按实际证据提供。E.3 与本版的 `e2_index` 始终参照 E.2，若要比较两个新版本，用各自的主位置与支持位置。
- [结构测试](../tests/test_revision.py)检验撤回、重合、分歧、日历和地址等程序性质。日期冲突、不同人物或多种合理绑定仍需全文复核。跨句提示、文章判断、任务完整性和首次位置继续分别处理。
