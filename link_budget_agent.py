# link_budget_agent.py
import math
import asyncio
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

# 配置本地 Ollama 模型
provider = OpenAIProvider(
    api_key='ollama',
    base_url='http://localhost:11434/v1'
)
model = OpenAIChatModel('qwen3:0.6b', provider=provider)

# 创建 Agent
agent = Agent(
    model,
    system_prompt="""你是一个无线通信链路预算分析专家。
    当用户提供通信系统参数时，你需要：
    1. 首先计算路径损耗
    2. 然后计算接收功率
    3. 最后判断链路是否可行并给出调制建议
    请一步一步使用工具进行计算，不要跳过任何步骤。
    最终给出清晰的分析结论。
    """
)

# ========== 正确的工具注册方式 ==========
# 注意：每个工具函数的第一个参数必须是 RunContext
# 即使不使用它，也要声明

@agent.tool
async def calculate_free_space_path_loss(
    ctx: RunContext[None],  # 第一个参数必须是 RunContext
    freq_mhz: float, 
    distance_km: float
) -> str:
    """
    计算自由空间路径损耗 FSPL (dB)
    
    参数:
        freq_mhz: 频率 (MHz)
        distance_km: 距离 (km)
    """
    fspl = 20 * math.log10(distance_km) + 20 * math.log10(freq_mhz) + 32.44
    result = round(fspl, 2)
    return f"路径损耗 = {result} dB"

@agent.tool
async def calculate_received_power(
    ctx: RunContext[None],  # 第一个参数必须是 RunContext
    tx_power_dbm: float, 
    tx_gain_dbi: float, 
    rx_gain_dbi: float,
    path_loss_db: float,
    cable_loss_db: float = 2.0
) -> str:
    """
    计算接收功率 Prx (dBm)
    
    参数:
        tx_power_dbm: 发射功率 (dBm)
        tx_gain_dbi: 发射天线增益 (dBi)
        rx_gain_dbi: 接收天线增益 (dBi)
        path_loss_db: 路径损耗 (dB)
        cable_loss_db: 线缆和接头损耗 (dB)，默认2dB
    """
    prx = tx_power_dbm + tx_gain_dbi + rx_gain_dbi - path_loss_db - cable_loss_db
    result = round(prx, 2)
    return f"接收功率 = {result} dBm"

@agent.tool
async def check_link_feasibility(
    ctx: RunContext[None],  # 第一个参数必须是 RunContext
    received_power_dbm: float,
    rx_sensitivity_dbm: float,
    fade_margin_db: float = 10.0
) -> str:
    """
    判断链路是否可行，并给出调制方式建议
    
    参数:
        received_power_dbm: 接收功率 (dBm)
        rx_sensitivity_dbm: 接收机灵敏度 (dBm)
        fade_margin_db: 要求的衰落余量 (dB)，默认10dB
    """
    margin = received_power_dbm - rx_sensitivity_dbm
    is_feasible = margin >= fade_margin_db
    
    # 根据余量推荐调制方式
    if margin >= 25:
        modulation = "64-QAM (高速传输)"
        bit_rate = "高 (6 bits/symbol)"
    elif margin >= 15:
        modulation = "16-QAM (中高速)"
        bit_rate = "中 (4 bits/symbol)"
    elif margin >= 10:
        modulation = "QPSK (标准)"
        bit_rate = "低 (2 bits/symbol)"
    elif margin >= 5:
        modulation = "BPSK (鲁棒)"
        bit_rate = "最低 (1 bit/symbol)"
    else:
        modulation = "链路不可用，需要增加发射功率或天线增益"
        bit_rate = "N/A"
    
    status = "✅ 链路可行" if is_feasible else "❌ 链路不可行"
    
    result = f"""
{status}
- 链路余量: {round(margin, 2)} dB (要求 ≥ {fade_margin_db} dB)
- 推荐调制方式: {modulation}
- 数据速率: {bit_rate}
"""
    return result

# ========== 运行主程序 ==========
async def main():
    user_query = """
    请帮我分析以下无线通信链路的可行性：
    
    - 工作频率: 868 MHz
    - 通信距离: 5 km
    - 发射功率: 20 dBm
    - 发射天线增益: 3 dBi
    - 接收天线增益: 2 dBi
    - 接收机灵敏度: -110 dBm
    - 线缆损耗: 2 dB
    - 要求衰落余量: 10 dB
    
    请按照以下步骤计算：
    1. 使用 calculate_free_space_path_loss 工具计算路径损耗
    2. 使用 calculate_received_power 工具计算接收功率
    3. 使用 check_link_feasibility 工具判断链路可行性
    
    最后给出综合分析结论。
    """
    
    print("=" * 60)
    print("链路预算分析 Agent")
    print("=" * 60)
    print(f"\n用户输入:\n{user_query}\n")
    print("-" * 60)
    print("Agent 分析结果:\n")
    
    # 运行 Agent
    result = await agent.run(user_query)
    print(result.data)
    print("\n" + "=" * 60)

if __name__ == "__main__":
    asyncio.run(main())