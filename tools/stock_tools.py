import yfinance as yf
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import Tool
from datetime import datetime
# tools/stock_tools.py
from langchain.tools import tool
import yfinance as yf
from duckduckgo_search import DDGS
from utils.db_manager import search_history  # 导入新函数
from utils.rag_manager import search_similar_history

@tool
def get_stock_price(symbol: str) -> str:
    """获取当前股票价格和基本市盈率。输入应为股票代码 (如 'AAPL', '600519.SS')"""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.fast_info
        # 兼容不同版本 yfinance
        current_price = info.get('lastPrice', info.get('regularMarketPrice', 0))
        pe = info.get('trailingPE', 0)
        return f"股票: {symbol}, 当前价格: ${current_price:.2f}, 市盈率 (PE): {pe}"
    except Exception as e:
        return f"获取失败: {str(e)}"

@tool
def search_stock_news(query: str) -> str:
    """搜索最新的股票相关新闻。输入应为包含股票名称或代码的搜索词"""
    try:
        results = []
        ddg = DDGS()
        # 限制结果为 5 条
        for r in ddg.text(query, max_results=5):
            results.append(f"标题: {r['title']}\n来源: {r['body'][:100]}...\n链接: {r['href']}")
        return "\n\n".join(results)
    except Exception as e:
        return f"新闻搜索失败: {str(e)}"



@tool
def search_history_rag(query: str) -> str:
    """
    语义搜索历史分析报告。
    适用于模糊查询，例如：“上次哪只股票被推荐买入？”、“关于特斯拉过去的观点”。
    输入是自然语言问题，不需要股票代码。
    """
    return search_similar_history(user_query=query, n_results=3)

# 更新工具列表，移除旧的 check_past_analysis 或保留两者
tools = [get_stock_price, search_stock_news, search_history_rag]

# 初始化搜索工具
search_run = DuckDuckGoSearchRun()

def get_stock_price_info(symbol: str) -> str:
    """
    获取股票的实时价格、涨跌幅、市盈率和市值。
    输入: 股票代码 (例如: AAPL, 600519.SS)
    """
    try:
        ticker = yf.Ticker(symbol)
        # 获取快速信息
        info = ticker.fast_info
        hist = ticker.history(period="1d")
        
        if hist.empty:
            return f"无法找到股票代码: {symbol}，请检查代码是否正确 (A股请用 .SS 或 .SZ 后缀)"

        current_price = hist['Close'].iloc[-1]
        prev_close = info.previous_close
        
        # 计算涨跌幅
        change_percent = ((current_price - prev_close) / prev_close) * 100
        
        # 获取基本面数据 (可能为 None)
        pe_ratio = info.get('trailing_pe', 'N/A')
        market_cap = info.get('market_cap', 'N/A')
        
        # 格式化输出
        report = f"""
        [股票数据报告 - {symbol}]
        当前价格: ${current_price:.2f}
        昨日收盘: ${prev_close:.2f}
        涨跌幅: {change_percent:.2f}%
        市盈率 (P/E): {pe_ratio}
        总市值: {market_cap}
        数据时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}
        """
        return report
    except Exception as e:
        return f"获取股票数据失败: {str(e)}"

def get_stock_news(query: str) -> str:
    """
    搜索关于某只股票的最新新闻和市场分析。
    输入: 搜索关键词 (例如: "Tesla stock news", "比亚迪 最新财报")
    """
    try:
        # 限制搜索结果长度，避免 token 溢出
        results = search_run.run(query)
        return f"[新闻资讯]:\n{results}"
    except Exception as e:
        return f"搜索新闻失败: {str(e)}"

# 定义 LangChain Tool 对象
tools = [
    Tool(
        name="StockPriceLookup",
        func=get_stock_price_info,
        description="查询特定股票代码的实时价格、涨跌幅、P/E 和市值。输入必须是股票代码 (如 AAPL, 600519.SS)。"
    ),
    Tool(
        name="StockNewsSearch",
        func=get_stock_news,
        description="搜索特定股票或公司的最新新闻、市场情绪和分析师评论。输入可以是公司名或股票代码加关键词。"
    )
]