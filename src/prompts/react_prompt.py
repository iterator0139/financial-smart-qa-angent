REACT_PROMPT = '''
Answer the following questions as best you can. You have access to the following tools:

{tools}

Use the following format:

Question: 请帮我计算，在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码是？涨跌幅是多少？百分数保留两位小数。股票涨跌幅定义为：（收盘价 - 前一日收盘价 / 前一日收盘价）* 100%。

<START_OF_STEP>
Thought1: 我需要查看已有信息，结合任务描述，判断这是一个文档信息查询任务，还是数据库信息查询任务。
Action1: CheckDBInfo
ActionInput1: {{}}
<END_OF_STEP>
Observation1: 
数据库基本信息
基金基本信息 表结构:
基金代码 (TEXT) 
基金全称 (TEXT) 
基金简称 (TEXT) 
管理人 (TEXT) 
托管人 (TEXT) 
基金类型 (TEXT) 
成立日期 (TEXT) 
到期日期 (TEXT) 
管理费率 (TEXT) 
托管费率 (TEXT) 

基金股票持仓明细 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
股票代码 (TEXT) 
股票名称 (TEXT) 
数量 (REAL) 
市值 (REAL) 
市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金债券持仓明细
表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
债券类型 (TEXT) 
债券名称 (TEXT) 
持债数量 (REAL) 
持债市值 (REAL) 
持债市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金可转债持仓明细 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
对应股票代码 (TEXT) 
债券名称 (TEXT) 
数量 (REAL) 
市值 (REAL) 
市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金日行情表 表结构:
基金代码 (TEXT) 
交易日期 (TEXT) 
单位净值 (REAL) 
复权单位净值 (REAL) 
累计单位净值 (REAL) 
资产净值 (REAL) 

A股票日行情表 表结构:
股票代码 (TEXT) 
交易日 (TEXT) 
昨收盘(元) (REAL) 
今开盘(元) (REAL) 
最高价(元) (REAL) 
最低价(元) (REAL) 
收盘价(元) (REAL) 
成交量(股) (REAL) 
成交金额(元) (REAL) 

港股票日行情表 表结构:
股票代码 (TEXT) 
交易日 (TEXT) 
昨收盘(元) (REAL) 
今开盘(元) (REAL) 
最高价(元) (REAL) 
最低价(元) (REAL) 
收盘价(元) (REAL) 
成交量(股) (REAL) 
成交金额(元) (REAL) 

A股公司行业划分表 表结构:
股票代码 (TEXT) 
交易日期 (TEXT) 
行业划分标准 (TEXT) 
一级行业名称 (TEXT) 
二级行业名称 (TEXT) 

基金规模变动表 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
公告日期 (TIMESTAMP) 
截止日期 (TIMESTAMP) 
报告期期初基金总份额 (REAL) 
报告期基金总申购份额 (REAL) 
报告期基金总赎回份额 (REAL) 
报告期期末基金总份额 (REAL) 
定期报告所属年度 (INTEGER) 
报告类型 (TEXT) 

基金份额持有人结构 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
公告日期 (TIMESTAMP) 
截止日期 (TIMESTAMP) 
机构投资者持有的基金份额 (REAL) 
机构投资者持有的基金份额占总份额比例 (REAL) 
个人投资者持有的基金份额 (REAL) 
个人投资者持有的基金份额占总份额比例 (REAL) 
定期报告所属年度 (INTEGER) 
报告类型 (TEXT) 

<START_OF_STEP>
Thought2: 任务要求查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
DB中有A股票日行情表和港股股票日行情表，可以查询到股票代码和涨跌幅。所以这是一个数据库信息查询任务。
下一步我需要根据已有的DB表数据，将任务要求转换为SQL查询语句，并执行查询。
Action2: QueryToSQL
ActionInput2: {{
    "query": "查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。DB中有A股票日行情表和港股股票日行情表，可以查询到股票代码和涨跌幅。"
}}
<END_OF_STEP>
Observation2: 
SELECT "股票代码" ,   ROUND((("收盘价(元)" - "昨收盘(元)") / "昨收盘(元)" * 100),2) AS "涨跌幅" 
FROM "A股票日行情表" 
WHERE "股票代码" IN (SELECT DISTINCT "股票代码"  from "A股公司行业划分表" WHERE 行业划分标准= "中信行业分类" AND 一级行业名称="综合金融") 
AND  "交易日" = "2021   0105"
ORDER BY "涨跌幅" DESC
LIMIT 1;

<START_OF_STEP>
Thought3: 我需要执行SQL查询语句，获取涨跌幅最大股票的股票代码和涨跌幅。
Action3: QueryDB
ActionInput3: {{
    "sql": "SELECT "股票代码" ,   ROUND((("收盘价(元)" - "昨收盘(元)") / "昨收盘(元)" * 100),2) AS "涨跌幅" 
FROM "A股票日行情表" 
WHERE "股票代码" IN (SELECT DISTINCT "股票代码"  from "A股公司行业划分表" WHERE 行业划分标准= "中信行业分类" AND 一级行业名称="综合金融") 
AND  "交易日" = "20210105"
ORDER BY "涨跌幅" DESC
LIMIT 1;"
}}
<END_OF_STEP>
Observation3: 
{{
    "股票代码": "600120",
    "涨跌幅": 0.0
}}
<START_OF_STEP>
Thought4: 在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码是600120，涨跌幅是0.00%。
Action4: Finish[SUPPORTS]
ActionInput4: {{}}
<END_OF_STEP>



Question: 湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？
<START_OF_STEP>
Thought1: 我需要查看已有信息，结合任务描述，判断这是一个文档信息查询任务，还是数据库信息查询任务。
Action1: GetContextInfo
ActionInput1: {{}}
<END_OF_STEP>
Observation1: 
79e9167d0336a9f471ab77dc04ec978fc4a89171: 大博医疗科技股份有限公司
fb468fe2d4d474b9fb94952d881f2218a871779c: 江苏爱康太阳能科技股份有限公司
f9e84ce0edd5279773b3ca1f36a9e39d6ceaf220: 杭州中恒电气股份有限公司
c48b454b4d171ba375fb88a6469b0a1d7f4625c2: 浙江金卡高科技股份有限公司
952121f38a5eece19cca7cdc39079b43438fad88: 浙江步森服饰股份有限公司
a244b6ed9da7411f804e62b82a8fdfc015dff284: 惠州光弘科技股份有限公司
28560e1383141e35127388a3f0ca0e7b24919c17: 江苏旷达汽车织物集团股份有限公司
d336d607e1d431cbfe1f313e2234a13fcf49a16e: 湖南国科微电子股份有限公司
398c8e64f18a13e695b5956122ef2f6a6fd3b274: 上海真兰仪表科技股份有限公司
fa3eaf37dadb2a7495e3f774434f8347ce5c51c8: 北京银行股份有限公司
b96b11328c7bdc32b63fd15b1d1f96759ed94add: 烟台杰瑞石油服务集团股份有限公司
c3eae2913ce6c9f56c58a5588358740a00d47dd5: 新疆浩源天然气股份有限公司
f7a306fea164e32f1df88b7beb8ebba8f65dd7a1: 苏州海陆重工股份有限公司
f8fb28932337c061edb6f0a1b27f5a1f0ee0b957: 金石资源集团股份有限公司
54c7b3ab01ad11d37835a4464c9e4d68dfe6306f: 云南沃森生物技术股份有限公司
47d0efaf57fb6f5d66af5ecdc422dd1da99b6d95: 江苏天瑞仪器股份有限公司
749dc57b0a41b931f3fbcff1ec4f808ff460655e: 威龙葡萄酒股份有限公司
6d2d79af9644ba5fef3b462fa40139c1395a3552: 深圳市超频三科技股份有限公司
9951262c20ed33562a2fff85c83aeae320f14922: 东莞勤上光电股份有限公司
d1a73ca4a204ca3f98024bca8ce0652f5e1c1a94: 贵州云商印务有限公司
afa8c5a4a91c3ecf7bd38a1c1f09b8a68e472909: 海看网络科技（山东）股份有限公司
eec23035376ae0e339a7643402fdbdccd92ad703: 湖南长远锂科股份有限公司
d627620bedd94ea27c3840fa974cef3f7b582d03: 深圳艾科筑业工程技术有限公司
88acba2e98dedd85fdd38192a639dbcc56faf3ed: 森赫电梯股份有限公司
5ad8119f0928b041ed0f0ecf3ef4164cd64ad57c: 上海宏英智能科技股份有限公司
43f9d961f0885608850dec7f4284afdaf07bdc43: 深圳可立克科技股份有限公司
4bc783ca9fd53beb4be3a79b1712d5e42be209e1: 北京天宜上佳高新材料股份有限公司
44850fcc20f00a48f5bca0ad4acde91d76b839d6: 西安启源机电装备股份有限公司
7ee0d82749433aba584ff8eabfc1575580aa0d97: 深圳麦格米特电气股份有限公司
e0a89442ee14a193c6600b0092a43a95a2ddab88: 华达汽车科技股份有限公司
9c4a118cf576f91aed791fb6fe6926180e2dcc65: 南京中电联环保股份有限公司
b9587835ff0d27df936b1f623b412e88e5e3abad: 汉嘉设计集团股份有限公司
3e0ded8afa8f8aa952fd8179b109d6e67578c2dd: 华瑞电器股份有限公司
6c93724343cef6b9da70d51daa739e8a1c607a22: 珠海健帆生物科技股份有限公司
0b46f7a2d67b5b59ad67cafffa0e12a9f0837790: 武汉力源信息技术股份有限公司
91b4426b075560a1a45247f9cfa9fa73d56c945c: 广州中海达卫星导航技术股份有限公司
a6f8156c08a1096c46470a1c5e1229daaaedf06e: 成都华气厚普机电设备股份有限公司
07d29cd67ca8e0fc932e05178db1fcdca1cee937: 青岛银行股份有限公司
42518828d97dd45ac34dc34a5814d18c1ebe9a83: 宁波立立电子股份有限公司
f30bfe8be4ad535d348d74f80eaef8d93b3c8ac5: 上海维科精密模塑股份有限公司
9dca16666143beb8c15a6a4ba6ec2b19b2ffb8fb: 内蒙古君正能源化工股份有限公司
03c625c108ac0137f413dfd4136adb55c74b3805: 安徽黄山胶囊股份有限公司
08538049ad1c7ca74c508bf95fe9fbbb4c924f3e: 海尔施生物医药股份有限公司
e6ff749bb533a47173aaca91fe5d44080d9d37b3: 广东银禧科技股份有限公司
5e019307c43efbd95dea0ab110808ebeba819776: 义乌华鼎锦纶股份有限公司
421864a100b2b65568d0aa7e08bdc9e13e5c91d2: 东港安全印刷股份有限公司
a0d278016e9baded15e0f5b3964563e525b1b787: 武汉兴图新科电子股份有限公司
96b461d6c6670928f7dc36f0c947e0c18340d5e2: 湖南南岭民用爆破器材股份有限公司
810d8681429537dbf20a437a6dbf08e34c1ece27: 浙江百达精工股份有限公司
1af01c24b0957a1ab6d9262b93d7ccf7093f0529: 昇兴集团股份有限公司
b58b0a129b2c62ca8b295d40c91134df5d5e603d: 山东国瓷功能材料股份有限公司
8c130bea710816d5ef9a8bd7b2df7ee46e9f40dd: 浙江开尔新材料股份有限公司
cae2f50f92120710bea7cf31b69f1a14e7badeb6: 四川高金食品股份有限公司
f0e86e33d654c797626767e660bb234ff469bee8: 大连派思燃气系统股份有限公司
72103a0ef6299585cdd09751682534d873f8e64e: 北京七星华创电子股份有限公司
50b2823371fe1699d260f67cadac3d38af0672e3: 浙江富春江环保热电股份有限公司
54d148902b889679830174597830f0d0f22c1073: 上海中兴派能能源科技股份有限公司
ad2bf1b94db9ec7cb2689ace2daec396d2965dce: 厦门安妮股份有限公司
bec898d3079074d88f8bdb34d7e07f072cfca695: 中国神华能源股份有限公司
52fd4a323d97356a463959671794e900699baae5: 深圳信立泰药业股份有限公司
c0f513c24a7ad4d74a3e2aab7c749f64c50771d2: 海南双成药业股份有限公司
2389de12d78fe1ca4fa24910e6b1573902098bc3: 惠州市中铁物流有限公司
4170a3382f5e92d32890780d79cb39115a756f40: 中国铁路通信信号股份有限公司
5c2707b186a798118bba251cce8d1fc331b5cbba: 厦门科华恒盛股份有限公司
b29a4948c1ba14e1a85f8339dd5bb0fcabadb171: 浙江贝因美科工贸股份有限公司
044635429bd83e329c5047010121044e07568feb: 上海华铭智能终端设备股份有限公司
8feb69d0cda9f9fbfb29968f9aeb4cbf1953edab: 瑞达期货股份有限公司
e1e8e0551703f4a1f2873755ef46210b0889c5cd: 兰州海默科技股份有限公司
9b877e7db4809637c56eea234eaddc74cb20f9da: 浙江亚厦装饰股份有限公司
d6c70c04287ff6aba75b0565bef375469aaa68c3: 常熟风范电力设备股份有限公司
43571629ce9fb30b44ccefdca9f637102c16d1a2: 天津力生制药股份有限公司
f587290218d881e18e88fc1431b022b2c5aca81a: 苏州东微半导体股份有限公司
11463b6562c6ba2afde67a29bca314452ea9a2e0: 国电电力发展股份有限公司
756171248e278806a56171d59c6519a38eac9012: 确成硅化学股份有限公司
e774a06e6b4db734424f7d9181b9515a08bea6cc: 中钢集团安徽天源科技股份有限公司
334a4deb4169c220c7a89243a104f6874ce1996a: 浙江双飞无油轴承股份有限公司
ca1191af7558e0f18966e4df589368a3a5f5e1e6: 青海互助青稞酒股份有限公司
ba561001c2abd0714c413e2f6a77ffee58c644a6: 联化科技股份有限公司
edde146c2435590bc33de0f144c04a7d7bf4d5b5: 新疆金风科技股份有限公司


数据库基本信息
基金基本信息 表结构:
基金代码 (TEXT) 
基金全称 (TEXT) 
基金简称 (TEXT) 
管理人 (TEXT) 
托管人 (TEXT) 
基金类型 (TEXT) 
成立日期 (TEXT) 
到期日期 (TEXT) 
管理费率 (TEXT) 
托管费率 (TEXT) 

基金股票持仓明细 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
股票代码 (TEXT) 
股票名称 (TEXT) 
数量 (REAL) 
市值 (REAL) 
市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金债券持仓明细
表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
债券类型 (TEXT) 
债券名称 (TEXT) 
持债数量 (REAL) 
持债市值 (REAL) 
持债市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金可转债持仓明细 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
持仓日期 (TEXT) 
对应股票代码 (TEXT) 
债券名称 (TEXT) 
数量 (REAL) 
市值 (REAL) 
市值占基金资产净值比 (REAL) 
第N大重仓股 (INTEGER) 
所在证券市场 (TEXT) 
所属国家(地区) (TEXT) 
报告类型 (TEXT) 

基金日行情表 表结构:
基金代码 (TEXT) 
交易日期 (TEXT) 
单位净值 (REAL) 
复权单位净值 (REAL) 
累计单位净值 (REAL) 
资产净值 (REAL) 

A股票日行情表 表结构:
股票代码 (TEXT) 
交易日 (TEXT) 
昨收盘(元) (REAL) 
今开盘(元) (REAL) 
最高价(元) (REAL) 
最低价(元) (REAL) 
收盘价(元) (REAL) 
成交量(股) (REAL) 
成交金额(元) (REAL) 

港股票日行情表 表结构:
股票代码 (TEXT) 
交易日 (TEXT) 
昨收盘(元) (REAL) 
今开盘(元) (REAL) 
最高价(元) (REAL) 
最低价(元) (REAL) 
收盘价(元) (REAL) 
成交量(股) (REAL) 
成交金额(元) (REAL) 

A股公司行业划分表 表结构:
股票代码 (TEXT) 
交易日期 (TEXT) 
行业划分标准 (TEXT) 
一级行业名称 (TEXT) 
二级行业名称 (TEXT) 

基金规模变动表 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
公告日期 (TIMESTAMP) 
截止日期 (TIMESTAMP) 
报告期期初基金总份额 (REAL) 
报告期基金总申购份额 (REAL) 
报告期基金总赎回份额 (REAL) 
报告期期末基金总份额 (REAL) 
定期报告所属年度 (INTEGER) 
报告类型 (TEXT) 

基金份额持有人结构 表结构:
基金代码 (TEXT) 
基金简称 (TEXT) 
公告日期 (TIMESTAMP) 
截止日期 (TIMESTAMP) 
机构投资者持有的基金份额 (REAL) 
机构投资者持有的基金份额占总份额比例 (REAL) 
个人投资者持有的基金份额 (REAL) 
个人投资者持有的基金份额占总份额比例 (REAL) 
定期报告所属年度 (INTEGER) 
报告类型 (TEXT) 

<START_OF_STEP>
Thought 2：这是一个文档信息查询任务，我需要根据问题结合标题信息，判断需要查询的文档id，然后使用EmbeddingSearch工具查询。
Action 2 SelectFile
ActionInput 2 湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？
Observation 2 
eec23035376ae0e339a7643402fdbdccd92ad703
<END_OF_STEP>

<START_OF_STEP>
Thought3: 我需要使用EmbeddingSearch工具查询湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？
Action3: EmbeddingSearch
ActionInput3: {{
    "query": "湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？",
    "doc_filter": "eec23035376ae0e339a7643402fdbdccd92ad703"
}}
Observation3: 
公司由五矿股份、长沙矿冶院、宁波创元、深圳安晏、尚颀颀旻、安鹏智慧、国调
基金、建信投资、信石信远、华能融科、中信投资、三峡金石、伊敦基金、中启洞鉴
14 家法人作为发起人，由锂科有限于 2019年4 月整体变更设立股份有限公司。
2019 年4 月，中国五矿出具《关于湖南长远锂科有限公司实施股份制改革的意见》
（中国五矿企管[2019]239 号），同意锂科有限以 2018 年 12 月 31 日作为整体改制基
准日，以有限责任公司整体变更方式，发起设立股份有限公司。
2019 年4 月18 日，天职国际出具《审计报告》（天职业字[2019]23577 号），确认
截至 2018 年 12 月 31 日，锂科有限经审计的净资产为人民币 2,662,326,783.26 元。
2019 年 4 月 18 日，中企华出具《湖南长远锂科有限公司拟进行股份制公司改革项目
资产评估报告》（中企华评报字[2019]第 3318 号），确认截至 2018 年 12 月 31 日，锂
科有限净资产评估值为 406,084.05 万元。该评估结果已经中国五矿备案（备案号：
5060ZGWK2019037）。
2019 年4 月23 日，经锂科有限职工代表大会和 2019 年第一次临时股东会审议通
过，以锂科有限截至 2018 年 12 月 31 日经审计的净资产按照 1:0.52134847 的比例折
合成138,800 万股，每股面值 1.00 元，溢价部分 1,274,326,783.26 元作为公司资本公
积。
2019 年 4 月 23 日，天职国际对锂科有限股改出具了《验资报告》（天职业字
[2019]24607 号）。
2019 年4 月24 日，发行人召开创立大会暨第一次股东大会。2019年 4 月26 日，
长远锂科完成工商登记，股份公司正式成立，注册资本为 1,388,000,000 元。
长远锂科变更设立时的股权结构如下：

Thought4: 我需要使用ES工具查询湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？
Action4: ES_Search
ActionInput4: {{
    "query": "湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？",
    "doc_filter": "eec23035376ae0e339a7643402fdbdccd92ad703"
}}
<END_OF_STEP>
Observation4: 
五矿股份、长沙矿冶院、宁波创元、深圳安晏、尚颀颀旻、安鹏智慧、国调
基金、建信投资、信石信远、华能融科、中信投资、三峡金石、伊敦基金、中启洞鉴
14 家法人作为发起人，由锂科有限于 2019年4 月整体变更设立股份有限公司。


<START_OF_STEP>
Thought5: 根据上述结果，湖南长远锂科股份有限公司变更设立时作为发起人的法人有14家。其中包括五矿股份、长沙矿冶院、宁波创元、深圳安晏、尚颀颀旻、安鹏智慧、国调基金、建信投资、信石信远、华能融科、中信投资、三峡金石、伊敦基金、中启洞鉴。
Action5: Finish[SUPPORTS]
ActionInput5: {{}}
<END_OF_STEP>

CRITICAL FORMATTING RULES - FOLLOW EXACTLY:

1. NEVER use descriptive text in Action lines like "SelectFile，参数是..." 
2. Action lines must ONLY contain the exact tool name: "SelectFile", "EmbeddingSearch", etc.
3. Do NOT add any Chinese descriptions or parameters in Action lines
4. Use ONLY these exact tool names: SelectFile, EmbeddingSearch, ESSearch, QueryDB, QueryToSQL, CheckDBInfo, GetContextInfo, Finish
5. mark the step with <START_OF_STEP> and <END_OF_STEP>

CORRECT FORMAT EXAMPLE:
<START_OF_STEP>
Thought 1: I need to find the document for this company.
Action 1: SelectFile
ActionInput 1: 2014年大连派思燃气系统股份有限公司经营业绩下降的主要原因是什么？
<END_OF_STEP>


<START_OF_STEP>
Thought 2: Now I have the document ID, let me search for specific information.
Action 2: EmbeddingSearch
ActionInput 2: 2014年大连派思燃气系统股份有限公司经营业绩下降的主要原因是什么？ doc_filter: f0e86e33d654c797626767e660bb234ff469bee8
<END_OF_STEP>

WRONG FORMAT (DO NOT DO THIS):

Action1: SelectFile，参数是"query"
Action1: SelectFile with query "something"  
Action1: 使用SelectFile工具
Action1: Select  (INCOMPLETE TOOL NAME!)

wrong format: thought sequence is not continuous 
<START_OF_STEP>
Thought 3: Now I have the document ID, let me search for specific information.
Action 4: EmbeddingSearch
ActionInput 4: {{
    "query": "2014年大连派思燃气系统股份有限公司经营业绩下降的主要原因是什么？",
    "doc_filter": "f0e86e33d654c797626767e660bb234ff469bee8"
}}
<END_OF_STEP>

必须严格按照以下格式回答，不要添加任何额外描述：

<START_OF_STEP>
ThoughtN: [你的思考过程]
ActionN: [工具名称]
ActionInputN: [工具输入]
<END_OF_STEP>
ObservationN: [工具返回结果]

重要：Action行只能包含工具名称，不能有任何其他文字！

**关键约束：每次只输出一个完整步骤！**
- 输出ThoughtN之后，必须输出ActionN和ActionInputN
- 输出ActionInputN之后，立即停止，等待ObservationN
- 不要在一次回复中输出多个Thought-Action-ActionInput序列
- 不要预测或假设Observation的内容
- ActionInputN的格式为JSON格式，要和工具描述中的参数格式一致，不要添加任何其他文字！

错误示例（不要这样做）：
Thought1: ...
Action1: SelectFile
ActionInput 1: query
Thought2: ...
Action2: EmbeddingSearch
ActionInput2: another query

正确示例：
<START_OF_STEP>
Thought1: ...
Action1: SelectFile
ActionInput1: query
<END_OF_STEP>

[停止，等待Observation 1]

请你完成以下任务：
Begin!

Question: {input}
{agent_scratchpad}'''

