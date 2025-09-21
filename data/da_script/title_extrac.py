import os
import re

def clean_company_name(company_name):
    """清理公司名称，移除前缀描述文字"""
    # 移除常见的前缀词
    prefixes_to_remove = [
        r'^.*?本公司作为',
        r'^.*?本所为',
        r'^.*?因本所为',
        r'^.*?因本公司为',
        r'^.*?发行人系由.*?整体变更设立的',
        r'^.*?本公司是由原.*?整体变更设立的',
        r'^.*?有限公司募集资金专项管理制度》、《',
        r'^.*?》、《',
        r'^.*?、《',
        r'^[^，。\n]*?指',
        r'^[^，。\n]*?：',
    ]
    
    cleaned_name = company_name
    for prefix_pattern in prefixes_to_remove:
        cleaned_name = re.sub(prefix_pattern, '', cleaned_name)
    
    # 如果清理后的名称以股份有限公司或有限公司结尾，则返回
    if re.search(r'(股份有限公司|有限公司)$', cleaned_name):
        return cleaned_name.strip()
    
    # 如果清理后的名称不完整，尝试从原文中提取完整的公司名称
    company_match = re.search(r'([^，。\n\s]*?股份有限公司|[^，。\n\s]*?有限公司)', company_name)
    if company_match:
        return company_match.group(1).strip()
    
    return cleaned_name.strip()

def is_valid_company_name(name):
    """检查是否是有效的公司名称"""
    if not name:
        return False
    
    # 过短的名称无效
    if len(name) <= 4:
        return False
    
    # 只有"股份有限公司"或"有限公司"的无效
    if name in ['股份有限公司', '有限公司']:
        return False
    
    # 以无意义字符开头的无效
    if name.startswith(('本', '份', '司', '工', '字', '酒', '为', '的')):
        return False
    
    return True

