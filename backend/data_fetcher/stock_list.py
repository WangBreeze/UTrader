"""A股股票列表数据

包含常用股票的代码、名称和板块信息
"""

# 股票数据字典
# 格式: {代码: {name: 名称, sector: 板块, market: 市场}}
STOCK_LIST = {
    # 银行板块
    "000001": {"name": "平安银行", "sector": "银行", "market": "深圳"},
    "601398": {"name": "工商银行", "sector": "银行", "market": "上海"},
    "601939": {"name": "建设银行", "sector": "银行", "market": "上海"},
    "601288": {"name": "农业银行", "sector": "银行", "market": "上海"},
    "601988": {"name": "中国银行", "sector": "银行", "market": "上海"},
    "600036": {"name": "招商银行", "sector": "银行", "market": "上海"},
    "601166": {"name": "兴业银行", "sector": "银行", "market": "上海"},
    "600016": {"name": "民生银行", "sector": "银行", "market": "上海"},
    "601328": {"name": "交通银行", "sector": "银行", "market": "上海"},
    "002142": {"name": "宁波银行", "sector": "银行", "market": "深圳"},
    
    # 白酒板块
    "600519": {"name": "贵州茅台", "sector": "白酒", "market": "上海"},
    "000858": {"name": "五粮液", "sector": "白酒", "market": "深圳"},
    "000568": {"name": "泸州老窖", "sector": "白酒", "market": "深圳"},
    "002304": {"name": "洋河股份", "sector": "白酒", "market": "深圳"},
    "600809": {"name": "山西汾酒", "sector": "白酒", "market": "上海"},
    "000596": {"name": "古井贡酒", "sector": "白酒", "market": "深圳"},
    "603369": {"name": "今世缘", "sector": "白酒", "market": "上海"},
    "600779": {"name": "水井坊", "sector": "白酒", "market": "上海"},
    "000799": {"name": "酒鬼酒", "sector": "白酒", "market": "深圳"},
    
    # 新能源
    "300750": {"name": "宁德时代", "sector": "新能源", "market": "深圳"},
    "002594": {"name": "比亚迪", "sector": "新能源", "market": "深圳"},
    "601012": {"name": "隆基绿能", "sector": "新能源", "market": "上海"},
    "002459": {"name": "晶澳科技", "sector": "新能源", "market": "深圳"},
    "300274": {"name": "阳光电源", "sector": "新能源", "market": "深圳"},
    "002129": {"name": "中环股份", "sector": "新能源", "market": "深圳"},
    "600438": {"name": "通威股份", "sector": "新能源", "market": "上海"},
    
    # 半导体
    "688981": {"name": "中芯国际", "sector": "半导体", "market": "上海"},
    "002371": {"name": "北方华创", "sector": "半导体", "market": "深圳"},
    "603501": {"name": "韦尔股份", "sector": "半导体", "market": "上海"},
    "688008": {"name": "澜起科技", "sector": "半导体", "market": "上海"},
    "002049": {"name": "紫光国微", "sector": "半导体", "market": "深圳"},
    "300782": {"name": "卓胜微", "sector": "半导体", "market": "深圳"},
    
    # 医药
    "600276": {"name": "恒瑞医药", "sector": "医药", "market": "上海"},
    "300760": {"name": "迈瑞医疗", "sector": "医药", "market": "深圳"},
    "000538": {"name": "云南白药", "sector": "医药", "market": "深圳"},
    "600196": {"name": "复星医药", "sector": "医药", "market": "上海"},
    "002007": {"name": "华兰生物", "sector": "医药", "market": "深圳"},
    "300015": {"name": "爱尔眼科", "sector": "医药", "market": "深圳"},
    "603259": {"name": "药明康德", "sector": "医药", "market": "上海"},
    
    # 消费
    "000333": {"name": "美的集团", "sector": "家电", "market": "深圳"},
    "000651": {"name": "格力电器", "sector": "家电", "market": "深圳"},
    "002032": {"name": "苏泊尔", "sector": "家电", "market": "深圳"},
    "600690": {"name": "海尔智家", "sector": "家电", "market": "上海"},
    
    # 保险
    "601318": {"name": "中国平安", "sector": "保险", "market": "上海"},
    "601628": {"name": "中国人寿", "sector": "保险", "market": "上海"},
    "601601": {"name": "中国太保", "sector": "保险", "market": "上海"},
    
    # 券商
    "600030": {"name": "中信证券", "sector": "券商", "market": "上海"},
    "601211": {"name": "国泰君安", "sector": "券商", "market": "上海"},
    "600837": {"name": "海通证券", "sector": "券商", "market": "上海"},
    "000776": {"name": "广发证券", "sector": "券商", "market": "深圳"},
    
    # 房地产
    "001979": {"name": "招商蛇口", "sector": "房地产", "market": "深圳"},
    "600048": {"name": "保利发展", "sector": "房地产", "market": "上海"},
    "000002": {"name": "万科A", "sector": "房地产", "market": "深圳"},
    
    # 科技
    "002230": {"name": "科大讯飞", "sector": "科技", "market": "深圳"},
    "300059": {"name": "东方财富", "sector": "科技", "market": "深圳"},
    "002415": {"name": "海康威视", "sector": "科技", "market": "深圳"},
    "000725": {"name": "京东方A", "sector": "科技", "market": "深圳"},
    
    # 钢铁
    "600019": {"name": "宝钢股份", "sector": "钢铁", "market": "上海"},
    "000898": {"name": "鞍钢股份", "sector": "钢铁", "market": "深圳"},
    
    # 石油石化
    "600028": {"name": "中国石化", "sector": "石油石化", "market": "上海"},
    "601857": {"name": "中国石油", "sector": "石油石化", "market": "上海"},
    
    # 电力
    "600900": {"name": "长江电力", "sector": "电力", "market": "上海"},
    "601985": {"name": "中国核电", "sector": "电力", "market": "上海"},
    
    # 汽车
    "600104": {"name": "上汽集团", "sector": "汽车", "market": "上海"},
    "000625": {"name": "长安汽车", "sector": "汽车", "market": "深圳"},
    "601238": {"name": "广汽集团", "sector": "汽车", "market": "上海"},
    
    # 黄金
    "600916": {"name": "中国黄金", "sector": "黄金", "market": "上海"},
    "600547": {"name": "山东黄金", "sector": "黄金", "market": "上海"},
    "601899": {"name": "紫金矿业", "sector": "黄金", "market": "上海"},
    "002155": {"name": "湖南黄金", "sector": "黄金", "market": "深圳"},
    "002237": {"name": "恒邦股份", "sector": "黄金", "market": "深圳"},
    
    # 半导体
    "688981": {"name": "中芯国际", "sector": "半导体", "market": "科创板"},
    "002371": {"name": "北方华创", "sector": "半导体", "market": "深圳"},
    "603501": {"name": "韦尔股份", "sector": "半导体", "market": "上海"},
    
    # 新能源
    "300750": {"name": "宁德时代", "sector": "新能源", "market": "创业板"},
    "601012": {"name": "隆基绿能", "sector": "新能源", "market": "上海"},
    "002459": {"name": "晶澳科技", "sector": "新能源", "market": "深圳"},
    
    # 医药
    "600276": {"name": "恒瑞医药", "sector": "医药", "market": "上海"},
    "000538": {"name": "云南白药", "sector": "医药", "market": "深圳"},
    "300015": {"name": "爱尔眼科", "sector": "医药", "market": "创业板"},
    
    # 食品饮料
    "000895": {"name": "双汇发展", "sector": "食品饮料", "market": "深圳"},
    "603288": {"name": "海天味业", "sector": "食品饮料", "market": "上海"},
    
    # 家电
    "000333": {"name": "美的集团", "sector": "家电", "market": "深圳"},
    "000651": {"name": "格力电器", "sector": "家电", "market": "深圳"},
    
    # 房地产
    "000002": {"name": "万科A", "sector": "房地产", "market": "深圳"},
    "600048": {"name": "保利发展", "sector": "房地产", "market": "上海"},
    
    # 钢铁
    "600019": {"name": "宝钢股份", "sector": "钢铁", "market": "上海"},
    "000709": {"name": "河钢股份", "sector": "钢铁", "market": "深圳"},
    
    # 煤炭
    "601088": {"name": "中国神华", "sector": "煤炭", "market": "上海"},
    "600188": {"name": "兖矿能源", "sector": "煤炭", "market": "上海"},
    
    # 通信
    "600050": {"name": "中国联通", "sector": "通信", "market": "上海"},
    "000063": {"name": "中兴通讯", "sector": "通信", "market": "深圳"},
    
    # 航空航天
    "600893": {"name": "航发动力", "sector": "航空航天", "market": "上海"},
    "600760": {"name": "中航沈飞", "sector": "航空航天", "market": "上海"},
}


