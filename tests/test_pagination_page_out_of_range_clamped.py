"""paginate() must clamp an out-of-range page into the valid range.

A page far beyond total_pages produced an empty data slice with has_prev=True
and has_next=False but echoed the bogus page number, so clients couldn't tell
they had overshot. The page must clamp into [1, total_pages] (and to 1 when
there are no items) so the returned page/flags stay self-consistent.
"""

from __future__ import annotations

from core.responses import paginate


def test_page_out_of_range_clamps_to_last_page():
    items = list(range(45))  # 3 pages at page_size 20
    out = paginate(items, page=99999, page_size=20, total_items=45)

    pg = out["pagination"]
    assert pg["total_pages"] == 3
    assert pg["page"] == 3
    assert out["data"] == items[40:45]
    assert pg["has_next"] is False
    assert pg["has_prev"] is True


def test_page_below_one_clamps_to_first_page():
    items = list(range(45))
    out = paginate(items, page=0, page_size=20, total_items=45)

    pg = out["pagination"]
    assert pg["page"] == 1
    assert out["data"] == items[0:20]
    assert pg["has_prev"] is False


def test_empty_items_page_one():
    out = paginate([], page=5, page_size=20, total_items=0)
    pg = out["pagination"]
    assert pg["total_pages"] == 0
    assert pg["page"] == 1
    assert out["data"] == []
    assert pg["has_next"] is False
    assert pg["has_prev"] is False


def test_valid_page_unchanged():
    items = list(range(45))
    out = paginate(items, page=2, page_size=20, total_items=45)
    pg = out["pagination"]
    assert pg["page"] == 2
    assert out["data"] == items[20:40]
    assert pg["has_next"] is True
    assert pg["has_prev"] is True
