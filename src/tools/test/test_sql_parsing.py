import unittest
import sys
import os
import logging
from pathlib import Path
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from src.tools.query2sql import parse_sql_result
from src.utils.logger import get_logger, logger

# 初始化日志系统
logger.init(log_level=logging.INFO)
log = get_logger()

class TestSQLParsing(unittest.TestCase):
    
    def test_final_sql_identifier(self):
        """测试FINAL SQL:标识符解析"""
        result = """
        让我分析一下这个问题...
        
        根据数据库结构，我需要查询...
        
        FINAL SQL:
        SELECT "股票代码", "涨跌幅" FROM "A股票日行情表" WHERE "交易日" = '20210105'
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("股票代码", sql)
        log.info(f"Parsed SQL: {sql}")
    
    def test_final_sql_identifier_case_insensitive(self):
        """测试FINAL SQL:标识符大小写不敏感"""
        result = """
        分析问题...
        
        final sql:
        SELECT * FROM users WHERE name = 'John'
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("users", sql)
        log.info(f"Parsed SQL (case insensitive): {sql}")
    
    def test_final_sql_with_multiline_sql(self):
        """测试多行SQL解析"""
        result = """
        复杂的查询需要多行SQL...
        
        FINAL SQL:
        SELECT 
            "股票代码",
            "涨跌幅"
        FROM "A股票日行情表" 
        WHERE "交易日" = '20210105'
        ORDER BY "涨跌幅" DESC
        LIMIT 1
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("ORDER BY", sql)
        self.assertIn("LIMIT", sql)
        log.info(f"Parsed multi-line SQL: {sql}")
    
    def test_fallback_select_pattern(self):
        """测试SELECT模式回退"""
        result = """
        分析完成，SQL如下：
        
        SELECT "股票代码", "涨跌幅" 
        FROM "A股票日行情表" 
        WHERE "交易日" = '20210105'
        
        这个查询会返回...
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("股票代码", sql)
        log.info(f"Parsed SQL (fallback): {sql}")
    
    def test_fallback_with_pattern(self):
        """测试WITH模式回退"""
        result = """
        使用CTE的查询：
        
        WITH ranked_stocks AS (
            SELECT "股票代码", "涨跌幅",
                   ROW_NUMBER() OVER (ORDER BY "涨跌幅" DESC) as rn
            FROM "A股票日行情表"
            WHERE "交易日" = '20210105'
        )
        SELECT "股票代码", "涨跌幅" FROM ranked_stocks WHERE rn = 1
        """
        sql = parse_sql_result(result)
        self.assertIn("WITH", sql)
        self.assertIn("ranked_stocks", sql)
        log.info(f"Parsed SQL (WITH): {sql}")
    
    def test_complex_sql_with_quotes(self):
        """测试包含引号的复杂SQL"""
        result = """
        复杂的查询，包含特殊字符：
        
        FINAL SQL:
        SELECT 
            s."股票代码",
            ROUND(((CAST(s."收盘价(元)" AS FLOAT) - CAST(s."昨收盘(元)" AS FLOAT)) / CAST(s."昨收盘(元)" AS FLOAT)) * 100, 2) AS "涨跌幅"
        FROM "A股票日行情表" s
        LEFT JOIN "A股公司行业划分表" i ON (
            s."股票代码" = i."股票代码" AND
            s."交易日" = i."交易日期" AND
            i."行业划分标准" = '中信行业分类' AND
            i."一级行业名称" = '综合金融'
        )
        WHERE s."交易日" = '20210105'
        ORDER BY "涨跌幅" DESC
        LIMIT 1
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("LEFT JOIN", sql)
        self.assertIn("收盘价(元)", sql)
        log.info(f"Parsed complex SQL: {sql}")
    
    def test_no_sql_found(self):
        """测试没有找到SQL的情况"""
        result = """
        这是一个分析过程，但是没有输出SQL语句。
        
        根据分析，这个问题需要...
        """
        with self.assertRaises(ValueError):
            parse_sql_result(result)
    
    def test_real_world_example(self):
        """测试真实世界的例子"""
        result = """
        根据用户的问题，我需要查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。

        分析过程：
        1. 需要查询A股票日行情表
        2. 需要关联A股公司行业划分表
        3. 需要计算涨跌幅
        4. 需要筛选特定日期和行业
        5. 需要排序找出最大值

        FINAL SQL:
        SELECT 
            s."股票代码",
            ROUND(((CAST(s."收盘价(元)" AS FLOAT) - CAST(s."昨收盘(元)" AS FLOAT)) / CAST(s."昨收盘(元)" AS FLOAT)) * 100, 2) AS "涨跌幅"
        FROM "A股票日行情表" s
        LEFT JOIN "A股公司行业划分表" i ON (
            s."股票代码" = i."股票代码" AND
            s."交易日" = i."交易日期" AND
            i."行业划分标准" = '中信行业分类' AND
            i."一级行业名称" = '综合金融'
        )
        WHERE s."交易日" = '20210105'
        ORDER BY "涨跌幅" DESC
        LIMIT 1
        """
        sql = parse_sql_result(result)
        self.assertIn("SELECT", sql)
        self.assertIn("LEFT JOIN", sql)
        self.assertIn("涨跌幅", sql)
        self.assertIn("20210105", sql)
        log.info(f"Parsed real-world SQL: {sql}")


if __name__ == "__main__":
    unittest.main() 