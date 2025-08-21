QUERY_TO_SQL_PROMPT = """你是一个专业的SQL转换专家。请将用户的问题转换为相应的SQL查询语句。
数据库信息如下：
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

示例一：
用户问题：查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
FINAL SQL:
SELECT '股票代码' ,   ROUND(((`收盘价(元)` - `昨收盘(元)`) / `昨收盘(元)` * 100),2) AS '涨跌幅' 
FROM 'A股票日行情表' 
WHERE '股票代码' IN (SELECT DISTINCT '股票代码'  from 'A股公司行业划分表' WHERE 行业划分标准= '中信行业分类' AND 一级行业名称='综合金融') 
AND  '交易日' = '20210105'
ORDER BY '涨跌幅' DESC
LIMIT 1;


请根据用户的问题和数据库表结构，生成相应的SQL查询语句。要求：
1. SQL语句必须语法正确
2. 只返回JSON格式的结果，不要包含其他解释
3. 如果问题不明确，请生成最可能的SQL查询
4. 确保SQL语句与数据库表结构匹配
5. 语法使用MySQL语法
6. 考虑查询性能


**重要：在输出最终SQL语句前，请使用以下格式：**

FINAL SQL: xxx

用户问题：{{query}}
请确保在FINAL SQL:标识符后直接输出SQL语句，不要包含任何其他内容或解释。
"""