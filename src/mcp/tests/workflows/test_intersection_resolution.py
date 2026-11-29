import base64
import io
import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastmcp import FastMCP
from PIL import Image

from almond_mcp.features.components import tools


def guid(number):
    return str(UUID(int=number))


CUTTER = {"object_id": guid(1), "path": [guid(3), guid(4)]}
TARGET = {"object_id": guid(2), "path": []}
OTHER_INSTANCE = {"object_id": guid(5), "path": CUTTER["path"]}
BEFORE = "1" * 64
AFTER = "2" * 64


@pytest.mark.parametrize("recheck", ["null", "other_occurrence", "other_instance", "changed", "zero", "missing", "old_target_geometry"])
def test_block_cutter_recheck(tmp_path, monkeypatch, call_tool, recheck):
    monkeypatch.setenv("ALMOND_MODEL_PATH", str(tmp_path / "Atrium.3dm"))
    monkeypatch.setenv("ALMOND_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("ALMOND_ARTIFACT_DIR", "design")
    raster = io.BytesIO()
    Image.new("RGB", (1280, 504)).save(raster, format="PNG")
    picture = {"data": base64.b64encode(raster.getvalue()).decode(), "mime_type": "image/png",
               "width": 1280, "height": 504}
    cut = []
    confirmations = []
    receipt = {"edited": True, "keep_id": CUTTER["object_id"], "trim_id": TARGET["object_id"],
               "previous_geometry_crc": 21, "geometry_crc": 22}

    def pair_row(candidate, state, overlap):
        a, b = (TARGET, candidate) if cut else (candidate, TARGET)
        crc = 22 if cut and recheck != "old_target_geometry" else 21
        return {"a": {"handle": a, "geometry_crc": crc if a == TARGET else 7},
                "b": {"handle": b, "geometry_crc": crc if b == TARGET else 7},
                "pair_state": state, "overlap": overlap}

    def bridge(raw):
        request = json.loads(raw)
        match request["type"]:
            case "get_rhino_context":
                return json.dumps({"status": "success", "capabilities": {"intersection_review": 2}})
            case "intersection_review":
                return json.dumps({"status": "success", "image": picture, "pair_state": BEFORE,
                                   "objects": [{"number": 1, "handle": CUTTER}, {"number": 2, "handle": TARGET}]})
            case "intersection_resolve":
                cut.append(request)
                candidate = CUTTER
                state = AFTER
                overlap = {"status": "unknown", "reason": "BooleanIntersection returned null.",
                           "failure_code": "boolean_intersection_null"}
                if recheck == "other_occurrence":
                    candidate = {"object_id": CUTTER["object_id"], "path": [guid(3), guid(6)]}
                elif recheck == "other_instance":
                    candidate = OTHER_INSTANCE
                elif recheck == "changed":
                    state = "3" * 64
                elif recheck == "zero":
                    overlap = {"status": "zero_volume", "volume_model_units3": 0}
                # Reported operand order can reverse after replacement.
                pair = pair_row(candidate, state, overlap)
                confirmations.append(pair)
                if recheck == "missing":
                    return json.dumps({"status": "success", "result": receipt})
                return json.dumps({"status": "success", "result": {**receipt, "recheck_pair_state": AFTER},
                                   "recheck": pair})
            case "get_object_intersections":
                if cut and recheck != "zero":
                    pytest.fail("The missing or failed exact recheck must be reported before a new scope scan.")
                pair = confirmations[0] if cut else pair_row(CUTTER, BEFORE, {"status": "positive_volume"})
                return json.dumps({"status": "success", "pairs": [pair], "unsupported_objects": [],
                                   "pagination_complete": True})
        pytest.fail(f"Unexpected native operation: {request}")

    server = FastMCP("Intersection resolution")
    tools.register(server, SimpleNamespace(_send_and_receive=bridge))
    review, comparison = call_tool(server, "intersect_02-resolve",
                                   object_ids=[CUTTER["object_id"], TARGET["object_id"], OTHER_INSTANCE["object_id"]],
                                   include_block=True)
    assert not review.is_error
    review_id = comparison["review_id"]

    rejected, evidence = call_tool(server, "intersect_02-resolve", review_id=review_id, choice=1)
    assert rejected.is_error and evidence["error_code"] == "unsupported_block_subtraction"
    assert not cut

    output, evidence = call_tool(server, "intersect_02-resolve", review_id=review_id, choice=2)
    attempt, = cut
    assert attempt["keep"] == CUTTER and attempt["trim"] == TARGET and attempt["pair_state"] == BEFORE
    assert evidence["previous_result"]["status"] == "resolved"
    assert evidence["previous_result"]["geometry_crc"] == 22
    if recheck == "zero":
        assert not output.is_error and evidence["state"] == "completed"
    elif recheck == "null":
        assert output.is_error and evidence["failed_pairs"] == confirmations
        assert evidence["error_code"] == "intersection_recheck_failed"
        assert "inspect_02-get_objects" in evidence["next_step_guide"]
        assert CUTTER["object_id"] in evidence["next_step_guide"]
        assert TARGET["object_id"] in evidence["next_step_guide"]
    else:
        assert output.is_error and evidence["failed_pairs"] is None
        assert evidence["error_code"] == "intersection_recheck_unconfirmed"
        assert evidence["requires_reconciliation"]
    repeated, _ = call_tool(server, "intersect_02-resolve", review_id=review_id, choice=2)
    assert repeated.is_error and len(cut) == 1


@pytest.mark.parametrize("defect", ["legacy_bridge", "missing_query_state", "missing_comparison_state"])
def test_unbound_comparison_cannot_authorize_cut(tmp_path, monkeypatch, call_tool, defect):
    monkeypatch.setenv("ALMOND_MODEL_PATH", str(tmp_path / "Atrium.3dm"))
    calls = []

    def bridge(raw):
        operation = json.loads(raw)["type"]
        calls.append(operation)
        match operation:
            case "get_rhino_context":
                version = 1 if defect == "legacy_bridge" else 2
                return json.dumps({"status": "success", "capabilities": {"intersection_review": version}})
            case "get_object_intersections":
                pair = {"a": {"handle": CUTTER}, "b": {"handle": TARGET}, "overlap": {"status": "positive_volume"}}
                if defect != "missing_query_state":
                    pair["pair_state"] = BEFORE
                return json.dumps({"status": "success", "pairs": [pair], "unsupported_objects": [],
                                   "pagination_complete": True})
            case "intersection_review":
                raster = io.BytesIO()
                Image.new("RGB", (1280, 504)).save(raster, format="PNG")
                picture = {"data": base64.b64encode(raster.getvalue()).decode(), "mime_type": "image/png",
                           "width": 1280, "height": 504}
                return json.dumps({"status": "success", "image": picture,
                                   "objects": [{"number": 1, "handle": CUTTER}, {"number": 2, "handle": TARGET}]})
        pytest.fail(f"Unexpected native operation: {operation}")

    server = FastMCP("Intersection resolution")
    tools.register(server, SimpleNamespace(_send_and_receive=bridge))
    reply, evidence = call_tool(server, "intersect_02-resolve",
                                object_ids=[CUTTER["object_id"], TARGET["object_id"]], include_block=True)

    assert reply.is_error and "review_id" not in evidence
    assert "intersection_resolve" not in calls
    if defect == "legacy_bridge":
        assert calls == ["get_rhino_context"]
        assert "intersection_review>=2" in evidence["message"]
    elif defect == "missing_query_state":
        assert "intersection_review" not in calls
        assert evidence["failed_pairs"][0]["overlap"]["status"] == "positive_volume"
    else:
        assert evidence["error_code"] == "invalid_intersection_comparison"
