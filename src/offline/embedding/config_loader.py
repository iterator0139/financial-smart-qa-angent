"""
配置加载器

用于加载和合并配置文件
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ConfigLoader:
    """配置加载器"""
    
    def __init__(self, config_dir: str = "src/conf"):
        """
        初始化配置加载器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
        self.config_cache = {}
        
        logger.info(f"初始化配置加载器，配置目录: {config_dir}")
    
    def load_config(self, config_name: str) -> Dict[str, Any]:
        """
        加载指定配置文件
        
        Args:
            config_name: 配置文件名（不含扩展名）
            
        Returns:
            配置字典
        """
        # 检查缓存
        if config_name in self.config_cache:
            return self.config_cache[config_name]
        
        # 尝试加载配置文件
        config_file = self.config_dir / f"{config_name}.yaml"
        
        if not config_file.exists():
            logger.warning(f"配置文件不存在: {config_file}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 处理环境变量
            config = self._process_environment_variables(config)
            
            # 缓存配置
            self.config_cache[config_name] = config
            
            logger.info(f"成功加载配置文件: {config_name}")
            return config
            
        except Exception as e:
            logger.error(f"加载配置文件失败 {config_name}: {str(e)}")
            return {}
    
    def load_embedding_config(self) -> Dict[str, Any]:
        """
        加载embedding相关配置
        
        Returns:
            embedding配置字典
        """
        # 加载embedding专用配置
        embedding_config = self.load_config("config")
        
        logger.info("成功加载embedding配置")
        return embedding_config
    
    def _process_environment_variables(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理配置中的环境变量
        
        Args:
            config: 原始配置
            
        Returns:
            处理后的配置
        """
        if isinstance(config, dict):
            processed_config = {}
            for key, value in config.items():
                if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                    # 提取环境变量名
                    env_var = value[2:-1]
                    env_value = os.getenv(env_var)
                    if env_value is not None:
                        processed_config[key] = env_value
                        logger.debug(f"环境变量替换: {key} = {env_var} -> {env_value}")
                    else:
                        processed_config[key] = value
                        logger.warning(f"环境变量未设置: {env_var}")
                elif isinstance(value, dict):
                    processed_config[key] = self._process_environment_variables(value)
                elif isinstance(value, list):
                    processed_config[key] = [
                        self._process_environment_variables(item) if isinstance(item, dict) else item
                        for item in value
                    ]
                else:
                    processed_config[key] = value
            return processed_config
        else:
            return config
    
    def _merge_configs(self, base_config: Dict[str, Any], override_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        合并配置，override_config会覆盖base_config中的相同键
        
        Args:
            base_config: 基础配置
            override_config: 覆盖配置
            
        Returns:
            合并后的配置
        """
        merged = base_config.copy()
        
        for key, value in override_config.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                merged[key] = self._merge_configs(merged[key], value)
            else:
                merged[key] = value
        
        return merged
    
    def get_aliyun_config(self) -> Dict[str, Any]:
        """
        获取阿里云相关配置
        
        Returns:
            阿里云配置字典
        """
        config = self.load_embedding_config()
        return config.get("api", {}).get("aliyun", {})
    
    def get_embedding_config(self) -> Dict[str, Any]:
        """
        获取embedding处理配置
        
        Returns:
            embedding处理配置字典
        """
        config = self.load_embedding_config()
        return config.get("embedding", {})
    
    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        验证配置的有效性
        
        Args:
            config: 配置字典
            
        Returns:
            验证结果
        """
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        # 检查必需配置
        required_fields = {
            "api.aliyun.api_key": "阿里云API密钥",
            "embedding.batch_size": "批处理大小",
            "embedding.max_text_length": "最大文本长度"
        }
        
        for field_path, field_name in required_fields.items():
            value = self._get_nested_value(config, field_path)
            if value is None:
                validation_result["valid"] = False
                validation_result["errors"].append(f"缺少必需配置: {field_name}")
        
        # 检查API密钥
        api_key = self._get_nested_value(config, "api.aliyun.api_key")
        if api_key and api_key.startswith("${") and api_key.endswith("}"):
            env_var = api_key[2:-1]
            if not os.getenv(env_var):
                validation_result["valid"] = False
                validation_result["errors"].append(f"环境变量未设置: {env_var}")
        
        # 检查数值范围
        batch_size = self._get_nested_value(config, "embedding.batch_size")
        if batch_size and (not isinstance(batch_size, int) or batch_size <= 0):
            validation_result["warnings"].append("批处理大小应该是正整数")
        
        max_length = self._get_nested_value(config, "embedding.max_text_length")
        if max_length and (not isinstance(max_length, int) or max_length <= 0):
            validation_result["warnings"].append("最大文本长度应该是正整数")
        
        logger.info(f"配置验证完成: {validation_result}")
        return validation_result
    
    def _get_nested_value(self, config: Dict[str, Any], field_path: str) -> Any:
        """
        获取嵌套配置值
        
        Args:
            config: 配置字典
            field_path: 字段路径，用点分隔
            
        Returns:
            字段值
        """
        keys = field_path.split(".")
        value = config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value
    
    def reload_config(self, config_name: str) -> Dict[str, Any]:
        """
        重新加载配置文件
        
        Args:
            config_name: 配置文件名
            
        Returns:
            配置字典
        """
        # 清除缓存
        if config_name in self.config_cache:
            del self.config_cache[config_name]
        
        # 重新加载
        return self.load_config(config_name)
    
    def get_config_info(self) -> Dict[str, Any]:
        """
        获取配置信息摘要
        
        Returns:
            配置信息字典
        """
        config_files = list(self.config_dir.glob("*.yaml"))
        
        info = {
            "config_dir": str(self.config_dir),
            "config_files": [f.name for f in config_files],
            "cached_configs": list(self.config_cache.keys()),
            "environment_vars": {
                "QWEN_API_KEY": os.getenv("QWEN_API_KEY", "未设置")
            }
        }
        
        return info 