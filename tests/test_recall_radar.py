import importlib.util
import json
import sys
import types
from pathlib import Path


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_contract_path = (
    Path(__file__).resolve().parents[1]
    / "contracts"
    / "recall_radar.py"
)

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _spec = importlib.util.spec_from_file_location(
        "recall_radar_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


def _payload():
    return {
        "meta": {
            "last_updated": "2026-12-02",
            "results": {
                "skip": 0,
                "limit": 1,
                "total": 764,
            },
        },
        "results": [
            {
                "recall_number": "H-0018-2027",
                "report_date": "20260930",
                "classification": "Class III",
                "recalling_firm": "Unilever North America Supply Chain Company, LLC",
                "product_description": "Reese's Crunchy Peanut Ice Cream Bar",
                "reason_for_recall": (
                    "Inaccurate Nutrition Facts information listed on product"
                ),
                "status": "Ongoing",
                "country": "United States",
                "distribution_pattern": "US distribution",
            }
        ],
    }


def test_clean_keyword_trims_and_collapses_whitespace():
    assert _contract._clean_keyword("  peanut   butter ") == "peanut butter"


def test_clean_keyword_rejects_empty_long_and_unsafe_terms():
    for value in ("", "x" * 41, "milk&toxin", 'peanut" OR *'):
        try:
            _contract._clean_keyword(value)
        except _UserError:
            pass
        else:
            raise AssertionError(f"Expected invalid query to be rejected: {value!r}")


def test_extract_recall_parses_matching_latest_record():
    result = _contract._extract_recall(
        json.dumps(_payload()),
        "peanut",
    )

    assert result["status"] == "FOUND"
    assert result["keyword"] == "peanut"
    assert result["results_total"] == 764
    assert result["recall_number"] == "H-0018-2027"
    assert result["report_date"] == "20260930"
    assert result["recall_status"] == "Ongoing"
    assert result["reason_for_recall"] == (
        "Inaccurate Nutrition Facts information listed on product"
    )


def test_extract_recall_handles_no_matches_error():
    payload = {"error": {"message": "No matches found!"}}

    result = _contract._extract_recall(
        json.dumps(payload),
        "xyz",
    )

    assert result == {
        "status": "NO_MATCH",
        "keyword": "xyz",
    }


def test_extract_recall_handles_zero_total():
    payload = {
        "meta": {
            "last_updated": "2026-12-02",
            "results": {"total": 0},
        },
        "results": [],
    }

    result = _contract._extract_recall(
        json.dumps(payload),
        "xyz",
    )

    assert result["status"] == "NO_MATCH"
    assert result["results_total"] == 0


def test_extract_recall_rejects_bad_report_date():
    payload = _payload()
    payload["results"][0]["report_date"] = "2026-09-30"

    assert _contract._extract_recall(
        json.dumps(payload),
        "peanut",
    ) is None


def test_extract_recall_rejects_missing_required_field():
    payload = _payload()
    del payload["results"][0]["reason_for_recall"]

    assert _contract._extract_recall(
        json.dumps(payload),
        "peanut",
    ) is None


def test_extract_recall_rejects_invalid_last_updated_date():
    payload = _payload()
    payload["meta"]["last_updated"] = "yesterday"

    assert _contract._extract_recall(
        json.dumps(payload),
        "peanut",
    ) is None


def test_extract_recall_rejects_wrong_json_shapes():
    assert _contract._extract_recall("[]", "peanut") is None
    assert _contract._extract_recall(
        json.dumps({"meta": {}, "results": {}}),
        "peanut",
    ) is None


def test_extract_recall_rejects_malformed_json():
    assert _contract._extract_recall(
        "{bad json",
        "peanut",
    ) is None


def test_extract_recall_rejects_oversized_response():
    assert _contract._extract_recall(
        "x" * 24001,
        "peanut",
    ) is None
