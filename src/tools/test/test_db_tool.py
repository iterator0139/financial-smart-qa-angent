#!/usr/bin/env python3
"""
DB Tool 完整测试脚本
测试数据库工具的各种功能
"""

import sys
import os
from pathlib import Path
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from src.tools.db_tool import query_db, check_db_info, parse_query_result, parse_table_info
from src.dao.db import MySQLClient
from src.config import ConfigManager
from src.utils.logger import logger

def test_configuration():
    """测试配置管理"""
    print("=== 配置管理测试 ===")
    try:
        config = ConfigManager()
        project_root = Path(__file__).parent.parent.parent.parent
        config.init(project_root / "src" / "conf")
        print("✓ ConfigManager 初始化成功")
        
        # 测试数据库配置
        db_config = {
            'host': config.get('database.mysql.host', 'localhost'),
            'port': config.get_int('database.mysql.port', 3306),
            'user': config.get('database.mysql.user', 'root'),
            'database': config.get('database.mysql.database', 'financial_db'),
            'charset': config.get('database.mysql.charset', 'utf8mb4')
        }
        
        print(f"✓ 数据库配置: {db_config}")
        return True
    except Exception as e:
        print(f"✗ 配置管理测试失败: {e}")
        return False

def test_mysql_client():
    """测试MySQL客户端"""
    print("\n=== MySQL客户端测试 ===")
    try:
        client = MySQLClient()
        print("✓ MySQLClient 初始化成功")
        
        # 测试连接
        if client.check_connection():
            print("✓ 数据库连接成功")
            return True
        else:
            print("⚠ 数据库连接失败（可能是数据库服务未运行）")
            return False
    except Exception as e:
        print(f"✗ MySQL客户端测试失败: {e}")
        return False

def test_query_db():
    """测试查询功能"""
    print("\n=== 查询功能测试 ===")
    
    # 测试SQL查询
    test_sql = """
    SELECT `股票代码`, ROUND(((`收盘价(元)` - `昨收盘(元)`) / `昨收盘(元)` * 100), 2) AS `涨跌幅` 
    FROM `A股票日行情表` 
    WHERE `股票代码` IN (
        SELECT DISTINCT `股票代码` 
        FROM `A股公司行业划分表` 
        WHERE 行业划分标准 = '中信行业分类' AND 一级行业名称 = '综合金融'
    ) 
    AND `交易日` = '20210105'
    ORDER BY `涨跌幅` DESC
    LIMIT 1;
    """
    
    # 测试结果解析
    test_result = query_db(test_sql)
    parsed_result = parse_query_result(test_result)
    print(parsed_result)
    assert parsed_result is not None
    return True

def test_check_db_info():
    """测试数据库操作（如果数据库可用）"""
    print("\n=== 数据库操作测试 ===")
    
    try:
        # 测试数据库信息查询
        db_info = check_db_info()
        print("✓ 数据库信息查询成功")
        print(f"数据库信息: {db_info}")
        return True
    except Exception as e:
        print(f"⚠ 数据库操作测试失败: {e}")
        print("这可能是因为数据库服务未运行或配置不正确")
        return False

def test_sql_execution():
    """测试SQL执行（如果数据库可用）"""
    print("\n=== SQL执行测试 ===")
    
    try:
        # 测试简单查询
        test_sql = "SELECT 1 as test"
        result = query_db(test_sql)
        print("✓ SQL执行测试成功")
        print(f"查询结果: {result}")
        return True
    except Exception as e:
        print(f"⚠ SQL执行测试失败: {e}")
        print("这可能是因为数据库服务未运行或配置不正确")
        return False

def main():
    """主测试函数"""
    # 初始化日志系统
    logger.init()
    
    print("🚀 开始DB Tool完整测试\n")
    
    # 测试配置
    config_ok = test_configuration()
    
    # 测试MySQL客户端
    client_ok = test_mysql_client()
    
    # 测试查询功能
    query_ok = test_query_db()

    # 测试数据库信息查询
    check_db_info_ok = test_check_db_info()

    
    # 总结
    print("\n" + "="*50)
    print("📊 测试结果总结")
    print("="*50)
    print(f"配置管理: {'✓ 通过' if config_ok else '✗ 失败'}")
    print(f"MySQL客户端: {'✓ 通过' if client_ok else '✗ 失败'}")
    print(f"查询功能: {'✓ 通过' if query_ok else '✗ 失败'}")
    print(f"数据库信息查询: {'✓ 通过' if check_db_info_ok else '✗ 失败'}")
    
    if not client_ok:
        print("\n💡 建议:")
        print("1. 确保MySQL服务正在运行")
        print("2. 检查数据库配置是否正确")
        print("3. 验证数据库用户权限")
        print("4. 确认数据库和表是否存在")
    
    print("\n✅ DB Tool测试完成！")

if __name__ == "__main__":
    main() 