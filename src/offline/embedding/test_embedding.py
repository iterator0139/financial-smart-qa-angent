"""
离线Embedding模块测试

测试各个组件的功能
"""

import os
import sys
import unittest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import json
import numpy as np

# 添加当前目录到Python路径
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

from config_loader import ConfigLoader
from data_loader import ManifestDataLoader
from aliyun_client import AliyunEmbeddingClient
from processor import EmbeddingProcessor


class TestConfigLoader(unittest.TestCase):
    """测试配置加载器"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_dir = Path(self.temp_dir) / "conf"
        self.config_dir.mkdir()

        # 创建测试配置文件
        self.test_config = {
            "api": {
                "aliyun": {
                    "api_key": "test_key",
                    "model_name": "text-embedding-v1"
                }
            },
            "embedding": {
                "batch_size": 10,
                "max_text_length": 2048
            }
        }

        with open(self.config_dir / "test_config.yaml", 'w', encoding='utf-8') as f:
            import yaml
            yaml.dump(self.test_config, f)

    def tearDown(self):
        """测试后清理"""
        shutil.rmtree(self.temp_dir)

    def test_load_config(self):
        """测试加载配置"""
        loader = ConfigLoader(str(self.config_dir))
        config = loader.load_config("test_config")

        self.assertEqual(config["api"]["aliyun"]["api_key"], "test_key")
        self.assertEqual(config["embedding"]["batch_size"], 10)

    def test_environment_variables(self):
        """测试环境变量处理"""
        # 设置环境变量
        os.environ["TEST_API_KEY"] = "env_key"

        env_config = {
            "api": {
                "aliyun": {
                    "api_key": "${TEST_API_KEY}"
                }
            }
        }

        with open(self.config_dir / "env_config.yaml", 'w', encoding='utf-8') as f:
            import yaml
            yaml.dump(env_config, f)

        loader = ConfigLoader(str(self.config_dir))
        config = loader.load_config("env_config")

        self.assertEqual(config["api"]["aliyun"]["api_key"], "env_key")

        # 清理环境变量
        del os.environ["TEST_API_KEY"]


class TestDataLoader(unittest.TestCase):
    """测试数据加载器"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.manifest_file = Path(self.temp_dir) / "test_manifest.jsonl"

        # 创建测试数据
        test_data = [
            {
                "type": "chunk",
                "doc_id": "test_doc_1",
                "chunk_id": "chunk_001",
                "page_no": 1,
                "text": "这是第一个测试文本。",
                "sha1": "abc123"
            },
            {
                "type": "chunk",
                "doc_id": "test_doc_1",
                "chunk_id": "chunk_002",
                "page_no": 1,
                "text": "这是第二个测试文本。",
                "sha1": "def456"
            },
            {
                "type": "table",
                "doc_id": "test_doc_1",
                "chunk_id": "table_001",
                "page_no": 2,
                "text": "表格内容",
                "sha1": "ghi789"
            }
        ]

        with open(self.manifest_file, 'w', encoding='utf-8') as f:
            for item in test_data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')

    def tearDown(self):
        """测试后清理"""
        shutil.rmtree(self.temp_dir)

    def test_load_chunks(self):
        """测试加载chunk数据"""
        loader = ManifestDataLoader(str(self.manifest_file))
        chunks = loader.load_chunks("chunk")

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["doc_id"], "test_doc_1")
        self.assertEqual(chunks[0]["chunk_id"], "chunk_001")

    def test_load_texts_only(self):
        """测试只加载文本"""
        loader = ManifestDataLoader(str(self.manifest_file))
        texts = loader.load_texts_only("chunk")

        self.assertEqual(len(texts), 2)
        self.assertIn("第一个测试文本", texts[0])
        self.assertIn("第二个测试文本", texts[1])

    def test_get_statistics(self):
        """测试获取统计信息"""
        loader = ManifestDataLoader(str(self.manifest_file))
        stats = loader.get_statistics()

        self.assertEqual(stats["total_chunks"], 2)  # 只统计chunk类型
        self.assertEqual(stats["unique_docs"], 1)
        self.assertEqual(stats["unique_pages"], 1)  # 只统计chunk类型的页面


class TestAliyunClient(unittest.TestCase):
    """测试阿里云客户端"""

    def setUp(self):
        """测试前准备"""
        self.config = {
            "model_name": "text-embedding-v1",
            "timeout": 30,
            "retry": {
                "max_attempts": 3,
                "initial_delay": 1
            },
            "rate_limit": {
                "requests_per_minute": 60
            },
            "default_params": {
                "text_type": "query",
                "embedding_size": 1536
            }
        }

    @patch('dashscope.TextEmbedding.call')
    def test_get_embeddings(self, mock_call):
        """测试获取embedding"""
        # 模拟API响应
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.output.embeddings = [
            Mock(embedding=[0.1, 0.2, 0.3]),
            Mock(embedding=[0.4, 0.5, 0.6])
        ]
        mock_call.return_value = mock_response

        client = AliyunEmbeddingClient(api_key="test_key", config=self.config)
        embeddings = client.get_embeddings(["文本1", "文本2"])

        self.assertEqual(len(embeddings), 2)
        self.assertEqual(len(embeddings[0]), 3)
        self.assertEqual(embeddings[0][0], 0.1)

    def test_validate_embedding(self):
        """测试embedding验证"""
        client = AliyunEmbeddingClient(api_key="test_key", config=self.config)

        # 有效embedding
        valid_embedding = [0.1, 0.2, 0.3] * 512  # 1536维
        self.assertTrue(client.validate_embedding(valid_embedding))

        # 无效embedding - 维度不匹配
        invalid_embedding = [0.1, 0.2, 0.3]
        self.assertFalse(client.validate_embedding(invalid_embedding))

        # 无效embedding - 全零
        zero_embedding = [0.0] * 1536
        self.assertFalse(client.validate_embedding(zero_embedding))


