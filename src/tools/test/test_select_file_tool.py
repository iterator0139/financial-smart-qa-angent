import unittest
import sys
import os
from pathlib import Path
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

# 使用统一初始化 - 导入时自动初始化
from src.utils import get_logger, get_config
from src.tools.common_tool import select_file

# 获取日志和配置
log = get_logger()

class TestSelectFileTool(unittest.TestCase):
    def test_select_file_changfengli(self):
        """测试选择湖南长远锂科股份有限公司文件"""
        query = "湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些？"
        doc_id = select_file(query)
        log.info(f"[DEBUG] test_select_file query: {query}")
        log.info(f"[DEBUG] test_select_file doc_id: {doc_id}")
        
        # 验证返回的doc_id不为空
        self.assertIsNotNone(doc_id, "doc_id不能为空")
        self.assertTrue(len(doc_id) > 0, "doc_id长度必须大于0")
        # 验证返回的是正确的doc_id（湖南长远锂科对应的ID）
        expected_doc_id = "eec23035376ae0e339a7643402fdbdccd92ad703"
        self.assertEqual(doc_id, expected_doc_id, f"期望doc_id为{expected_doc_id}，实际为{doc_id}")




if __name__ == "__main__":
    unittest.main() 