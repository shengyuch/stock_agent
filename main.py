from agent.stock_agent import analyze_stock

if __name__ == "__main__":
    print("📈 欢迎使用 Qwen + LangChain 股票分析智能体")
    print("支持功能：实时股价查询、新闻舆情分析、综合投资建议")
    print("示例输入：'帮我分析一下特斯拉 (TSLA) 现在的投资价值' 或 '贵州茅台 (600519.SS) 最近有什么利空消息？'")
    
    while True:
        user_input = input("\n💬 请输入分析请求 (输入 'quit' 退出): ").strip()
        if user_input.lower() in ['quit', 'exit', 'q']:
            print("👋 再见！")
            break
        
        if not user_input:
            continue
            
        print("\n🤖 智能体正在思考和分析中... (可能需要几秒至几十秒)")
        print("-" * 30)
        
        result = analyze_stock(user_input)
        
        print("-" * 30)
        print("📊 **分析报告**:\n")
        print(result)