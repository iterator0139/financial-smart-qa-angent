#!/usr/bin/env python3
"""
PDF到向量数据库流程测试脚本

用于测试各个组件的功能是否正常
"""

import os
import sys
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_imports():
    """测试模块导入"""
    print("🔍 测试模块导入...")
    
    try:
        # 测试页面重构模块
        from data.da_script.page_reconstruction import (
            reconstruct_document_with_chunks, 
            load_pdf_listing
        )
        print("✅ 页面重构模块导入成功")
    except ImportError as e:
        print(f"❌ 页面重构模块导入失败: {e}")
        return False
    
    try:
        # 测试embedding模块
        from src.offline.embedding.run_embedding import main as run_embedding
        print("✅ Embedding模块导入成功")
    except ImportError as e:
        print(f"❌ Embedding模块导入失败: {e}")
        return False
    
    try:
        # 测试Milvus模块
        from milvus_service.core import MilvusVectorService
        print("✅ Milvus模块导入成功")
    except ImportError as e:
        print(f"❌ Milvus模块导入失败: {e}")
        return False
    
    return True

def test_environment():
    """测试环境配置"""
    print("\n🔍 测试环境配置...")
    
    # 检查环境变量
    api_key = os.getenv("QWEN_API_KEY")
    if api_key:
        print(f"✅ QWEN_API_KEY已设置: {api_key[:8]}...")
    else:
        print("❌ QWEN_API_KEY未设置")
        return False
    
    # 检查Python版本
    python_version = sys.version_info
    if python_version.major >= 3 and python_version.minor >= 8:
        print(f"✅ Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
    else:
        print(f"❌ Python版本过低: {python_version.major}.{python_version.minor}.{python_version.micro}")
        return False
    
    return True

def test_dataset_structure():
    """测试数据集结构"""
    print("\n🔍 测试数据集结构...")
    
    base_dir = Path("bs_challenge_financial_14b_dataset")
    
    if not base_dir.exists():
        print(f"❌ 数据集目录不存在: {base_dir}")
        return False
    
    # 检查必要的子目录和文件
    required_items = [
        "pdf",
        "pdf_txt_file", 
        "pdf_file.csv"
    ]
    
    for item in required_items:
        item_path = base_dir / item
        if item_path.exists():
            if item_path.is_dir():
                count = len(list(item_path.iterdir()))
                print(f"✅ {item}: 目录存在，包含 {count} 个项目")
            else:
                size = item_path.stat().st_size
                print(f"✅ {item}: 文件存在，大小 {size} 字节")
        else:
            print(f"❌ {item}: 不存在")
            return False
    
    return True

def test_output_directories():
    """测试输出目录"""
    print("\n🔍 测试输出目录...")
    
    output_dirs = [
        "data/reconstructed",
        "logs",
        "milvus_service/data"
    ]
    
    for dir_path in output_dirs:
        path = Path(dir_path)
        path.mkdir(parents=True, exist_ok=True)
        print(f"✅ 创建/确认目录: {dir_path}")
    
    return True

def test_config_files():
    """测试配置文件"""
    print("\n🔍 测试配置文件...")
    
    config_file = Path("scripts/pipeline_config.yaml")
    if config_file.exists():
        print(f"✅ 配置文件存在: {config_file}")
        
        # 尝试加载配置
        try:
            import yaml
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            print(f"✅ 配置文件加载成功，包含 {len(config)} 个配置项")
        except Exception as e:
            print(f"❌ 配置文件加载失败: {e}")
            return False
    else:
        print(f"❌ 配置文件不存在: {config_file}")
        return False
    
    return True

def test_dependencies():
    """测试依赖包"""
    print("\n🔍 测试依赖包...")
    
    required_packages = [
        "fitz",  # PyMuPDF
        "rapidfuzz",
        "camelot",
        "pytesseract",
        "PIL",  # Pillow
        "pymilvus",
        "yaml"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            if package == "fitz":
                import fitz
            elif package == "rapidfuzz":
                import rapidfuzz
            elif package == "camelot":
                import camelot
            elif package == "pytesseract":
                import pytesseract
            elif package == "PIL":
                from PIL import Image
            elif package == "pymilvus":
                import pymilvus
            elif package == "yaml":
                import yaml
            
            print(f"✅ {package}: 已安装")
        except ImportError:
            print(f"❌ {package}: 未安装")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  缺少以下依赖包: {', '.join(missing_packages)}")
        print("请运行: pip install " + " ".join(missing_packages))
        return False
    
    return True

def run_integration_test():
    """运行集成测试"""
    print("\n🔍 运行集成测试...")
    
    try:
        # 测试加载PDF列表
        from data.da_script.page_reconstruction import load_pdf_listing
        
        base_dir = "bs_challenge_financial_14b_dataset"
        listings = load_pdf_listing(base_dir)
        
        if listings:
            print(f"✅ 成功加载PDF列表，共 {len(listings)} 个文档")
            
            # 测试第一个文档
            if len(listings) > 0:
                first_doc = listings[0]
                print(f"✅ 第一个文档: {first_doc.get('name', 'unknown')}")
        else:
            print("❌ 加载PDF列表失败")
            return False
            
    except Exception as e:
        print(f"❌ 集成测试失败: {e}")
        return False
    
    return True

def main():
    """主测试函数"""
    print("🚀 开始PDF到向量数据库流程测试")
    print("=" * 50)
    
    tests = [
        ("模块导入", test_imports),
        ("环境配置", test_environment),
        ("数据集结构", test_dataset_structure),
        ("输出目录", test_output_directories),
        ("配置文件", test_config_files),
        ("依赖包", test_dependencies),
        ("集成测试", run_integration_test)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} 测试失败")
        except Exception as e:
            print(f"❌ {test_name} 测试异常: {e}")
    
    print("\n" + "=" * 50)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！可以开始运行pipeline")
        print("\n下一步:")
        print("1. 设置环境变量: export QWEN_API_KEY='your_api_key'")
        print("2. 运行pipeline: python3 scripts/smart_pdf_to_vector_pipeline.py --config scripts/pipeline_config.yaml")
        return True
    else:
        print("⚠️  部分测试失败，请检查上述问题")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 