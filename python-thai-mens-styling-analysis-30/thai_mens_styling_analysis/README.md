# thai_mens_styling_analysis

泰国男士造型产品市场分析项目。当前版本保留 `import_csv` 模式，不做真实爬虫；你只需要准备 CSV，程序会完成数据校验、清洗、竞品分析、单链接月度拆解、头部短视频内容框架拆解、达人结构拆解，并输出 Excel、Markdown 和 PNG 趋势图。

## 1. 需要准备哪几张 CSV

请把以下 4 张 CSV 放在：

```text
data/sample/
```

必需文件：

- `products_raw.csv`
- `focus_link_monthly.csv`
- `top_videos.csv`
- `creators.csv`

如果文件不存在，运行主程序时会自动生成空模板，并在 `data/output/data_quality_report.xlsx` 中提示你补充数据。

## 2. products_raw.csv 字段说明

用于竞品货盘、规格、价格段、销售代理横向对比。

必填字段：

| 字段 | 填写说明 |
|---|---|
| 平台 | TikTok Shop、Shopee、Lazada 等 |
| 品牌 | 商品品牌 |
| 店铺名 | 商品所在店铺 |
| 商品名称 | 商品标题 |
| 商品链接 | http/https 商品 URL |
| 类目 | 例如 男士造型 |
| 子类目 | 例如 发泥、发蜡、发胶 |
| 规格 | 例如 80g 单瓶、2件套 |
| 容量_g | 数字，容量克数 |
| 件数 | 数字，组合内件数 |
| 原价_泰铢 | 数字 |
| 促销价_泰铢 | 数字 |
| 成交均价_泰铢 | 数字 |
| 销量 | 数字 |
| 销售额_泰铢 | 数字；如为空或 0，会用 成交均价 × 销量 估算 |
| 销售额_人民币 | 数字；如为空或 0，会按 `config.yaml` 汇率换算 |
| 评论数 | 数字 |
| 评分 | 数字 |
| 库存 | 数字 |
| 核心卖点 | 商品主卖点 |
| 价格段 | 可填低价、大众价、高端价等；为空时按成交价估算 |
| 销售代理 | 官方店、达人分销、经销商等 |
| 采集日期 | 例如 2026-05-20 |

## 3. focus_link_monthly.csv 字段说明

用于“直接竞品单链接深度拆解”。这里不是品牌整体拆解，而是围绕一个商品链接按月分析。

必填字段：

| 字段 | 填写说明 |
|---|---|
| 竞品名称 | 内部识别名称 |
| 品牌 | 例如 Akuma |
| 平台 | TikTok Shop、Shopee 等 |
| 商品链接 | http/https 商品 URL |
| 商品名称 | 商品标题 |
| 上线时间 | 建议 YYYY-MM |
| 月份 | 必须 YYYY-MM，例如 2024-01 |
| 销售额_泰铢 | 数字；如为空或 0，会用 成交均价 × 销量 估算 |
| 销售额_人民币 | 数字；如为空或 0，会按汇率换算 |
| 销量 | 数字 |
| 成交均价_泰铢 | 数字 |
| 日均销量 | 数字；如为空或 0，会按 销量 / 30 估算 |
| 日均销售额_泰铢 | 数字；如为空或 0，会按 销售额 / 30 估算 |
| 短视频月度发布数量 | 数字 |
| 直播月度场次 | 数字 |

可在 `config.yaml` 中指定聚焦商品：

```yaml
focus_competitor:
  brand: Akuma
  product_link: ""
  product_name: ""
```

优先级：`product_link` > `product_name` > `brand`。

## 4. top_videos.csv 字段说明

用于“头部短视频内容框架拆解”。程序会按总曝光、总销量排序，只取前 30 条。

必填字段：

| 字段 | 填写说明 |
|---|---|
| 排名 | 数字 |
| 视频链接 | http/https 视频 URL |
| 视频封面 | http/https 图片 URL，Excel 中先保留链接 |
| 视频时长 | 例如 34s |
| 达人昵称 | 达人展示名 |
| 达人id | 达人账号 ID |
| 总销量 | 数字 |
| 总曝光 | 数字 |
| 总互动 | 数字 |
| 点赞数 | 数字 |
| 评论数 | 数字 |
| 分享数 | 数字 |
| 内容框架分类 | 例如 效果对比-理发师造型教程 |
| 开头3秒钩子 | 视频开头话术或视觉钩子 |
| 中段展示形式 | 教程、测评、前后对比、小窗口质地等 |
| 收尾号召 | 购买、评论、收藏、进直播间等 |
| 代表性原因 | 为什么此案例值得参考 |
| 备注 | 其他补充 |

## 5. creators.csv 字段说明

用于“达人结构拆解”。

必填字段：

| 字段 | 填写说明 |
|---|---|
| 达人昵称 | 达人展示名 |
| 达人id | 达人账号 ID |
| 粉丝量 | 数字 |
| 人像照片 | http/https 图片 URL，Excel 中先保留链接 |
| akuma销售额 | 数字，泰铢口径 |
| 人民币 | 数字；如为空或 0，会按汇率换算 |
| 发布条数 | 数字 |
| 达人性别 | 男、女、未知等 |
| 人设定位 | 理发师、校园生活、测评达人等 |
| 粉丝男性占比 | 例如 78% |
| 粉丝核心年龄 | 例如 18-30 |
| 内容类型 | 教程、测评、种草、直播等 |
| 备注 | 其他补充 |

达人分层逻辑：

- KOC：1k-10k
- Micro KOL：10k-100k
- Mid KOL：100k-500k
- Top KOL：500k+

## 6. 如何运行

```bash
cd thai_mens_styling_analysis
source .venv/bin/activate
python -m src.main --config config.yaml
```

如果未使用虚拟环境，也可以：

```bash
python3 -m src.main --config config.yaml
```

## 7. 输出文件在哪里

运行后输出到：

```text
data/output/
├── final_analysis.xlsx
├── final_report.md
├── data_quality_report.xlsx
└── charts/
    ├── sales_cny_trend.png
    ├── units_trend.png
    ├── avg_price_trend.png
    ├── video_supply_trend.png
    └── live_supply_trend.png
```

## 8. 如果报错或数据不完整

优先查看：

```text
data/output/data_quality_report.xlsx
```

数据质量检查会提示：

- 必填文件是否缺失
- 必填字段是否缺失
- 月份是否为 `YYYY-MM`
- 销售额、销量、价格、粉丝量、发布条数是否为数字
- 商品链接、视频链接、封面、人像照片是否为 URL
- `config.yaml` 中是否存在汇率 `exchange_rate.thb_to_cny`

如果存在“字段缺失”或“配置缺失”，主程序会先停止，等你修正 CSV 或配置后再生成最终报告。
