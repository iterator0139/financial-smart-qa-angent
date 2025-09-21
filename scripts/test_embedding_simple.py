#!/usr/bin/env python3
"""
简化的Embedding测试脚本
"""

import os
import sys
import json
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_aliyun_client():
    """测试阿里云客户端"""
    try:
        # 直接导入aliyun_client
        sys.path.insert(0, str(project_root / "src" / "offline" / "embedding"))
        from aliyun_client import AliyunEmbeddingClient
        print("✅ AliyunEmbeddingClient导入成功")
        
        # 检查配置
        config = {
            "api_key": os.getenv("QWEN_API_KEY"),
            "endpoint": "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding-v1/text-embedding",
            "model_name": "text-embedding-v1"
        }
        
        if not config["api_key"]:
            print("❌ QWEN_API_KEY未设置")
            return False
        
        print(f"✅ API Key已设置: {config['api_key'][:8]}...")
        
        # 创建客户端
        client = AliyunEmbeddingClient(config)
        print("✅ AliyunEmbeddingClient创建成功")
        
        return True
        
    except Exception as e:
        print(f"❌ AliyunEmbeddingClient测试失败: {e}")
        return False

def test_embedding_generation():
    """测试embedding生成"""
    try:
        # 测试文本
        test_texts = [
            "这是一个测试文本",
            "This is a test text",
            "安徽黄山胶囊股份有限公司"
        ]
        
        # 导入客户端
        sys.path.insert(0, str(project_root / "src" / "offline" / "embedding"))
        from aliyun_client import AliyunEmbeddingClient
        
        config = {
            "api_key": os.getenv("QWEN_API_KEY"),
            "endpoint": "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding-v1/text-embedding",
            "model_name": "text-embedding-v1"
        }
        
        client = AliyunEmbeddingClient(config)
        
        # 生成embedding
        print("🔄 开始生成embedding...")
        embeddings = client.get_embeddings_batch(test_texts, batch_size=2)
        
        if embeddings and len(embeddings) == len(test_texts):
            print(f"✅ 成功生成 {len(embeddings)} 个embedding")
            print(f"✅ 第一个embedding维度: {len(embeddings[0])}")
            return True
        else:
            print(f"❌ embedding生成失败，期望 {len(test_texts)}，实际 {len(embeddings) if embeddings else 0}")
            return False
            
    except Exception as e:
        print(f"❌ embedding生成测试失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 开始简化Embedding测试")
    print("=" * 50)
    
    # 测试1: 阿里云客户端
    print("🔍 测试1: 阿里云客户端")
    test1_result = test_aliyun_client()
    
    if test1_result:
        # 测试2: embedding生成
        print("\n🔍 测试2: embedding生成")
        test2_result = test_embedding_generation()
        
        if test2_result:
            print("\n🎉 所有测试通过！")
            print("下一步: 可以开始处理文档的embedding")
            return True
        else:
            print("\n⚠️  embedding生成测试失败")
            return False
    else:
        print("\n⚠️  阿里云客户端测试失败")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 