def get_stock_info(code: str) -> dict:
    """获取股票信息"""
    return STOCK_LIST.get(code, {"name": code, "sector": "未知", "market": "未知"})


def get_stock_name(code: str) -> str:
    """获取股票名称"""
    return STOCK_LIST.get(code, {}).get("name", code)


def get_sector_stocks(sector: str) -> list:
    """获取板块下的所有股票"""
    return [code for code, info in STOCK_LIST.items() if info["sector"] == sector]


def get_all_sectors() -> list:
    """获取所有板块"""
    return sorted(set(info["sector"] for info in STOCK_LIST.values()))


def search_stocks(keyword: str) -> list:
    """搜索股票（按代码或名称）"""
    results = []
    keyword = keyword.upper()
    for code, info in STOCK_LIST.items():
        if keyword in code or keyword in info["name"].upper():
            results.append({
                "code": code,
                "name": info["name"],
                "sector": info["sector"],
                "market": info["market"]
            })
    return results


def get_stock_options() -> list:
    """获取股票选项列表（用于下拉框）"""
    options = []
    for code, info in STOCK_LIST.items():
        options.append({
            "label": f"{code} {info['name']} ({info['sector']})",
            "value": code
        })
    return options


def get_sector_options() -> list:
    """获取板块选项列表"""
    sectors = get_all_sectors()
    return [{"label": sector, "value": sector} for sector in sectors]


if __name__ == "__main__":
    # 测试
    print("=== 股票列表测试 ===")
    print(f"共 {len(STOCK_LIST)} 只股票")
    
    print("\n=== 搜索 '银行' ===")
    results = search_stocks("银行")
    for r in results:
        print(f"{r['code']} {r['name']} - {r['sector']}")
    
    print("\n=== 所有板块 ===")
    sectors = get_all_sectors()
    print(sectors)
    
    print("\n=== 白酒板块股票 ===")
    stocks = get_sector_stocks("白酒")
    for code in stocks:
        print(f"{code} {STOCK_LIST[code]['name']}")
