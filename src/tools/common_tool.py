import sys
import os
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.dao.db import MySQLClient
from typing import Dict, Any, Optional, List
from src.utils.logger import get_logger
from src.tools.db_tool import check_db_info
from src.tools.file_tool import check_file_info
from src.models.general_model import GeneralModel
from src.utils import get_config
from src.prompts.select_file_prompt import SELECT_FILE_PROMPT, TITLE_INFO
import json

log = get_logger()

def finish(result: str) -> str:
    """
    Finish the task
    """
    return result   

def get_conterxt_info() -> str:
   
    dbInfo = check_db_info()
    fileInfo = check_file_info()

    return dbInfo + "\n" + fileInfo


def select_file(query: str) -> str:
    """
    Select the file, return doc id
    """
    try:
        # 获取配置管理器实例，确保使用最新的环境变量
        config_manager = get_config()
        
        # 构建state对象，参照其他模型的使用方式
        state = {
            "config": config_manager,
            "query": query
        }
        
        # 重置GeneralModel实例以确保使用新的state
        GeneralModel.reset_instance()
        # 创建GeneralModel实例
        general_model = GeneralModel.get_instance(state=state, node_name="select_file")
        
        # 准备模板变量
        template_variables = {
            "title_info": TITLE_INFO,
            "query": query
        }
        
        # 调用模型
        result = general_model.call_llm(SELECT_FILE_PROMPT, template_variables)
        
        # 解析返回结果
        final_output = result.get("final_output", "")
        log.info(f"select_file 模型返回结果: {final_output}")
        
        # 清理和提取JSON内容
        def extract_json_from_text(text: str) -> str:
            """从可能包含markdown代码块的文本中提取JSON字符串"""
            import re
            
            # 去除首尾空白
            text = text.strip()
            
            # 尝试匹配markdown代码块中的JSON
            json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
            match = re.search(json_pattern, text, re.DOTALL)
            if match:
                return match.group(1).strip()
            
            # 如果没有代码块，尝试直接提取JSON对象
            json_object_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
            match = re.search(json_object_pattern, text, re.DOTALL)
            if match:
                return match.group(0).strip()
            
            return text
        
        # 尝试解析JSON格式的结果
        try:
            # 先尝试直接解析
            result_json = json.loads(final_output)
            doc_id = result_json.get("doc_id", "")
            if doc_id:
                log.info(f"成功选择文件，doc_id: {doc_id}")
                return doc_id
        except json.JSONDecodeError:
            # 如果直接解析失败，尝试提取JSON内容再解析
            try:
                json_content = extract_json_from_text(final_output)
                log.info(f"提取的JSON内容: {json_content}")
                
                result_json = json.loads(json_content)
                doc_id = result_json.get("doc_id", "")
                if doc_id:
                    log.info(f"成功选择文件，doc_id: {doc_id}")
                    return doc_id
                else:
                    log.warning("模型返回的JSON中没有找到doc_id字段")
                    return ""
            except json.JSONDecodeError as e:
                log.error(f"解析提取的JSON内容失败: {e}, 提取内容: {json_content}")
                # 尝试从文本中提取doc_id（备用方案）
                lines = final_output.split('\n')
                for line in lines:
                    if 'doc_id' in line and ':' in line:
                        try:
                            # 简单的提取逻辑，寻找类似 "doc_id": "xxx" 的模式
                            parts = line.split(':')
                            if len(parts) >= 2:
                                doc_id = parts[1].strip().strip('"').strip("'").strip(',')
                                if doc_id and len(doc_id) == 40:  # 假设doc_id是40位hash
                                    log.info(f"从文本中提取到doc_id: {doc_id}")
                                    return doc_id
                        except Exception as extract_e:
                            log.error(f"从文本提取doc_id失败: {extract_e}")
                            continue
                return ""
            
    except Exception as e:
        log.error(f"select_file执行失败: {str(e)}")
        return ""

