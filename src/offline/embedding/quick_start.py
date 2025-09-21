#!/usr/bin/env python3
"""
快速启动脚本

用于快速测试离线embedding模块的基本功能
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

def check_environment():
    """检查运行环境"""
    print("🔍 检查运行环境...")
    
    # 检查Python版本
    python_version = sys.version_info
    print(f"Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # 检查环境变量
    api_key = os.getenv("ALIYUN_API_KEY")
    if api_key:
        print("✓ 环境变量ALIYUN_API_KEY已设置")
    else:
        print("⚠️  环境变量ALIYUN_API_KEY未设置")
        print("请设置: export ALIYUN_API_KEY='your_api_key'")
        return False
    
    # 检查必要文件
    manifest_path = "bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl"
    if Path(manifest_path).exists():
        print(f"✓ Manifest文件存在: {manifest_path}")
    else:
        print(f"⚠️  Manifest文件不存在: {manifest_path}")
        print("请确保文件路径正确")
        return False
    
    # 检查配置文件
    config_dir = "src/conf"
    if Path(config_dir).exists():
        print(f"✓ 配置目录存在: {config_dir}")
    else:
        print(f"⚠️  配置目录不存在: {config_dir}")
        return False
    
    print("✓ 环境检查完成")
    return True


def test_imports():
    """测试模块导入"""
    print("\n📦 测试模块导入...")
    
    try:
        from src.offline.embedding import ConfigLoader, ManifestDataLoader, AliyunEmbeddingClient, EmbeddingProcessor
        print("✓ 所有模块导入成功")
        return True
    except ImportError as e:
        print(f"✗ 模块导入失败: {e}")
        return False


def test_config_loading():
    """测试配置加载"""
    print("\n⚙️  测试配置加载...")
    
    try:
        from src.offline.embedding import ConfigLoader
        
        config_loader = ConfigLoader("src/conf")
        config = config_loader.load_embedding_config()
        
        if config:
            print("✓ 配置加载成功")
            print(f"  批处理大小: {config.get('embedding', {}).get('batch_size', 'N/A')}")
            print(f"  最大文本长度: {config.get('embedding', {}).get('max_text_length', 'N/A')}")
            return True
        else:
            print("✗ 配置加载失败")
            return False
            
    except Exception as e:
        print(f"✗ 配置加载测试失败: {e}")
        return False


def test_data_loading():
    """测试数据加载"""
    print("\n📊 测试数据加载...")
    
    try:
        from src.offline.embedding import ManifestDataLoader
        
        manifest_path = "bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl"
        data_loader = ManifestDataLoader(manifest_path)
        
        # 获取统计信息
        stats = data_loader.get_statistics()
        print(f"✓ 数据加载成功")
        print(f"  总chunk数: {stats.get('total_chunks', 'N/A')}")
        print(f"  唯一文档数: {stats.get('unique_docs', 'N/A')}")
        print(f"  唯一页数: {stats.get('unique_pages', 'N/A')}")
        
        # 验证数据
        validation = data_loader.validate_chunks()
        if validation["valid"]:
            print("✓ 数据验证通过")
        else:
            print("⚠️  数据验证有警告:")
            for warning in validation["warnings"]:
                print(f"    - {warning}")
        
        return True
        
    except Exception as e:
        print(f"✗ 数据加载测试失败: {e}")
        return False


def test_aliyun_client():
    """测试阿里云客户端"""
    print("\n☁️  测试阿里云客户端...")
    
    try:
        from src.offline.embedding import AliyunEmbeddingClient, ConfigLoader
        
        config_loader = ConfigLoader("src/conf")
        aliyun_config = config_loader.get_aliyun_config()
        
        client = AliyunEmbeddingClient(config=aliyun_config)
        model_info = client.get_model_info()
        
        print("✓ 阿里云客户端初始化成功")
        print(f"  模型名称: {model_info.get('model_name', 'N/A')}")
        print(f"  向量维度: {model_info.get('embedding_size', 'N/A')}")
        print(f"  限流设置: {model_info.get('rate_limit', 'N/A')} 次/分钟")
        
        return True
        
    except Exception as e:
        print(f"✗ 阿里云客户端测试失败: {e}")
        print("  请检查API密钥配置")
        return False


def test_processor():
    """测试处理器"""
    print("\n🔧 测试处理器...")
    
    try:
        from src.offline.embedding import EmbeddingProcessor, ConfigLoader
        
        config_loader = ConfigLoader("src/conf")
        config = config_loader.load_embedding_config()
        
        manifest_path = "bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl"
        output_dir = "data/embeddings"
        
        processor = EmbeddingProcessor(
            manifest_path=manifest_path,
            config=config,
            output_dir=output_dir
        )
        
        print("✓ 处理器初始化成功")
        
        # 获取处理状态
        status = processor.get_processing_status()
        print(f"  输出目录: {status.get('output_dir', 'N/A')}")
        print(f"  现有文件数: {status.get('total_files', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"✗ 处理器测试失败: {e}")
        return False


def show_usage_examples():
    """显示使用示例"""
    print("\n📚 使用示例:")
    print("=" * 60)
    
    print("\n1. 验证配置和数据:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --validate-only")
    
    print("\n2. 试运行模式:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --dry-run")
    
    print("\n3. 处理少量数据（测试用）:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --max-chunks 10 \\")
    print("  --batch-size 5")
    
    print("\n4. 完整处理:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --output data/embeddings \\")
    print("  --batch-size 10 \\")
    print("  --log-level INFO")


def main():
    """主函数"""
    print("🚀 离线Embedding模块快速启动测试")
    print("=" * 60)
    
    # 检查环境
    if not check_environment():
        print("\n❌ 环境检查失败，请解决上述问题后重试")
        return 1
    
    # 测试模块导入
    if not test_imports():
        print("\n❌ 模块导入测试失败")
        return 1
    
    # 测试配置加载
    if not test_config_loading():
        print("\n❌ 配置加载测试失败")
        return 1
    
    # 测试数据加载
    if not test_data_loading():
        print("\n❌ 数据加载测试失败")
        return 1
    
    # 测试阿里云客户端
    if not test_aliyun_client():
        print("\n⚠️  阿里云客户端测试失败，但可以继续其他测试")
    
    # 测试处理器
    if not test_processor():
        print("\n❌ 处理器测试失败")
        return 1
    
    print("\n🎉 所有测试完成！模块可以正常使用")
    
    # 显示使用示例
    show_usage_examples()
    
    print("\n💡 提示:")
    print("- 首次使用建议先运行 --validate-only 验证配置")
    print("- 测试时可以使用 --max-chunks 限制处理数量")
    print("- 查看详细日志: tail -f logs/embedding_production.log")
    
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⏹️  用户中断，程序退出")
        sys.exit(130)
    except Exception as e:
        print(f"\n\n💥 程序执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1) 