class TestEmbeddingProcessor(unittest.TestCase):
    """测试Embedding处理器"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.manifest_file = Path(self.temp_dir) / "test_manifest.jsonl"
        self.output_dir = Path(self.temp_dir) / "output"

        # 创建测试数据
        test_data = [
            {
                "type": "chunk",
                "doc_id": "test_doc_1",
                "chunk_id": "chunk_001",
                "page_no": 1,
                "text": "这是第一个测试文本，包含一些内容。",
                "sha1": "abc123"
            },
            {
                "type": "chunk",
                "doc_id": "test_doc_1",
                "chunk_id": "chunk_002",
                "page_no": 1,
                "text": "这是第二个测试文本，包含更多内容。",
                "sha1": "def456"
            }
        ]

        with open(self.manifest_file, 'w', encoding='utf-8') as f:
            for item in test_data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')

        # 测试配置
        self.config = {
            "api": {
                "aliyun": {
                    "api_key": "test_key",
                    "model_name": "text-embedding-v1"
                }
            },
            "embedding": {
                "batch_size": 2,
                "max_text_length": 100,
                "vector_format": "numpy",
                "metadata_fields": ["doc_id", "chunk_id", "page_no", "sha1"]
            }
        }

    def tearDown(self):
        """测试后清理"""
        shutil.rmtree(self.temp_dir)

    @patch('aliyun_client.AliyunEmbeddingClient')
    def test_processor_initialization(self, mock_client_class):
        """测试处理器初始化"""
        mock_client = Mock()
        mock_client_class.return_value = mock_client

        processor = EmbeddingProcessor(
            str(self.manifest_file),
            self.config,
            str(self.output_dir)
        )

        self.assertEqual(processor.batch_size, 2)
        self.assertEqual(processor.max_text_length, 100)
        self.assertEqual(processor.vector_format, "numpy")

    def test_text_preprocessing(self):
        """测试文本预处理"""
        processor = EmbeddingProcessor(
            str(self.manifest_file),
            self.config,
            str(self.output_dir)
        )

        # 测试正常文本
        normal_text = "这是一个正常的文本。"
        processed = processor._preprocess_single_text(normal_text)
        self.assertEqual(processed, normal_text)

        # 测试过长文本
        long_text = "很长的文本" * 50
        processed = processor._preprocess_single_text(long_text)
        self.assertEqual(len(processed), 100)

        # 测试空文本
        empty_text = ""
        processed = processor._preprocess_single_text(empty_text)
        self.assertIsNone(processed)

    def test_table_detection(self):
        """测试表格检测"""
        processor = EmbeddingProcessor(
            str(self.manifest_file),
            self.config,
            str(self.output_dir)
        )

        # 正常文本
        normal_text = "这是一个正常的文本，包含一些内容。"
        self.assertFalse(processor._is_table_content(normal_text))

        # 表格内容
        table_text = "|列1|列2|列3|\n|1|2|3|\n|4|5|6|"
        self.assertTrue(processor._is_table_content(table_text))

        # 数字较多的文本（需要超过30%的数字比例）
        number_text = "123456789012345678901234567890\n123456789012345678901234567890\n123456789012345678901234567890"
        self.assertTrue(processor._is_table_content(number_text))


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_dir = Path(self.temp_dir) / "conf"
        self.config_dir.mkdir()

        # 创建配置文件
        config = {
            "api": {
                "aliyun": {
                    "api_key": "test_key",
                    "model_name": "text-embedding-v1"
                }
            },
            "embedding": {
                "batch_size": 5,
                "max_text_length": 1000
            }
        }

        with open(self.config_dir / "test_config.yaml", 'w', encoding='utf-8') as f:
            import yaml
            yaml.dump(config, f)

    def tearDown(self):
        """测试后清理"""
        shutil.rmtree(self.temp_dir)

    def test_config_loading_integration(self):
        """测试配置加载集成"""
        loader = ConfigLoader(str(self.config_dir))
        config = loader.load_config("test_config")

        self.assertIn("api", config)
        self.assertIn("embedding", config)
        self.assertEqual(config["embedding"]["batch_size"], 5)


if __name__ == "__main__":
    # 创建测试套件
    test_suite = unittest.TestSuite()

    # 添加测试类
    test_classes = [
        TestConfigLoader,
        TestDataLoader,
        TestAliyunClient,
        TestEmbeddingProcessor,
        TestIntegration
    ]

    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    # 输出测试结果
    print(f"\n测试结果: {result.testsRun} 个测试运行")
    print(f"失败: {len(result.failures)} 个")
    print(f"错误: {len(result.errors)} 个")

    if result.failures:
        print("\n失败的测试:")
        for test, traceback in result.failures:
            print(f"  - {test}: {traceback}")

    if result.errors:
        print("\n错误的测试:")
        for test, traceback in result.errors:
            print(f"  - {test}: {traceback}")

    # 退出码
    sys.exit(len(result.failures) + len(result.errors)) 