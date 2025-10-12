import sys
import os
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.dao.db import MySQLClient
from typing import Dict, Any, Optional, List
from src.utils.logger import get_logger

log = get_logger()

def query_db(sql: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    执行数据库查询
    
    Args:
        sql: SQL查询语句
        params: 查询参数
        
    Returns:
        查询结果列表
    """
    log.info(f"[DEBUG] query_db: {sql}")
    log.info(f"[DEBUG] query_db: {params}")
    try:
        result = MySQLClient().execute_sql(sql, params)
        log.info(f"[DEBUG] query_db: {result}")
        return result
    except Exception as e:
        log.error(f"[Error] query_db: {e}")
        raise  # 重新抛出异常，让上层处理


def check_db_info() -> str:
    log.info(f"[DEBUG] check_db_info")
    # 获取所有表名
    tables = MySQLClient().get_tables()
    table_info = {}
    # 获取每个表结构
    for table in tables:
        table_info[table] = MySQLClient().get_table_info(table)
    result = parse_table_info(table_info)
    log.info(f"[DEBUG] check_db_info: {result}")
    return result


def parse_query_result(result: List[Dict[str, Any]]) -> str:
    """
    解析查询结果
    """
    output = ""
    index = 0
    for row in result:
        output += f"第{index+1}个结果: {row}\n"
        index += 1
    return output

def parse_table_info(table_info: Dict[str, Any]) -> str:
    """
    解析表结构
    """
    result = ""
    for table, info in table_info.items():
        result += f"表名: {table}\n"
        result += f"表结构: {info}\n"
    return result



