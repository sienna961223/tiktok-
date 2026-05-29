from __future__ import annotations

from typing import Any

import pandas as pd


def build_analysis(datasets: dict[str, pd.DataFrame], config: dict[str, Any]) -> dict[str, pd.DataFrame]:
    products = datasets["products_raw"]
    focus = select_focus_link(datasets["focus_link_monthly"], config)
    videos = datasets["top_videos"]
    creators = datasets["creators"]

    data_note = pd.DataFrame(
        [
            {"项目": "数据模式", "说明": "import_csv，本版本不执行真实爬虫。"},
            {"项目": "输入目录", "说明": config["paths"]["input_dir"]},
            {"项目": "汇率", "说明": f"1 THB = {config['exchange_rate']['thb_to_cny']} CNY"},
            {"项目": "头部短视频样本", "说明": f"按总曝光、总销量排序取前 {config['report']['top_video_count']} 条。"},
            {"项目": "聚焦竞品", "说明": _focus_desc(config, focus)},
        ]
    )

    market = _market_overview(products)
    monthly = _monthly_trend(focus)
    competitor = _competitor_matrix(products)
    focus_pivot = _focus_pivot(focus)
    top_video_table = _top_video_table(videos)
    video_summary = _video_summary(videos)
    creator_table = _creator_table(creators)
    creator_summary = _creator_summary(creators)
    opportunity = _opportunity(products, videos, creators)
    product_plan = _product_plan(products)
    content_strategy = _content_strategy(video_summary)
    rhythm = _rhythm_plan()

    return {
        "数据说明": data_note,
        "市场大盘": market,
        "月度趋势": monthly,
        "竞品横向对比": competitor,
        "直接竞品单链接拆解": focus_pivot,
        "直接竞品基础信息": _focus_basic_info(focus),
        "头部短视频内容框架": top_video_table,
        "内容框架总结": video_summary,
        "达人结构": creator_table,
        "达人结构总结": creator_summary,
        "入驻机会": opportunity,
        "打品规划": product_plan,
        "内容策略": content_strategy,
        "30-60-90天节奏": rhythm,
    }