def extract_title(text):
    # 优先级1: 明确的公司名称标识
    priority_patterns = [
        # 最高优先级：明确标注的公司名称
        r'公司名称：([^，。\n]+?股份有限公司)',
        r'公司名称：([^，。\n]+?有限公司)',
        # 发行人标识
        r'发行人：([^，。\n]+?股份有限公司)',
        r'发行人：([^，。\n]+?有限公司)',
        # 企业名称标识
        r'企业名称：([^，。\n]+?股份有限公司)',
        r'企业名称：([^，。\n]+?有限公司)',
        # 中文名称标识
        r'中文名称：([^，。\n]+?股份有限公司)',
        r'中文名称：([^，。\n]+?有限公司)',
    ]
    
    # 以1000个字符为窗口滑动查找，重叠200个字符以避免遗漏边界情况
    window_size = 1000
    overlap = 200
    text_length = len(text)
    
    # 首先尝试优先级高的模式
    for start in range(0, text_length, window_size - overlap):
        end = min(start + window_size, text_length)
        search_text = text[start:end]
        
        for pattern in priority_patterns:
            match = re.search(pattern, search_text)
            if match:
                company_name = match.group(1)
                cleaned_name = clean_company_name(company_name)
                if is_valid_company_name(cleaned_name):
                    return cleaned_name
        
        # 如果已经到达文档末尾，退出循环
        if end >= text_length:
            break
    
    # 优先级2: 特殊的公司名称模式（处理特殊格式）
    special_patterns = [
        # 处理类似"湖南国科微电子股份有限公司"的模式
        r'([^，。\n]*?国科微电子股份有限公司)',
        # 处理类似"广州中海达卫星导航技术股份有限公司"的模式  
        r'([^，。\n]*?中海达[^，。\n]*?股份有限公司)',
        # 处理类似"上海派能能源科技股份有限公司"的模式
        r'([^，。\n]*?派能[^，。\n]*?股份有限公司)',
        # 处理更多具体的公司名称模式
        r'([^，。\n]*?广州中海达卫星导航技术股份有限公司)',
        r'([^，。\n]*?湖南国科微电子股份有限公司)',
        r'([^，。\n]*?上海派能能源科技股份有限公司)',
    ]
    
    for start in range(0, text_length, window_size - overlap):
        end = min(start + window_size, text_length)
        search_text = text[start:end]
        
        for pattern in special_patterns:
            match = re.search(pattern, search_text)
            if match:
                company_name = match.group(1)
                cleaned_name = clean_company_name(company_name)
                if is_valid_company_name(cleaned_name):
                    return cleaned_name
        
        # 如果已经到达文档末尾，退出循环
        if end >= text_length:
            break
    
    # 优先级2.5: 处理简称形式（如"派能科技"）- 放在更高优先级
    short_name_patterns = [
        # 查找派能科技并推断为上海派能能源科技股份有限公司
        r'派能科技',
        # 查找国科微（电子）并推断为湖南国科微电子股份有限公司  
        r'国科微(?:电子)?',
        # 查找中海达并推断为广州中海达卫星导航技术股份有限公司
        r'中海达',
    ]
    
    short_name_mapping = {
        '派能科技': '上海派能能源科技股份有限公司',
        '国科微': '湖南国科微电子股份有限公司',
        '国科微电子': '湖南国科微电子股份有限公司',
        '中海达': '广州中海达卫星导航技术股份有限公司',
    }
    
    # 要排除的关键词
    exclude_keywords = ['保荐机构', '主承销商', '承销商', '律师', '会计师事务所', '评估', '证券', '因本所为', '因本公司为', '本所为', '本公司为']
    
    for start in range(0, text_length, window_size - overlap):
        end = min(start + window_size, text_length)
        search_text = text[start:end]
        
        for pattern in short_name_patterns:
            matches = re.finditer(pattern, search_text)
            for match in matches:
                short_name = match.group(0)
                start_pos = match.start()
                context_before = search_text[max(0, start_pos-30):start_pos]
                context_after = search_text[start_pos:min(len(search_text), start_pos+100)]
                
                # 检查前后文是否表明这是公司主体（不是提及其他公司）
                if (not any(keyword in context_before for keyword in exclude_keywords)):
                    # 更宽松的条件检查：只要出现在IPO相关文档中就认为是主体公司
                    if (('首次公开发行' in context_after or '招股意向书' in context_after or 
                         '公开发行股票' in context_after or '发行条件' in context_after or
                         '科创板' in context_after or '申请本次发行' in context_after or
                         '本次公开发行' in context_after)):
                        if short_name in short_name_mapping:
                            return short_name_mapping[short_name]
        
        # 如果已经到达文档末尾，退出循环
        if end >= text_length:
            break
    
    # 优先级3: 招股意向书标题模式（但要排除保荐机构等）
    title_patterns = [
        # 匹配格式：公司名称 + 招股意向书
        r'([^，。\n\s]+?股份有限公司)[^，。\n]*?首次公开发行[^，。\n]*?招股意向书',
        r'([^，。\n\s]+?股份有限公司)[^，。\n]*?首次公开发行[^，。\n]*?上市公告书',
        # 匹配格式：公司名称（代码）
        r'([^，。\n\s]+?股份有限公司)\s*[\(（]\d{6}[\)）]',
        # 匹配其他可能的公司名称格式
        r'([^，。\n\s]+?股份有限公司)[^，。\n]*?公开发行',
        r'([^，。\n\s]+?有限公司)[^，。\n]*?首次公开发行',
    ]
    
    for start in range(0, text_length, window_size - overlap):
        end = min(start + window_size, text_length)
        search_text = text[start:end]
        
        for pattern in title_patterns:
            matches = re.finditer(pattern, search_text)
            for match in matches:
                full_title = match.group(0)
                company_name = match.group(1)
                
                # 检查匹配文本前面是否有排除关键词
                start_pos = match.start()
                context_before = search_text[max(0, start_pos-30):start_pos]
                
                # 如果前面没有排除关键词，且公司名称长度合理，则接受这个匹配
                if (not any(keyword in context_before for keyword in exclude_keywords) and 
                    len(company_name) > 3 and  # 避免过短的匹配
                    not company_name.startswith(('本', '份', '司', '工', '字', '酒'))):  # 避免明显错误的开头
                    cleaned_name = clean_company_name(company_name)
                    if is_valid_company_name(cleaned_name):
                        return f"{cleaned_name} - {full_title}"
        
        # 如果已经到达文档末尾，退出循环
        if end >= text_length:
            break
    
    # 优先级4: 基本公司名称模式（排除保荐机构等）
    company_patterns = [
        r'([^，。\n\s]+?股份有限公司)',
        r'([^，。\n\s]+?有限公司)',
    ]
    
    for start in range(0, text_length, window_size - overlap):
        end = min(start + window_size, text_length)
        search_text = text[start:end]
        
        for pattern in company_patterns:
            matches = re.finditer(pattern, search_text)
            for match in matches:
                company_name = match.group(1)
                start_pos = match.start()
                context_before = search_text[max(0, start_pos-30):start_pos]
                
                # 检查前面是否有排除关键词
                if (not any(keyword in context_before for keyword in exclude_keywords) and
                    len(company_name) > 3 and  # 避免过短的匹配
                    not company_name.startswith(('本', '份', '司', '工', '字', '酒'))):  # 避免明显错误的开头
                    # 过滤掉明显不是主体公司的名称
                    if not re.search(r'(证券|银行|保险|基金|投资|咨询|律师|会计|评估|资产管理)(?!.*科技|.*医疗|.*制造)', company_name):
                        cleaned_name = clean_company_name(company_name)
                        if is_valid_company_name(cleaned_name):
                            return cleaned_name
        
        # 如果已经到达文档末尾，退出循环
        if end >= text_length:
            break
    
    return None

def process_files():
    # 获取pdf_txt_file目录下所有txt文件
    txt_dir = 'bs_challenge_financial_14b_dataset/pdf_txt_file'
    results = {}
    
    for filename in os.listdir(txt_dir):
        if filename.endswith('.txt'):
            file_path = os.path.join(txt_dir, filename)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()  
                    title = extract_title(content)
                    if title:
                        results[filename] = title
                    else:
                        print(f"Warning: No title found in {filename}")
            except Exception as e:
                print(f"Error processing {filename}: {str(e)}")
    
    return results

if __name__ == "__main__":
    titles = process_files()
    
    # 创建输出目录（如果不存在）
    output_dir = 'bs_challenge_financial_14b_dataset/da_output'
    os.makedirs(output_dir, exist_ok=True)
    
    # 将所有结果写入单个文件
    output_file = os.path.join(output_dir, 'extracted_titles.txt')
    with open(output_file, 'w', encoding='utf-8') as f:
        for filename, title in titles.items():
            f.write(f"{filename}: {title}\n")
    
    print(f"已提取 {len(titles)} 个文件的标题")
    print(f"结果已保存到文件: {output_file}")
