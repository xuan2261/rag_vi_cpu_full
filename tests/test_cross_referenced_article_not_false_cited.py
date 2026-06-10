"""Cross-referenced articles quoted from passage TEXT must not be flagged.

Hallucination detection only scanned passage article METADATA (the article a
chunk belongs to). When a passage body cross-references another article (e.g.
"…được quy định tại Điều 12") and the answer quotes that reference, the article
appeared nowhere in metadata and was flagged as hallucinated. Article numbers
that appear in the passage text must also be accepted.

Genuinely hallucinated articles (absent from BOTH metadata and text) must still
be flagged.
"""

from __future__ import annotations

from core.validation.citation_check import validate_article_references


def test_cross_referenced_article_in_text_not_flagged():
    answer = "Theo Điều 5, trường hợp này áp dụng Điều 12 [1]."
    passages_articles = ["Điều 5. Phạm vi áp dụng"]
    passages_text = ["Điều 5 quy định rằng các trường hợp này được áp dụng theo Điều 12."]

    result = validate_article_references(
        answer, passages_articles, passages_text=passages_text
    )
    assert result["valid"], f"cross-referenced Điều 12 wrongly flagged: {result}"
    assert result["hallucinated"] == []


def test_genuinely_hallucinated_article_still_flagged():
    answer = "Được miễn theo Điều 85 [1]."
    passages_articles = ["Điều 7. Các trường hợp được miễn"]
    passages_text = ["Điều 7 quy định các trường hợp được miễn, không nhắc tới điều nào khác."]

    result = validate_article_references(
        answer, passages_articles, passages_text=passages_text
    )
    assert not result["valid"]
    assert "Điều 85" in result["hallucinated"]


def test_backward_compatible_without_passages_text():
    answer = "Theo Điều 7 [1]."
    result = validate_article_references(answer, ["Điều 7. Miễn"])
    assert result["valid"]
