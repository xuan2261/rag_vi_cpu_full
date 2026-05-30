"""Phase 04 M15 — CreateKBRequest must bound its string fields so an attacker
cannot post a multi-megabyte name/display_name/description.
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from routes.knowledge_base import CreateKBRequest


class TestCreateKBRequestLengthLimits:
    def test_name_over_max_length_rejected(self):
        with pytest.raises(ValidationError):
            CreateKBRequest(name="a" * 5000)

    def test_display_name_over_max_length_rejected(self):
        with pytest.raises(ValidationError):
            CreateKBRequest(name="ok", display_name="d" * 5000)

    def test_description_over_max_length_rejected(self):
        with pytest.raises(ValidationError):
            CreateKBRequest(name="ok", description="x" * 50000)

    def test_normal_values_accepted(self):
        req = CreateKBRequest(
            name="my-kb", display_name="My KB", description="A small description"
        )
        assert req.name == "my-kb"
