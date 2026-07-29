# 西方占星分析 Skill

这是一个面向 Codex 的可复用西方占星分析 Skill，支持本命盘、星盘截图读取、年度运势、月度分析、单日运势、生时校正、星历补全和定时报告。当前版本：1.4.0。

Skill 目录位于 `analyze-western-astrology/`。它不会硬编码任何个人出生资料；每位用户都需要单独提供自己的信息。

## 功能

- 本命盘：结合整宫制古典占星与普拉西度制现代占星，分析性格、优势与弱点、事业、财富、婚姻和伴侣。
- 年度运势：结合本命盘、太阳返照盘、叠盘、行运和主要相位。
- 月度运势：默认按月返周期，结合本命、日返、月返和行运进行多重验证。
- 单日运势：分析当天精确行运，并在三重验证中概括本命与返照背景；同时包含身体能量、心理状态、情绪注意力等个人状态。
- 生时校正：由用户自愿选择，使用多个有日期的人生事件筛选候选时间；不依靠“像不像某个上升”作主要判断。
- 截图读盘：读取用户上传的一张或多张星盘截图，整理星体、宫头、角点和相位，并标记每项置信度与缺失字段。
- 会话数据：用 `chart-data.json` 统一保存本命、返照、行运、来源、有效期与冲突；用户经历按需隔离在 `user-context.md`。
- 追问模式：复用仍有效的盘面和已有报告，自动检查目标日期、所在地和数据覆盖，只补取缺失或失效的数据。
- 星历：通过通用脚本获取NASA/JPL数据，检查年度星历完整性，补充缺项，并生成未覆盖年份的数据与工作簿。
- 定时任务：在宿主环境支持自动化时创建年度、月度或自定义周期报告。

## 安装

将整个 `analyze-western-astrology` 文件夹复制到 Codex 的 Skills 目录，或从 GitHub 仓库安装。安装后可通过 `$analyze-western-astrology` 显式调用；支持隐式 Skill 调用的环境也可以直接提出占星分析请求。

## 开始使用

首次分析通常需要：

- 公历出生年月日；
- 出生时间或已知范围；
- 出生地点；
- 出生时间来源与大致误差；
- 想分析的主题和时间范围；
- 日返或月返发生时所在城市（预测需要时提供）。

示例：

> 使用 `$analyze-western-astrology` 帮我做本命盘分析。请先确认报告框架，再告诉我还缺哪些出生资料。

> 使用 `$analyze-western-astrology` 分析我下一次月返周期的事业与感情运势，并用日返和行运交叉验证。

> 使用 `$analyze-western-astrology` 设置月度运势任务。默认按月返周期，但告诉我以后如何修改周期。

## 默认规则

- 每次分析前先确认报告框架和用户特别关注的问题。
- 本命盘的古典占星部分使用整宫制，现代占星部分默认使用普拉西度制。
- 推运、太阳返照和月亮返照默认使用普拉西度制，综合解读，不机械拆分古典与现代。
- 本命盘读取全部可用小行星和特殊点，但严格降低其解释权重；返照和行运不默认开启全部小行星。
- 年度、月度和日运都先检查本命相关领域，再解释返照与行运触发。
- 重要判断同时列出高权重支持与制约证据；高权重结构决定方向，低权重因素只修饰难度、时间或表现，不按相位数量投票。
- 返照盘和行运盘的主要相位不能省略。
- 用户选择几类就生成几份独立文件；不得遗漏已选模块，也不生成未选模块。自定义周期或专题另建独立文件。
- 用户只选择本命、年度、月度、单日或自定义时间段；技能内部自动组合所需返照与行运，不要求用户选择日返或月返技术。
- 每份报告先通过独立数据门槛：盘面元数据、星体、四轴/宫头、主要相位、缺失字段和校验状态齐全后才能解读。
- 每份报告必须加粗关键结论、等级、主次排序、时间窗口和行动建议，但不加粗整段原始数据。
- 运势报告采用五模块格式：精确数据与核心天象、按容许度排序的相位与叠盘、分领域分析、综合判断、事件剧本与优先级。
- 单日报告不重复展开本命、年度和月度背景，只在三重验证中概括，并固定增加非诊断性的个人状态分析。
- 报告完成后提供三至五个贴合本次内容的后续问法，例如未来三个月事业与感情、下一次事业变动节点、伴侣画像或具体决策日期。
- 月度报告及月度定时任务默认使用月返周期。用户可以随时改为自然月、固定日期或自定义周期。
- 生时校正是自愿选项。用户拒绝时说明精度影响，并继续完成可行的分析。
- 星历脚本默认启用HTTPS证书校验，保存JPL API签名、请求来源和采样精度；食相仅先生成候选，必须再用权威食相目录确认。
- 结论使用条件式表达，不把占星描述成科学证明或确定事件。

## 目录

```text
analyze-western-astrology/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── automations.md
│   ├── chart-data-contract.md
│   ├── chart-data-and-validation.md
│   ├── ephemeris.md
│   ├── follow-up-qa.md
│   ├── forecasting.md
│   ├── intake-and-rectification.md
│   ├── natal-report.md
│   ├── report-delivery.md
│   └── screenshot-intake.md
├── assets/
│   ├── chart-data.example.json
│   └── ephemeris-template-map.example.json
├── scripts/
    ├── analyze_ephemeris.py
    ├── build_ephemeris_workbook.mjs
    ├── fetch_horizons_ephemeris.py
    ├── fill_ephemeris_template.mjs
    ├── score_rectification_evidence.py
    ├── validate_chart_snapshot.py
    ├── validate_report_bundle.py
    ├── validate_session_data.py
    └── verify_ephemeris_workbook.mjs
└── tests/
    └── test_workflows.py
```

## 自动生成年度星历

完整命令、匿名本命点格式、证书选项、工作簿结构和校验方法见 `analyze-western-astrology/references/ephemeris.md`。

Python部分不需要额外第三方库；部分Windows Python发行版可能需要安装 `tzdata` 才能使用IANA时区。`.xlsx` 生成、模板填充和渲染使用Codex电子表格运行时提供的 `@oai/artifact-tool`。JPL星历用于公共天象和个人行运时间复核；本命宫位、角点、日返盘和月返盘仍由排盘软件或经确认的清晰截图读取。

## 测试

使用Python标准库运行：

```powershell
python -m unittest discover -s analyze-western-astrology/tests -v
python analyze-western-astrology/scripts/validate_session_data.py path/to/chart-data.json
```

正式发布前还应运行全年JPL压力测试、工作簿重新导入验证以及ZIP跨平台条目检查。

使用 `tools/package_release.py` 可重新生成干净的GitHub上传文件夹和跨平台ZIP；脚本会拒绝包含反斜杠路径的ZIP条目。

## 隐私与限制

不要把用户的出生资料、位置、健康事件、婚姻事件或其他敏感经历提交到仓库。生时校正问题均为选答。资料不足时，Skill 应降低可信度或仅做时间敏感性分析，不能假装精确到分钟。

占星分析适合用于自我反思和规划参考，不应替代医疗、法律、财务或心理健康专业意见。

## 许可

本仓库使用MIT许可证，详见 `LICENSE`。
