import os
import re

def extract_title(text):
    # 尝试匹配完整的标题模式
    patterns = [
        # 匹配格式：公司名称 + 招股意向书
        r'([^，。\n]+?股份有限公司)[^，。\n]*?首次公开发行[^，。\n]*?招股意向书',
        r'([^，。\n]+?股份有限公司)[^，。\n]*?首次公开发行[^，。\n]*?上市公告书',
        # 匹配格式：公司名称（代码）
        r'([^，。\n]+?股份有限公司)\s*[\(（]\d{6}[\)）]',
        # 匹配其他可能的公司名称格式
        r'([^，。\n]+?股份有限公司)[^，。\n]*?公开发行',
        r'([^，。\n]+?有限公司)[^，。\n]*?首次公开发行',
    ]
    
    # 在文本开始的前1000个字符中查找（标题通常在文档开头）
    search_text = text[:1000]
    
    for pattern in patterns:
        match = re.search(pattern, search_text)
        if match:
            # 返回完整匹配的文本，这样可以得到更完整的标题信息
            full_title = match.group(0)
            company_name = match.group(1)
            return f"{company_name} - {full_title}"
    
    # 如果上述模式都没匹配到，尝试至少提取公司名称
    company_patterns = [
        r'([^，。\n]+?股份有限公司)',
        r'([^，。\n]+?有限公司)',
    ]
    
    for pattern in company_patterns:
        match = re.search(pattern, search_text)
        if match:
            return match.group(1)
    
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
