import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastmcp import FastMCP

from almond_mcp.features.components import tools as component_tools
from almond_mcp.features.context import tools


MATCH = str(UUID(int=1))
TEXT_KEYS = [{"key": "construction_reference"}, {"key": "construction_detail"}]
FLOOR = {"source": "attributes", "key": "Floor"}
FLOOR_EMPTY = {**FLOOR, "any_of": [""]}


@pytest.mark.parametrize("filters,version,error", [
    ({"user_text": {"include": TEXT_KEYS, "include_mode": "all", "exclude": [{"key": "skip"}]}}, 9, None),
    ({"user_dictionary": {"include": [FLOOR], "exclude": [{**FLOOR, "source": "geometry"}, {"source": "geometry", "key": "Marker"}],
                          "exclude_mode": "any"}}, 9, None),
    ({"user_dictionary": {"include": [FLOOR_EMPTY]}}, 7, None),
    ({"user_text": [{"key": "construction_detail", "any_of": ["brick"]}]}, 5, None),
    ({"group": {"include": ["A", "B"], "include_mode": "all"}}, 8, None),
    ({"user_text": {"include": TEXT_KEYS}}, 9, "invalid_arguments"),
    ({"user_dictionary": {"exclude": [FLOOR], "exclude_mode": "any"}}, 9, "invalid_arguments"),
    ({"user_dictionary": {"exclude": [FLOOR_EMPTY, FLOOR], "exclude_mode": "all"}}, 9, "invalid_arguments"),
    ({"user_text": {"exclude": [TEXT_KEYS[0]]}}, 8, "unsupported_object_observation"),
])
def test_metadata_query_arguments(tmp_path, monkeypatch, call_tool, filters, version, error):
    monkeypatch.setenv("ALMOND_MODEL_PATH", str(tmp_path / "Walls.3dm"))
    requests = []

    def bridge(raw):
        request = json.loads(raw)
        requests.append(request)
        if request["type"] == "get_rhino_context":
            return json.dumps({"status": "success", "capabilities": {"object_observation": version}})
        assert request["filters"] == filters
        return json.dumps({"status": "success", "objects": [{"id": MATCH}]})

    server = FastMCP("Metadata query")
    tools.register(server, SimpleNamespace(_send_and_receive=bridge))
    result, evidence = call_tool(server, "inspect_02-get_objects", filters=filters, include_ids=True)
    if error:
        assert result.is_error and evidence["error_code"] == error
        expected = [] if error == "invalid_arguments" else ["get_rhino_context"]
        assert [request["type"] for request in requests] == expected
    else:
        assert not result.is_error
        assert evidence["objects"] == [{"id": MATCH}]



def test_intersection_review_preserves_legacy_metadata(tmp_path, monkeypatch, call_tool):
    monkeypatch.setenv("ALMOND_MODEL_PATH", str(tmp_path / "Walls.3dm"))
    ids = [MATCH, str(UUID(int=2))]
    text = [{"key": "construction_detail", "any_of": ["brick"]}]
    dictionary = {"include": [FLOOR_EMPTY]}
    review_requests = []
    pair_state = "a1" * 32

    def bridge(raw):
        request = json.loads(raw)
        if request["type"] == "get_rhino_context":
            return json.dumps({"status": "success", "capabilities": {
                "intersection_review": 2, "intersection_user_text": 1, "intersection_user_dictionary": 1}})
        if request["type"] == "get_object_intersections":
            return json.dumps({"status": "success", "pagination_complete": True, "unsupported_objects": [],
                               "pairs": [{"a": {"handle": {"object_id": ids[0]}},
                                          "b": {"handle": {"object_id": ids[1]}},
                                          "overlap": {"status": "positive_volume"},
                                          "pair_state": pair_state}]})
        assert request["type"] == "intersection_review"
        review_requests.append(request)
        return json.dumps({"status": "success", "filtered_out": True})

    server = FastMCP("Metadata review")
    component_tools.register(server, SimpleNamespace(_send_and_receive=bridge))
    result, evidence = call_tool(server, "intersect_02-resolve", object_ids=ids,
                                 user_text=text, user_dictionary=dictionary)
    assert not result.is_error and evidence["state"] == "completed"
    (request,) = review_requests
    assert request["pair_state"] == pair_state
    assert (request["a"]["object_id"], request["b"]["object_id"]) == tuple(ids)
    assert request["user_text"] == text and request["user_dictionary"] == dictionary
