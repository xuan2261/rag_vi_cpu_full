import pytest
import os

class TestRAGAccuracyPhase3:
    def test_qwen3_prompt_contains_anti_hallucination_rules(self):
        with open("system_prompt_qwen3.txt", "r", encoding="utf-8") as f:
            content = f.read()
        assert "BẮT BUỘC PHÂN CHIA ĐỐI TƯỢNG" in content, "Missing bullet point formatting rule"
        assert "CHỈ trích xuất các câu văn định nghĩa điều kiện" in content, "Missing anti-hallucination condition rule"

    def test_v6_prompt_contains_anti_hallucination_rules(self):
        with open("system_prompt_vi_v6.txt", "r", encoding="utf-8") as f:
            content = f.read()
        assert "BẮT BUỘC PHÂN CHIA ĐỐI TƯỢNG" in content, "Missing bullet point formatting rule"
        assert "CHỈ trích xuất các câu văn định nghĩa điều kiện" in content, "Missing anti-hallucination condition rule"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
