# 星历获取、完整性与跨年度生成

## 目录

1. 数据来源分工
2. 自动生成流程
3. 本命点输入格式
4. 工作簿与模板模式
5. 完整性检查
6. 食相和精度限制
7. 跨年度规则

## 数据来源分工

个人行运盘的落宫、角点、宫主星和软件相位表仍从排盘软件读取。不要用JPL数据自行重建一个替代个人盘。

使用NASA/JPL Horizons作为独立天文层，获取太阳、月亮、水星至冥王星及凯龙星的地心视黄经和黄纬，用于：

- 补齐年度公共星历；
- 检查每日度数、顺逆行、换座和驻留；
- 计算公共主要相位和月相候选时刻；
- 根据已从排盘软件读取的匿名本命黄经，复核个人行运相位窗口。

JPL Horizons不提供占星宫位、上升、天顶、返照盘或月交点。此类字段必须保留软件来源，不得混淆。

## 自动生成流程

脚本均位于 `scripts/`。Python抓取和分析脚本只使用标准库；生成和验证 `.xlsx` 的脚本使用Codex运行时提供的 `@oai/artifact-tool`。

### 1. 获取任意年份的JPL数据

```powershell
python scripts/fetch_horizons_ephemeris.py `
  --year 2027 `
  --timezone Asia/Shanghai `
  --step-hours 6 `
  --output work/raw_2027.json
```

也可以使用 `--start YYYY-MM-DD --stop YYYY-MM-DD` 生成自定义范围。默认读取太阳、月亮、水星、金星、火星、木星、土星、天王星、海王星、冥王星和凯龙星。

脚本必须检查Horizons JSON中的 `error` 和 `signature.version`。如果API主版本不再是1，停止解析并重新核对官方文档。

Windows的普通Python可能缺少IANA时区数据库。若 `ZoneInfo` 报错，优先使用Codex配置的Python运行时；独立环境可以安装官方维护的 `tzdata` 包。不要改用固定UTC偏移替代有夏令时历史的地区。

HTTPS默认使用系统证书验证。被企业代理拦截时，优先使用 `--ca-file trusted-ca.pem`。只有用户明确接受风险时才使用 `--insecure`；该状态会写入JSON和工作簿说明，不得作为默认参数。

### 2. 识别天象与个人相位

不带个人参数：

```powershell
python scripts/analyze_ephemeris.py `
  --input work/raw_2027.json `
  --output work/analysis_2027.json
```

分析器默认失败即停止。只有为了查看诊断结果且用户明确同意时，才使用 `--allow-validation-fail`；带失败状态的数据不得用于正式运势报告。

带匿名本命点：

```powershell
python scripts/analyze_ephemeris.py `
  --input work/raw_2027.json `
  --natal work/natal-points.json `
  --output work/analysis_2027.json
```

默认公共主要相位不包含月亮，以控制年度噪声；月相单独生成。只有用户需要完整快速月亮相位时才增加 `--include-moon-aspects`。

### 3. 生成工作簿

先按照电子表格运行时要求，在可写工作目录或Skill根目录创建指向已配置依赖目录的临时 `node_modules` 链接。不要把链接提交到GitHub。

```powershell
node scripts/build_ephemeris_workbook.mjs `
  --input work/analysis_2027.json `
  --output outputs/2027_ephemeris.xlsx `
  --preview-dir work/previews_2027
```

### 4. 重新导入验证

```powershell
node scripts/verify_ephemeris_workbook.mjs `
  --input outputs/2027_ephemeris.xlsx `
  --preview-dir work/verify_2027
```

验证结束后检查所有预览、公式错误、日期格式、列宽、长URL和空表提示，并删除临时 `node_modules` 链接。

## 本命点输入格式

仅写用户确认过的黄经，不在仓库保存真实用户文件。示例结构：

