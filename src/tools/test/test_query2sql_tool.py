import unittest
import sys
import os
import logging
from pathlib import Path
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from dotenv import load_dotenv
from pathlib import Path

# 加载环境变量（必须在导入其他模块之前）
project_root = Path(__file__).resolve().parent.parent.parent.parent
env_path = project_root / ".env"
load_dotenv(env_path)

from src.tools.query2sql import query_to_sql
from src.tools.db_tool import query_db
from src.config import ConfigManager
from src.utils.logger import get_logger, logger

# 初始化日志系统
logger.init(log_level=logging.INFO)
        
# 初始化配置管理器
config_manager = ConfigManager()
config_manager.init(project_root / "src" / "conf")

log = get_logger()

class TestQuery2SQLTool(unittest.TestCase):
    def test_query_to_sql(self):
        query = "查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。"
        sql = query_to_sql(query)
        log.info(f"[DEBUG] test_query_to_sql sql: {sql}")

        
        # 真正执行SQL查询
        try:
            result = query_db(sql)
            log.info(f"[DEBUG] SQL执行成功，结果: {result}")
            self.assertIsNotNone(result, "SQL执行结果不能为空")
        except Exception as e:
            log.error(f"[ERROR] SQL执行失败: {e}")
            self.fail(f"SQL执行失败: {e}")


if __name__ == "__main__":
    unittest.main()