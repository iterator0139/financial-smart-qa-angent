import sqlite3

conn = sqlite3.connect('bs_challenge_financial_14b_dataset/dataset/博金杯比赛数据.db')
cursor = conn.cursor()

# 创建输出文件
output_file = 'bs_challenge_financial_14b_dataset/db_schema.txt'
with open(output_file, 'w', encoding='utf-8') as f:
    # 获取所有表名
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]

    # 获取每个表结构
    for table in tables:
        f.write(f"\n{table} 表结构:\n")
        cursor.execute(f"PRAGMA table_info({table})")
        columns = cursor.fetchall()
        for col in columns:
            f.write(f"{col[1]} ({col[2]}) {'PK' if col[5] > 0 else ''}\n")

conn.close()
print(f"表结构信息已保存到文件: {output_file}")