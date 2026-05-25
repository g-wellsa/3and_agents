"""Tests for Tool Truncation (D18)"""

import pytest
from swarm.toolkit.truncation import truncate_tool_output, read_file_chunk


class TestToolTruncation:
    """工具输出截断测试"""

    def test_no_truncation_needed(self):
        """短输出不截断"""
        output = "Short output"
        result = truncate_tool_output("test", output, max_tokens=100)
        assert result == output

    def test_truncation_occurs(self):
        """长输出截断"""
        output = "x" * 40000  # ~10000 tokens
        result = truncate_tool_output("read_file", output, max_tokens=1000)
        assert "⚠️ [截断]" in result
        assert "已截断" in result
        assert len(result) < len(output)

    def test_truncation_warning_present(self):
        """截断警告出现在返回值中"""
        output = "a" * 40000
        result = truncate_tool_output("bash", output, max_tokens=500)
        assert "工具 'bash'" in result

    def test_head_tail_keep_ratio(self):
        """头部75% + 尾部25%"""
        output = "x" * 40000
        result = truncate_tool_output("test", output, max_tokens=800)
        # 验证截断警告在中间
        warning_pos = result.find("⚠️")
        assert warning_pos > 0
        assert warning_pos < len(result) - 100


class TestReadFileChunk:
    """分块读取测试"""

    def test_read_chunk(self):
        """基本分块读取"""
        content = "\n".join(f"line {i}" for i in range(1, 201))
        chunk = read_file_chunk(content, start_line=1, end_line=50, filename="test.txt")
        assert "line 1" in chunk
        assert "line 50" in chunk
        assert "行 1-50/200" in chunk

    def test_max_100_lines(self):
        """最多读取100行"""
        content = "\n".join(f"line {i}" for i in range(1, 501))
        chunk = read_file_chunk(content, start_line=1, end_line=200, filename="big.txt")
        lines = chunk.split("\n")
        # header + 100 lines
        assert len(lines) <= 105
