"""Tests for TaskRouter (D17)"""

import pytest
from swarm.route_engine.router import TaskRouter, TaskTypeConfig, RouteResult


class TestTaskRouter:
    """任务路由识别测试"""

    def setup_method(self):
        self.router = TaskRouter()
        self.router.register(TaskTypeConfig(
            name="intelligence",
            phrases=["市场调研", "行业分析"],
            regexes=[r"调研.*趋势"],
            keywords=["调研", "情报", "市场", "趋势"],
            agent="vanguard-s",
            route_type="direct",
        ))
        self.router.register(TaskTypeConfig(
            name="web_development",
            phrases=["生成网页", "创建网站"],
            keywords=["网页", "HTML", "网站"],
            agent="ironclad",
            route_type="direct",
        ))
        self.router.register(TaskTypeConfig(
            name="research_then_web",
            phrases=["调研并生成网页"],
            route_type="chain",
            chain_steps=[
                {"agent": "vanguard-s", "task_type": "intelligence"},
                {"agent": "ironclad", "task_type": "web_development"},
            ],
        ))
        self.router.register(TaskTypeConfig(
            name="simple_qa",
            keywords=["什么是", "为什么"],
            agent="origin-x",
            route_type="direct",
        ))

    def test_phrase_match(self):
        """精确短语匹配 (最高优先级 10分)"""
        result = self.router.route("帮我做市场调研")
        assert result.matched_type == "intelligence"
        assert result.route_type == "direct"
        assert result.dispatch_to == "vanguard-s"
        assert result.score >= 10.0

    def test_regex_match(self):
        """正则匹配 (5分)"""
        result = self.router.route("调研AI趋势报告")
        assert result.matched_type == "intelligence"
        assert result.score >= 5.0

    def test_keyword_match(self):
        """关键词匹配 (1分)"""
        result = self.router.route("帮我生成一个网页")
        assert result.matched_type == "web_development"
        assert result.dispatch_to == "ironclad"

    def test_chain_route(self):
        """链式路由"""
        result = self.router.route("调研并生成网页")
        assert result.route_type == "chain"
        assert len(result.chain_steps) == 2

    def test_fallback_to_simple_qa(self):
        """fallback: 无法识别时默认 Origin-X 处理"""
        result = self.router.route("今天天气怎么样")
        assert result.matched_type == "simple_qa"

    def test_longest_match_priority(self):
        """最长匹配优先"""
        result = self.router.route("行业分析报告")
        # "行业分析" (phrase 10分) + "分析" (keyword 0.5分)
        assert result.matched_type == "intelligence"

    def test_multiple_match_highest_score(self):
        """多类型匹配取最高分"""
        # 同时匹配 intelligence (关键词) 和 web_development (关键词)
        # intelligence 有更多匹配项，应该得分更高
        result = self.router.route("调研市场趋势")
        assert result.matched_type == "intelligence"

    def test_empty_request_fallback(self):
        """空请求 fallback"""
        result = self.router.route("")
        assert result.matched_type == "simple_qa"
