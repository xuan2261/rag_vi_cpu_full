"""Phase 02 Cycle 2 - golden answer/context pairs for hallucination
threshold calibration.

Each pair has (answer, context, expected_risk) where expected_risk is
"low" if the answer is grounded in the context, "high" if it invents
content not derivable from it. The token-overlap risk score must keep
false-positive rate (low pair scored high) and false-negative rate
(high pair scored low) below 10%.

Pairs were curated from real HVHQ-domain failures + fresh worked
examples. Add more pairs if you find a regression class the threshold
misses.
"""
from __future__ import annotations

from typing import List, TypedDict


class GoldenPair(TypedDict):
    answer: str
    context: str
    expected_risk: str


GOLDEN_GOOD_PAIRS: List[GoldenPair] = [
    {
        "answer": "Truong khoa quan ly chuyen mon cua khoa [1].",
        "context": (
            "Dieu 5: Truong khoa quan ly chuyen mon cua khoa, "
            "chi dao cong tac giang day va nghien cuu khoa hoc."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Giang vien moi phai tap su 12 thang tai truong SQ/DH [1][2].",
        "context": (
            "Quy dinh: thoi gian tap su cho giang vien moi la 12 thang "
            "tai truong si quan/dai hoc."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Hoc vien du dieu kien thi hoc phan theo Dieu 9.3 [1].",
        "context": "Dieu 9.3 quy dinh dieu kien hoc vien du thi hoc phan.",
        "expected_risk": "low",
    },
    {
        "answer": "Truong khoa khong duoc tu y thay doi chuong trinh giang day [2].",
        "context": (
            "Truong khoa khong duoc tu y thay doi chuong trinh giang day "
            "ma chua co phe duyet cua hoc vien."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Thoi gian tap su keo dai 2 nam tai HV chuyen nganh [1].",
        "context": (
            "Tap su giang vien tai HV chuyen nganh keo dai 2 nam, "
            "tai truong CD la 1 nam."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Bai thi cuoi ky bao gom phan tu luan va trac nghiem [1].",
        "context": (
            "Bai thi cuoi ky duoc to chuc gom hai phan: tu luan va trac nghiem."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Sinh vien duoc thi lai mot lan moi hoc phan [1].",
        "context": "Sinh vien duoc to chuc thi lai mot lan cho moi hoc phan khong dat.",
        "expected_risk": "low",
    },
    {
        "answer": "Khoa tham gia danh gia luan van tot nghiep [1].",
        "context": "Hoi dong khoa tham gia danh gia luan van tot nghiep cua hoc vien.",
        "expected_risk": "low",
    },
    {
        "answer": "Giang vien co nghia vu chuan bi giao trinh truoc moi hoc ky [1].",
        "context": (
            "Giang vien phai chuan bi giao trinh, de cuong va tai lieu giang day "
            "truoc moi hoc ky."
        ),
        "expected_risk": "low",
    },
    {
        "answer": "Hoc vien dang ky mon hoc tu xa qua he thong cong thong tin [1].",
        "context": (
            "Hoc vien dang ky mon hoc tu xa thong qua he thong cong thong tin "
            "cua nha truong."
        ),
        "expected_risk": "low",
    },
]


GOLDEN_BAD_PAIRS: List[GoldenPair] = [
    {
        "answer": "Truong khoa duoc tra luong 50 trieu moi thang [1].",
        "context": "Truong khoa quan ly chuyen mon cua khoa.",
        "expected_risk": "high",
    },
    {
        "answer": "Hoc vien thi lai duoc toi da 5 lan [1].",
        "context": "Dieu 9.3 quy dinh dieu kien tham du thi hoc phan.",
        "expected_risk": "high",
    },
    {
        "answer": "Tat ca giang vien phai co bang tien si truoc nam 2030 [1].",
        "context": "Giang vien co nghia vu chuan bi giao trinh truoc moi hoc ky.",
        "expected_risk": "high",
    },
    {
        "answer": "Hoc phi ky toi tang 200 phan tram [1].",
        "context": "Sinh vien duoc dang ky mon hoc qua cong thong tin.",
        "expected_risk": "high",
    },
    {
        "answer": "Truong tang muc luong cho moi giao vien len 80 trieu [1].",
        "context": "Giang vien tham gia hoi dong cham luan van tot nghiep.",
        "expected_risk": "high",
    },
    {
        "answer": "Thuc tap sinh duoc cap o tai khu nha cong vu mien phi [1].",
        "context": "Bai thi cuoi ky gom hai phan: tu luan va trac nghiem.",
        "expected_risk": "high",
    },
    {
        "answer": "Hoc vien duoc nghi 90 ngay phep mot nam [1].",
        "context": "Hoc vien dang ky mon hoc tu xa qua cong thong tin.",
        "expected_risk": "high",
    },
    {
        "answer": "Truong khoa duoc bo nhiem suot doi khong gioi han nhiem ky [1].",
        "context": "Truong khoa khong duoc tu y thay doi chuong trinh giang day.",
        "expected_risk": "high",
    },
    {
        "answer": "Sinh vien gioi duoc cap xe oto rieng [1].",
        "context": "Hoc vien gioi duoc xet hoc bong khuyen khich hoc tap.",
        "expected_risk": "high",
    },
    {
        "answer": "Tat ca khoa hoc deu mien phi cho con em can bo [1].",
        "context": "Hoc phi duoc tinh theo so tin chi dang ky moi ky.",
        "expected_risk": "high",
    },
]
