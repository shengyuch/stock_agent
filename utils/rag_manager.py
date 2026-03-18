# utils/rag_manager.py
import os
from datetime import datetime
import chromadb
from chromadb.config import Settings

# 引入 LangChain 的 OpenAI Embedding 支持 (兼容所有 OpenAI 格式接口)
# 确保已安装: pip install langchain-openai
from langchain_openai import OpenAIEmbeddings

# 配置本地持久化存储
CHROMA_PATH = "./stock_agent/data/chroma_db"
os.makedirs(CHROMA_PATH, exist_ok=True)

# --- 配置 Embedding 模型 (使用你的私有 API) ---
# 从环境变量读取配置，如果没有则使用默认值作为兜底
EMBEDDING_BASE_URL = os.getenv("QWEN_EMB_BASE_URL", "http://117.50.89.227:7001/v1")
EMBEDDING_API_KEY = os.getenv("QWEN_EMB_API_KEY", "EMPTY")
EMBEDDING_MODEL_NAME = os.getenv("QWEN_EMB_MODEL_NAME", "Qwen_emb")

# 初始化 Embedding 对象
# 注意：disable_retry=True 可以加快失败时的响应速度，视情况开启
embeddings_model = OpenAIEmbeddings(
    model=EMBEDDING_MODEL_NAME,
    base_url=EMBEDDING_BASE_URL,
    api_key=EMBEDDING_API_KEY,
    # 如果服务端不支持某些特定参数，可以在这里添加额外配置，通常默认即可
    check_embedding_ctx_length=False 
)

print(f"✅ 已成功连接私有 Embedding 服务: {EMBEDDING_BASE_URL} (模型: {EMBEDDING_MODEL_NAME})")

# 初始化 Chroma 客户端
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(
    name="stock_analysis_history",
    metadata={"hnsw:space": "cosine"} # 使用余弦相似度
)

def add_to_rag(symbol: str, query: str, response: str, doc_id: str):
    """
    将一次分析记录添加到向量库
    """
    # 构建用于检索的文本内容
    content = f"股票代码: {symbol}. 用户问题: {query}. AI分析报告: {response}"
    
    try:
        # 生成向量 (调用你的私有 API)
        # embed_documents 返回的是列表的列表，取第一个元素 [0]
        embedding = embeddings_model.embed_documents([content])[0]
        
        # 存入 Chroma
        collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[content],
            metadatas=[{
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "query": query
            }]
        )
        print(f"🧠 RAG: 已索引新记录 (ID: {doc_id})")
    except Exception as e:
        print(f"❌ RAG 索引失败: {e}")
        raise e

def search_similar_history(user_query: str, n_results: int = 3) -> str:
    """
    语义搜索历史记录
    """
    try:
        # 将用户问题转化为向量
        query_embedding = embeddings_model.embed_query(user_query)
        
        # 检索
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=["documents", "metadatas"]
        )
        
        if not results['documents'] or not results['documents'][0]:
            return "未在历史记录中找到相关的语义匹配。"
        
        # 格式化输出
        output_lines = []
        for i, doc in enumerate(results['documents'][0]):
            meta = results['metadatas'][0][i]
            output_lines.append(
                f"[记录 {i+1}] 时间: {meta['timestamp'][:10]} | 股票: {meta['symbol']} | 内容摘要: {doc[:150]}..."
            )
        
        return "\n".join(output_lines)
    except Exception as e:
        return f"❌ RAG 检索出错: {e}"