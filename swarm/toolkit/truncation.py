"""
Tool Output Truncation (D18) — 工具返回值物理截断
防止 read_file 读大文件撑爆上下文窗口
"""

import logging

logger = logging.getLogger(__name__)

# 默认阈值 (可配置)
DEFAULT_TOOL_MAX_TOKENS = 8000

# 简化版 Token 计算 (字符数 / 4 作为估算)
def _estimate_tokens(text: str) -> int:
    """快速估算 Token 数 (1 Token ≈ 4 字符)"""
    return len(text) // 4


def truncate_tool_output(
    tool_name: str,
    output: str,
    max_tokens: int = DEFAULT_TOOL_MAX_TOKENS,
) -> str:
    """
    截断工具返回值，防止撑爆上下文窗口
    策略: 头部 75% + 尾部保留 25%，中间用警告替代
    确保输出始终比输入短
    """
    token_count = _estimate_tokens(output)
    if token_count <= max_tokens:
        return output

    # 警告文本
    warning = (
        f"\n⚠️ [截断] 工具 '{tool_name}' 输出 {token_count} Token, "
        f"超过 {max_tokens} Token 限制, 已截断 {token_count - max_tokens} Token。"
    )

    # 目标输出长度: 原始长度的 80%
    target_len = int(len(output) * 0.80)
    content_len = max(target_len - len(warning), 200)

    head_chars = max(int(content_len * 0.75), 100)
    tail_chars = max(content_len - head_chars, 50)

    head = output[:head_chars]
    tail = output[-tail_chars:] if len(output) > head_chars + tail_chars else ""

    result = head + warning + tail
    logger.warning(f"Tool '{tool_name}' output truncated: {token_count} → {max_tokens} tokens")
    return result


def read_file_chunk(
    content: str,
    start_line: int = 1,
    end_line: int = 100,
    filename: str = "",
) -> str:
    """
    分块读取文件内容
    每次最多读取 100 行 (D18 约束)
    """
    lines = content.split("\n")
    max_lines = 100

    # 确保不超过 100 行
    if end_line - start_line > max_lines:
        end_line = start_line + max_lines

    chunk = lines[start_line - 1:end_line]
    total_lines = len(lines)

    header = f"📄 {filename}  行 {start_line}-{min(end_line, total_lines)}/{total_lines}\n"
    header += "=" * 60 + "\n"

    return header + "\n".join(chunk)
