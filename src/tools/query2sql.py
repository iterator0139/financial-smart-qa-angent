from src.utils.logger import get_logger
from src.models.query2sql_model import Query2SQLModel, Query2SQLState
from src.config import ConfigManager
import json

config_manager = ConfigManager()
log = get_logger()

def query_to_sql(query: str) -> str:
    """
    Query the DB to SQL
    """
    log.info(f"[DEBUG] query_to_sql: {query}")
    state = Query2SQLState(query=query,
                           config=config_manager,
                           query2sql_model=config_manager.get("api.qwen.query2sql_model"))

    model = Query2SQLModel.get_instance(state, "query2sql")
    # 传入query作为模板变量覆盖，确保每次调用都使用新的query
    result = model.call_llm(template_variables_override={"query": query})
    log.info(f"[DEBUG] query_to_sql result: {result}")
    return parse_sql_result(result["final_output"])

def parse_sql_result(result: str) -> str:
    """
    Parse the SQL result by looking for FINAL SQL: identifier
    """ 
    import re
    
    # 清理结果：移除重复的FINAL SQL:标识符
    cleaned_result = result
    # 移除重复的FINAL SQL:标识符，只保留最后一个
    final_sql_matches = list(re.finditer(r'FINAL SQL:', cleaned_result, re.IGNORECASE))
    if len(final_sql_matches) > 1:
        # 保留最后一个FINAL SQL:，移除之前的
        last_match = final_sql_matches[-1]
        cleaned_result = cleaned_result[last_match.start():]
    
    # 查找FINAL SQL:标识符 - 尝试多种模式
    patterns_to_try = [
        # 模式1：匹配到下一个大写字母或段落结束
        r'FINAL SQL:\s*(.*?)(?=\n\n|\n[A-Z]|$)',
        # 模式2：匹配到文件末尾
        r'FINAL SQL:\s*(.*)',
        # 模式3：匹配到分号结束
        r'FINAL SQL:\s*(.*?;)',
        # 模式4：匹配到LIMIT 1结束
        r'FINAL SQL:\s*(.*?LIMIT\s+1)',
    ]
    
    for pattern in patterns_to_try:
        match = re.search(pattern, cleaned_result, re.DOTALL | re.IGNORECASE)
        if match:
            sql_content = match.group(1).strip()
            # 清理SQL内容，移除可能的重复
            sql_content = re.sub(r'FINAL SQL:\s*', '', sql_content, flags=re.IGNORECASE)
            # 清理SQL，修复反引号问题
            sql_content = clean_sql_statement(sql_content)
            log.info(f"[DEBUG] query_to_sql parsed SQL: {sql_content}")
            return sql_content
    
    # 如果没有找到FINAL SQL标识符，尝试其他可能的模式
    # 1. 尝试查找以SELECT、WITH、WITH RECURSIVE开头的SQL语句
    sql_patterns = [
        r'(SELECT\s+.*?)(?=\n\n|\n[A-Z]|$)',
        r'(WITH\s+.*?)(?=\n\n|\n[A-Z]|$)',
        r'(WITH RECURSIVE\s+.*?)(?=\n\n|\n[A-Z]|$)'
    ]
    
    # 对于WITH语句，需要特殊处理，因为它可能包含多个SELECT
    with_pattern = r'(WITH\s+.*?)(?=\n\n|\n[A-Z]|$)'
    with_match = re.search(with_pattern, cleaned_result, re.DOTALL | re.IGNORECASE)
    if with_match:
        # 查找完整的WITH语句，包括后续的SELECT
        full_with_pattern = r'(WITH\s+.*?SELECT\s+.*?)(?=\n\n|\n[A-Z]|$)'
        full_with_match = re.search(full_with_pattern, cleaned_result, re.DOTALL | re.IGNORECASE)
        if full_with_match:
            sql_content = full_with_match.group(1).strip()
            # 清理SQL，修复反引号问题
            sql_content = clean_sql_statement(sql_content)
            log.info(f"[DEBUG] query_to_sql fallback SQL (WITH): {sql_content}")
            return sql_content
    
    for pattern in sql_patterns:
        match = re.search(pattern, cleaned_result, re.DOTALL | re.IGNORECASE)
        if match:
            sql_content = match.group(1).strip()
            # 清理SQL，修复反引号问题
            sql_content = clean_sql_statement(sql_content)
            log.info(f"[DEBUG] query_to_sql fallback SQL: {sql_content}")
            return sql_content
    
    # 如果都找不到，检查是否包含解释性文本，尝试提取其中的SQL片段
    if "SELECT" in cleaned_result or "WITH" in cleaned_result:
        # 尝试提取包含SQL关键字的片段
        sql_fragments = re.findall(r'([A-Z]+\s+.*?)(?=\n\n|\n[A-Z]|$)', cleaned_result, re.DOTALL | re.IGNORECASE)
        for fragment in sql_fragments:
            if re.search(r'\b(SELECT|WITH|FROM|WHERE|GROUP BY|ORDER BY|LIMIT)\b', fragment, re.IGNORECASE):
                # 清理SQL，修复反引号问题
                fragment = clean_sql_statement(fragment.strip())
                log.info(f"[DEBUG] query_to_sql extracted SQL fragment: {fragment}")
                return fragment
    
    # 如果都找不到，记录错误并抛出异常
    log.error(f"[ERROR] Failed to parse SQL from result: {result}")
    raise ValueError("Failed to parse SQL from model response")

def clean_sql_statement(sql: str) -> str:
    """
    清理SQL语句，修复反引号和其他语法问题
    """
    import re
    
    # 移除多余的换行符和空格
    sql = re.sub(r'\n+', ' ', sql)
    sql = re.sub(r'\s+', ' ', sql)
    sql = sql.strip()
    
    # 修复反引号问题：确保字段名和表名的反引号正确
    # 1. 移除多余的反引号
    sql = re.sub(r'`{3,}', '`', sql)  # 移除3个或更多连续的反引号
    
    # 2. 确保字段名和表名的反引号配对
    # 对于包含空格或特殊字符的字段名，确保有反引号
    field_patterns = [
        (r'`?股票代码`?', '`股票代码`'),
        (r'`?收盘价\(元\)`?', '`收盘价(元)`'),
        (r'`?昨收盘\(元\)`?', '`昨收盘(元)`'),
        (r'`?涨跌幅`?', '`涨跌幅`'),
        (r'`?交易日`?', '`交易日`'),
        (r'`?A股票日行情表`?', '`A股票日行情表`'),
        (r'`?A股公司行业划分表`?', '`A股公司行业划分表`'),
        (r'`?行业划分标准`?', '`行业划分标准`'),
        (r'`?一级行业名称`?', '`一级行业名称`'),
    ]
    
    for pattern, replacement in field_patterns:
        sql = re.sub(pattern, replacement, sql, flags=re.IGNORECASE)
    
    # 3. 移除SQL末尾的多余字符
    sql = re.sub(r'[;}]+$', ';', sql)
    
    # 4. 确保SQL以分号结尾
    if not sql.endswith(';'):
        sql += ';'
    
    return sql
