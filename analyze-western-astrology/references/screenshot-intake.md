# 星盘截图读取与数据确认

## 适用范围

用户可以上传本命盘、太阳返照盘、月亮返照盘、行运盘或叠盘截图。优先读取软件的数据表截图；只有盘轮时也可以识别，但不能把肉眼估计的度数当成精确值。

## 接收截图

先确认截图对应的盘型、宫制和时间。建议用户依次提供：

1. 盘面基本信息与时间地点；
2. 星体位置表；
3. 宫头或四轴表；
4. 主要相位表；
5. 本命盘需要时再提供小行星和特殊点表。

截图可以分多张上传。若文字过小、被裁切、遮挡或压缩严重，指出需要重截的具体区域，不要求用户重复上传已经清楚的部分。

## 读取流程

1. 用环境提供的图像查看能力逐张检查原图，不只依赖聊天缩略图。
2. 先抄录标题、盘型、日期、时间、时区、地点、宫制和黄道体系。
3. 再抄录星体、角点、宫头、顺逆行、宫位和相位表。
4. 将结果整理成 `chart-snapshot` JSON；格式见本文件下方。
5. 运行 `scripts/validate_chart_snapshot.py` 检查度数、星座换算、重复点位、宫位和相位引用。
6. 将已验证快照写入会话级 `chart-data.json` 的对应 `charts` 记录，并保留截图文件名、置信度、读取时间和缺失字段；会话结构见 `chart-data-contract.md`。
7. 运行 `scripts/validate_session_data.py` 检查跨盘来源、有效期与冲突字段。
8. 向用户展示一份简短的“已识别数据/模糊数据/缺失数据”摘要。只有关键字段存在歧义时才暂停请求确认。
9. 用户确认或不存在关键歧义后再开始解读。

不得根据盘轮位置补写看不清的分钟数。低置信度数据不得用于精确相位、宫头、返照角度或生时校正。图中没有显示的字段应记入 `unreadable_fields`，不能凭经验补齐。

## 结构化格式

```json
{
  "schema_version": "1.0",
  "chart_type": "natal",
  "source_images": [
    {"name": "chart-positions.png", "quality": "clear"}
  ],
  "metadata": {
    "date": "2001-01-01",
    "time": "12:00",
    "timezone": "+08:00",
    "place": "城市，国家",
    "house_system": "Placidus",
    "zodiac": "tropical"
  },
  "points": [
    {
      "name": "Sun",
      "sign": "Capricorn",
      "degree": 10,
      "minute": 30,
      "longitude": 280.5,
      "house": 9,
      "retrograde": false,
      "confidence": "high",
      "source_image": "chart-positions.png"
    }
  ],
  "aspects": [
    {
      "left": "Sun",
      "aspect": "trine",
      "right": "Moon",
      "orb": 1.2,
      "phase": "applying",
      "confidence": "high",
      "source_image": "chart-aspects.png"
    }
  ],
  "unreadable_fields": [],
  "reviewer_notes": []
}
```

`chart_type` 支持 `natal`、`solar_return`、`lunar_return`、`transit` 和 `synastry`。`confidence` 使用 `high`、`medium` 或 `low`。相位 `phase` 可以是 `applying`、`separating` 或 `unknown`。

## 完整度标准

- 本命完整分析：日月、上升、天顶、主要行星、十二宫宫头和主要相位均清楚。
- 不含宫位的低精度分析：星体度数与主要相位清楚，但出生时间、四轴或宫头缺失。
- 返照或行运分析：盘型、精确时刻、地点/时区、主要行星、四轴、宫位和主要相位清楚。
- 生时校正：截图只能作为候选盘证据，还必须结合出生时间范围和有日期的人生事件。

若数据不足，明确哪些章节仍可完成，哪些章节必须降级或等待补图。
