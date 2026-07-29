# 会话级盘面数据契约

## 目的

每个分析会话维护一份 `chart-data.json`，作为本命盘、太阳返照、月亮返照、行运和星历复核的统一事实层。报告只解释该文件中已经验证的数据；不得从报告正文反向补造盘面字段。

用户经历、现实状态、偏好和反馈不写入 `chart-data.json`。需要保存时另建 `user-context.md`，避免用户叙述污染盘面事实和生时校正。

## 文件关系

```text
chart-data.json      盘面事实、来源、有效期、缺失项和冲突
user-context.md      用户自愿提供的现实背景、问题、事件和表达偏好
01-04报告.md         基于前两者生成的分析交付物
05或QA专题.md        后续新时间范围、专题或决策分析
```

`chart-data.json` 和 `user-context.md` 是会话工作文件，不计入用户选择的报告数量。不得把真实用户文件、截图或出生资料提交到 Skill 仓库。

## `chart-data.json` 顶层结构

```json
{
  "schema_version": "1.0",
  "session_id": "anonymous-local-id",
  "created_at": "2026-07-29T12:00:00+08:00",
  "updated_at": "2026-07-29T12:00:00+08:00",
  "birth_data": {
    "date": "2000-01-01",
    "time": "12:00",
    "time_range": null,
    "time_source": "birth_certificate",
    "accuracy_minutes": 5,
    "place": "City, Country",
    "timezone": "+08:00",
    "dst": false
  },
  "request": {
    "services": ["natal", "annual"],
    "topics": ["career", "relationships"],
    "period_start": "2026-01-01",
    "period_end": "2026-12-31"
  },
  "charts": [],
  "conflicts": [],
  "freshness_checked_at": "2026-07-29T12:00:00+08:00"
}
```

允许 `time` 和 `time_range` 二选一。未知字段使用 `null`，不得编造占位值。

## 每张盘的结构

```json
{
  "chart_id": "solar-return-2026",
  "chart_type": "solar_return",
  "house_system": "Placidus",
  "zodiac": "tropical",
  "event_time": "2026-10-29T04:15:00+08:00",
  "location": "Beijing, China",
  "valid_from": "2026-10-29T04:15:00+08:00",
  "valid_until": "2027-10-29T10:06:00+08:00",
  "retrieved_at": "2026-07-29T12:00:00+08:00",
  "source": {
    "kind": "software",
    "name": "requested chart software",
    "url": null,
    "artifacts": []
  },
  "points": [],
  "cusps": [],
  "aspects": [],
  "missing_fields": [],
  "validation": {
    "status": "PASS",
    "notes": []
  }
}
```

`chart_type` 使用 `natal`、`solar_return`、`lunar_return`、`transit` 或 `synastry`。`source.kind` 使用 `software`、`screenshot`、`user_export` 或 `ephemeris`。星体、宫头和相位字段可复用 `screenshot-intake.md` 的单盘结构。

太阳返照和月亮返照必须有 `valid_from` 与 `valid_until`。行运盘必须有 `event_time`，或用 `valid_from`、`valid_until` 声明覆盖范围。每张盘必须保存 `retrieved_at`、来源、缺失字段和校验状态。

## `user-context.md` 结构

仅在用户提供盘面以外的信息时创建或更新：

```markdown
# User Context

更新时间：ISO 8601时间

## 分析偏好

- 关注主题：
- 期望篇幅与表达方式：
- 不希望写入正式报告的提问：

## 当前现实背景（可选）

- 职业／学业状态：
- 感情状态：
- 预测期间所在城市：

## 生时校正事件（可选）

| 日期或范围 | 事件类型 | 用户确认程度 | 备注 |
|---|---|---|---|

## 反馈与修正日志

| 时间 | 原判断 | 用户反馈 | 处理 |
|---|---|---|---|
```

只保存当前任务需要的信息。敏感问题均为选答；不要复制无关聊天，也不要把用户反馈改写为盘面事实。

## 来源优先级与冲突处理

用户明确指定排盘软件时，该软件是盘面、宫位和返照角度的主来源。截图、导出表和天文星历用于补录或交叉检查，不得静默用自行计算结果替代。

发生冲突时，在 `conflicts` 中记录：

```json
{
  "field": "charts.solar-return-2026.event_time",
  "sources": ["software", "ephemeris"],
  "adopted_source": "software",
  "resolution": "已复核输入与时区，保留软件返照时刻",
  "impact": "若未解决，不使用返照四轴做精确判断"
}
```

不要选择更符合预期结论的一方。若冲突涉及日期、时区、地点、返照时刻、上升、天顶或宫头，相关报告不得标记为 `PASS`，直至解决或用户接受明确降级。

## 数据失效规则

- 本命盘：出生资料、时间精度、黄道和宫制未变时可复用；任一项变化都重新读取相关盘。
- 太阳返照／月亮返照：目标时刻必须落在 `valid_from` 与 `valid_until` 内，且返照地点与本次请求一致。
- 行运：目标时刻或范围必须被该行运记录覆盖。“今天”“现在”“当前”必须按本次会话日期重新定位，不引用旧报告中的相对时间标签。
- 星历：目标日期必须位于文件覆盖范围，且来源、采样精度和校验状态可见。
- 所有盘：用户改变地点、时区、目标日期或出生资料时，重新执行受影响部分的有效性检查。

读取时间新不等于数据有效；有效性由目标时刻、覆盖范围、地点和输入一致性共同决定。

## 降级矩阵

| 缺失或冲突 | 禁止或降级的结论 |
|---|---|
| 出生时间或四轴不可靠 | 不做精确宫位、角点、事业轴和分钟级生时判断 |
| 宫头缺失 | 不做依赖象限制宫的宫主链结论 |
| 主要相位表缺失 | 不完成对应返照或行运报告的强弱排序 |
| 相位入相／出相未知 | 不声称已经过峰或即将达到峰值 |
| 日返／月返有效期不明 | 不判断其是否覆盖目标日期 |
| 返照地点不明 | 不使用返照四轴和宫位作高精度判断 |
| 行运未覆盖目标日期 | 不引用旧行运回答“当前”问题 |
| 星历与盘面存在关键冲突 | 相关结论标记 `PARTIAL` 或 `BLOCKED` |

运行 `scripts/validate_session_data.py chart-data.json`。只有验证通过且所选报告的数据门槛满足时才开始正式解读。