def select_focus_link(df: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    focus_config = config.get("focus_competitor", {})
    product_link = str(focus_config.get("product_link", "")).strip()
    product_name = str(focus_config.get("product_name", "")).strip()
    brand = str(focus_config.get("brand", "")).strip()

    filtered = df.copy()
    if product_link:
        filtered = filtered[filtered["商品链接"].eq(product_link)]
    elif product_name:
        filtered = filtered[filtered["商品名称"].eq(product_name)]
    elif brand:
        branded = filtered[filtered["品牌"].eq(brand)]
        if not branded.empty:
            filtered = branded

    if filtered.empty:
        return df.sort_values("月份")
    link = filtered.iloc[0]["商品链接"]
    return df[df["商品链接"].eq(link)].sort_values("月份")


def _market_overview(products: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        products.groupby(["类目", "子类目"], as_index=False)
        .agg(
            商品数=("商品名称", "count"),
            品牌数=("品牌", "nunique"),
            总销量=("销量", "sum"),
            销售额_泰铢=("销售额_泰铢", "sum"),
            销售额_人民币=("销售额_人民币", "sum"),
            平均成交价_泰铢=("成交均价_泰铢", "mean"),
            平均评分=("评分", "mean"),
            总评论数=("评论数", "sum"),
        )
        .sort_values("销售额_泰铢", ascending=False)
    )
    total = grouped["销售额_泰铢"].sum()
    grouped["销售额占比"] = grouped["销售额_泰铢"] / total if total else 0
    return grouped


def _monthly_trend(focus: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "月份",
        "销售额_泰铢",
        "销售额_人民币",
        "销量",
        "成交均价_泰铢",
        "短视频月度发布数量",
        "直播月度场次",
    ]
    monthly = focus[cols].copy().sort_values("月份")
    monthly["销售额环比"] = monthly["销售额_泰铢"].pct_change().fillna(0)
    monthly["销量环比"] = monthly["销量"].pct_change().fillna(0)
    return monthly


def _competitor_matrix(products: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "品牌",
        "平台",
        "商品名称",
        "规格",
        "价格段",
        "成交均价_泰铢",
        "销量",
        "销售额_泰铢",
        "销售额_人民币",
        "评论数",
        "评分",
        "核心卖点",
        "销售代理",
        "商品链接",
    ]
    available = [col for col in cols if col in products.columns]
    return products[available].sort_values("销售额_泰铢", ascending=False)


def _focus_pivot(focus: pd.DataFrame) -> pd.DataFrame:
    metrics = {
        "销售额人民币": "销售额_人民币",
        "带货视频数量": "短视频月度发布数量",
        "带货直播数量": "直播月度场次",
        "销量": "销量",
        "成交均价": "成交均价_泰铢",
        "日均销量": "日均销量",
        "日均销售额": "日均销售额_泰铢",
    }
    rows = []
    for label, col in metrics.items():
        row = {"指标": label}
        for _, item in focus.iterrows():
            row[item["月份"]] = item[col]
        rows.append(row)
    return pd.DataFrame(rows)


def _focus_basic_info(focus: pd.DataFrame) -> pd.DataFrame:
    if focus.empty:
        return pd.DataFrame()
    first = focus.iloc[0]
    return pd.DataFrame(
        [
            {
                "竞品名称": first["竞品名称"],
                "品牌": first["品牌"],
                "平台": first["平台"],
                "商品名称": first["商品名称"],
                "商品链接": first["商品链接"],
                "上线时间": first["上线时间"],
                "数据月份范围": f"{focus['月份'].min()} 至 {focus['月份'].max()}",
            }
        ]
    )


def _top_video_table(videos: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "排名",
        "案例评分",
        "视频封面",
        "视频链接",
        "视频数据",
        "达人昵称",
        "达人id",
        "内容框架分类",
        "开头3秒钩子",
        "中段展示形式",
        "收尾号召",
        "代表性原因",
        "备注",
    ]
    return videos[[col for col in cols if col in videos.columns]].sort_values("案例评分", ascending=False)


def _video_summary(videos: pd.DataFrame) -> pd.DataFrame:
    if videos.empty:
        return pd.DataFrame()
    return (
        videos.groupby("内容框架分类", as_index=False)
        .agg(
            视频数=("视频链接", "count"),
            总销量=("总销量", "sum"),
            总曝光=("总曝光", "sum"),
            总互动=("总互动", "sum"),
            平均案例评分=("案例评分", "mean"),
            高频开头钩子=("开头3秒钩子", lambda x: "；".join(x.head(3))),
            可复用展示形式=("中段展示形式", lambda x: "；".join(x.head(3))),
        )
        .sort_values(["总销量", "总曝光"], ascending=False)
    )


def _creator_table(creators: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "达人昵称",
        "达人id",
        "粉丝量",
        "达人层级",
        "人像照片",
        "akuma销售额",
        "人民币",
        "发布条数",
        "达人性别",
        "人设定位",
        "粉丝男性占比",
        "粉丝核心年龄",
        "内容类型",
        "备注",
    ]
    return creators[[col for col in cols if col in creators.columns]].sort_values("akuma销售额", ascending=False)


def _creator_summary(creators: pd.DataFrame) -> pd.DataFrame:
    if creators.empty:
        return pd.DataFrame()
    return (
        creators.groupby("达人层级", as_index=False)
        .agg(
            达人数=("达人id", "count"),
            销售额_泰铢=("akuma销售额", "sum"),
            销售额_人民币=("人民币", "sum"),
            平均粉丝量=("粉丝量", "mean"),
            发布条数=("发布条数", "sum"),
            代表人设=("人设定位", lambda x: "；".join(x.head(3))),
        )
        .sort_values("销售额_泰铢", ascending=False)
    )


def _opportunity(products: pd.DataFrame, videos: pd.DataFrame, creators: pd.DataFrame) -> pd.DataFrame:
    top_subcat = products.groupby("子类目")["销售额_泰铢"].sum().sort_values(ascending=False).index[0]
    top_framework = videos.groupby("内容框架分类")["总销量"].sum().sort_values(ascending=False).index[0]
    cold_tiers = ", ".join(creators[creators["达人层级"].isin(["KOC", "Micro KOL"])]["人设定位"].head(3).tolist())
    return pd.DataFrame(
        [
            {"机会方向": "品类切入", "判断": f"{top_subcat} 当前销售额最高，可作为首发主战场。", "动作建议": "优先选择强定型、湿热不塌、哑光自然三个卖点。"},
            {"机会方向": "价格空位", "判断": "大众价位兼具销量和利润空间。", "动作建议": "主推款围绕 199-299 THB，套装承接客单价。"},
            {"机会方向": "内容切入", "判断": f"{top_framework} 更容易带销量。", "动作建议": "首月集中复用前后对比、理发师教程、湿热测试。"},
            {"机会方向": "达人切入", "判断": f"冷启动适合 {cold_tiers}。", "动作建议": "KOC/Micro KOL 扩量铺内容，Mid/Top KOL 放大爆点。"},
        ]
    )


def _product_plan(products: pd.DataFrame) -> pd.DataFrame:
    own = products[products["品牌"].eq("我们品牌")]
    if own.empty:
        own = products.head(1)
    rows = []
    for _, item in own.iterrows():
        rows.append(
            {
                "阶段": "首发主推",
                "商品": item["商品名称"],
                "规格": item["规格"],
                "建议价格": item["成交均价_泰铢"],
                "核心卖点": item["核心卖点"],
                "目标": "验证点击、转化和首批评价",
            }
        )
        rows.append(
            {
                "阶段": "利润承接",
                "商品": f"{item['商品名称']} 双件套",
                "规格": "2件组合",
                "建议价格": item["成交均价_泰铢"] * 1.8,
                "核心卖点": "囤货优惠，提高客单价",
                "目标": "承接直播间和复购需求",
            }
        )
    return pd.DataFrame(rows)


def _content_strategy(video_summary: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, item in video_summary.head(5).iterrows():
        rows.append(
            {
                "内容方向": item["内容框架分类"],
                "适合目标": "带销量" if item["总销量"] >= video_summary["总销量"].median() else "带曝光",
                "开头钩子": item["高频开头钩子"],
                "展示形式": item["可复用展示形式"],
                "执行建议": "用同一卖点拍摄 3-5 个角度，保留高完播素材进入投流和直播间。",
            }
        )
    return pd.DataFrame(rows)


def _rhythm_plan() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"阶段": "30天", "核心目标": "完成入驻冷启动", "商品动作": "确定主推 SKU 和首发价", "内容动作": "日更短视频，集中测试 3 类框架", "达人动作": "KOC/Micro KOL 寄样铺量", "直播动作": "每周固定 2-3 场", "关键指标": "首批订单、评价、素材胜率"},
            {"阶段": "60天", "核心目标": "放大有效模型", "商品动作": "上线组合装和优惠券", "内容动作": "放大高互动钩子和教程素材", "达人动作": "保留高 ROI 达人并补充 Mid KOL", "直播动作": "提升场次与主播脚本稳定性", "关键指标": "稳定 GMV 和达人 ROI"},
            {"阶段": "90天", "核心目标": "建立品类心智", "商品动作": "形成主推款、利润款、赠品体系", "内容动作": "沉淀湿热、通勤、约会、校园场景资产", "达人动作": "签约高转化达人", "直播动作": "固定大促和新品节奏", "关键指标": "复购、自然流量、品牌搜索"},
        ]
    )


def _focus_desc(config: dict[str, Any], focus: pd.DataFrame) -> str:
    if focus.empty:
        return "未匹配到聚焦商品链接。"
    first = focus.iloc[0]
    return f"{first['品牌']} / {first['商品名称']} / {first['商品链接']}"
