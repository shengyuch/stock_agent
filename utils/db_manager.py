# utils/db_manager.py
import sqlite3
import json
import os
from datetime import datetime
from typing import List, Dict, Optional
# 在 utils/db_manager.py 底部添加
from utils.rag_manager import add_to_rag
import uuid

# 修改 save_analysis_log 函数
def save_analysis_log(symbol: str, query: str, response: str, price: Optional[float] = None, pe: Optional[float] = None):
    """保存一次分析记录 (同时写入 SQLite 和 向量库)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    doc_id = str(uuid.uuid4()) # 生成唯一 ID
    
    # ... (原有的 SQLite 插入代码保持不变) ...
    tags = "neutral"
    if "买入" in response or "上涨" in response: tags = "bullish"
    elif "卖出" in response or "下跌" in response: tags = "bearish"
    
    cursor.execute('''
        INSERT INTO analysis_logs (id, timestamp, stock_symbol, user_query, ai_response, snapshot_price, snapshot_pe, tags)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (doc_id, datetime.now().isoformat(), symbol.upper(), query, response, price, pe, tags))
    
    conn.commit()
    conn.close()
    
    # 【新增】同步写入向量数据库
    try:
        add_to_rag(symbol, query, response, doc_id)
    except Exception as e:
        print(f"⚠️ RAG 索引失败: {e}")

DB_PATH = "./stock_agent/data/stock_analysis_log.db"

def init_db():
    """初始化数据库，创建表结构"""
    # 确保目录存在
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analysis_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            stock_symbol TEXT,
            user_query TEXT NOT NULL,
            ai_response TEXT NOT NULL,
            snapshot_price REAL,
            snapshot_pe REAL,
            tags TEXT
        )
    ''')
    
    # 创建索引以加速搜索
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_symbol ON analysis_logs(stock_symbol)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_time ON analysis_logs(timestamp)')
    
    conn.commit()
    conn.close()
    print(f"✅ 数据库已初始化: {DB_PATH}")

def save_analysis_log(symbol: str, query: str, response: str, price: Optional[float] = None, pe: Optional[float] = None):
    """保存一次分析记录"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 简单提取标签 (例如：买入，卖出，观望)
    tags = "neutral"
    if "买入" in response or "上涨" in response: tags = "bullish"
    elif "卖出" in response or "下跌" in response: tags = "bearish"
    
    cursor.execute('''
        INSERT INTO analysis_logs (timestamp, stock_symbol, user_query, ai_response, snapshot_price, snapshot_pe, tags)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (datetime.now().isoformat(), symbol.upper(), query, response, price, pe, tags))
    
    conn.commit()
    conn.close()

def search_history(symbol: Optional[str] = None, limit: int = 3) -> str:
    """
    查询历史记录工具。
    返回最近几条关于该股票的分析摘要。
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    if symbol:
        cursor.execute('''
            SELECT timestamp, user_query, ai_response, snapshot_price 
            FROM analysis_logs 
            WHERE stock_symbol = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (symbol.upper(), limit))
    else:
        cursor.execute('''
            SELECT timestamp, stock_symbol, user_query, ai_response 
            FROM analysis_logs 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return "未找到相关的历史分析记录。"
    
    results = []
    for row in rows:
        if symbol:
            # 格式：时间 | 问题 | 结论摘要 | 当时股价
            summary = row[2][:50] + "..." if len(row[2]) > 50 else row[2]
            results.append(f"- [{row[0]}] 问:{summary} | 当时股价:${row[3]}")
        else:
            results.append(f"- [{row[0]}] {row[1]}: {row[2][:50]}...")
            
    return "\n".join(results)

# 初始化时运行一次
if __name__ == "__main__":
    init_db()