```json
{
  "points": [
    {"name": "Sun", "longitude": 0.0, "kind": "planet"},
    {"name": "Ascendant", "longitude": 180.0, "kind": "angle"}
  ],
  "orbs": {
    "Jupiter": 1.5,
    "Saturn": 1.5,
    "Pluto": 2.0
  }
}
```

个人行运输出包含进入容许度、精确触发和离开容许度。该计算用于复核行运时间，不替代软件提供的宫位和叠盘。

## 工作簿与模板模式

生成器输出：

1. 说明；
2. 每日星历_宽表；
3. 每日星历_长表；
4. 换座清单；
5. 驻留清单；
6. 逆行周期；
7. 主要相位；
8. 月相；
9. 食相候选；
10. 个人行运；
11. 校验报告；
12. 来源。

没有本命参数时保留“个人行运”表并明确显示无记录，不能写入示例用户数据。

### 保留用户模板

用户要求沿用已上传工作簿的字段和样式时，先复制模板，在映射文件中指定数据集、工作表、起始单元格、清空范围和列字段，再运行：

```powershell
node scripts/fill_ephemeris_template.mjs `
  --input work/analysis_2027.json `
  --template work/template.xlsx `
  --map assets/ephemeris-template-map.example.json `
  --output outputs/2027_template_ephemeris.xlsx `
  --preview-dir work/template_previews
```

示例映射只作字段说明，必须根据用户模板调整。`clear_range` 为必填项，用于清除旧年份残留数据；脚本只清除内容，不覆盖模板格式，也不改动未映射的工作表。模板应预先为目标行数保留足够格式。

模板数据集支持 `daily`、`ingresses`、`stations`、`retrograde_cycles`、`major_aspects`、`lunar_phases`、`eclipse_candidates`、`personal_transits`、`validation` 和 `warnings`。每日字段使用 `Sun.position`、`Sun.longitude`、`Sun.sign` 等形式。

## 完整性检查

至少检查：

- 日期连续，起止日覆盖完整目标期；
- 时间使用指定IANA时区并同时保留UTC审计字段；
- 每个天体行数一致，黄经在0—360度内；
- 采样最大间隔未超过预定步长容差；
- 每日速度、顺逆行、换座、驻逆和驻顺齐全；
- 主要相位和月相处于目标本地日期范围；
- 逆行周期正确处理跨年开始和跨年结束；
- 用户提供本命点时，个人行运记录含窗口和精确时刻；
- JPL请求URL、API签名、TLS状态、生成时间和方法限制写入来源或说明；
- 工作簿无公式错误，全部工作表已重新导入并渲染检查。

分析器应将校验失败视为阻断条件。不得因为工作簿仍能生成，就把缺行、错位时间戳或来源签名缺失的数据标记为可用。

## 食相和精度限制

JPL脚本使用朔望与月纬进行宽松筛查。为保留很浅的半影月食，日食和月食候选均使用1.6度月纬阈值。这只是候选筛查，不判断全食、环食、偏食或半影食，也不计算接触时刻。

最终星历必须用NASA或其他权威食相目录复核日期、类型、最大食时刻和接触时刻。未复核前，工作表名称及状态始终保留“食相候选”“必须复核”。

默认6小时采样适合年度星历和主要事件筛查，事件时刻通过线性插值得到。需要更高精度的月亮事件时，改用1小时采样并再次复核。不要把插值结果冒充排盘软件或食相目录的最终精确时刻。

## 跨年度规则

当当前日期进入工作簿未覆盖年份，或用户请求未来年份时：

1. 读取原工作簿的工作表、字段、时区和格式要求。
2. 运行抓取脚本生成新年份数据，不复制旧年份天象日期。
3. 运行分析脚本重建换座、逆行、主要相位、月相和个人行运。
4. 使用工作簿生成器创建新年度文件。
5. 用权威目录复核食相，用排盘软件抽查个人关键行运。
6. 重新导入并渲染全部工作表，修复日期、截断、空值和布局问题。
7. 记录来源、API版本、TLS状态、采样步长、生成日期和校验结果。
