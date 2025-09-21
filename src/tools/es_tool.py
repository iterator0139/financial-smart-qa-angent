from src.dao.es import ESClient
from src.utils.logger import get_logger
from typing import List, Dict, Any, Optional

log = get_logger()

def search_es(query: str, filters: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Search the ES index
    """
    es_client = ESClient()
    result = es_client.search_documents(query, size=5, filters=filters)
    hits = result['hits']['hits']
    return parse_es_result(hits)

def parse_es_result(result: List[Dict[str, Any]]) -> str:
    """
    解析ES查询结果
    """
    output = ""
    index = 0
    for hit in result:
        output += f"第{index}个结果的内容: {hit['_source']['content']}\n"
        output += f"第{index}个结果的文件名: {hit['_source']['file_name']}\n"
        index += 1
    return output