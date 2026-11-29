import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastmcp import FastMCP

from almond_mcp.features.modeling import tools as modeling_tools


GUID = str(UUID(int=1))
MATERIAL = {
    "material_id": "oak", "name": "Almond Oak", "category": "wood",
    "ue_material_slot": "Oak", "base_color": [120, 90, 60],
    "metallic": 0, "roughness": 0.6, "opacity": 1,
}
LAYER_PATH = "M::wood::oak"


def assignment_server(capabilities=None):
    calls = []

    def bridge(raw, **_options):
        request = json.loads(raw)
        if request["type"] == "get_rhino_context":
            return json.dumps({"status": "success", "capabilities": capabilities or {
                "modeling_materials": 2, "material_assignment_metadata": 3, "material_layer_assignment": 1,
            }})
        calls.append(request)
        return json.dumps({"status": "success", "result": {
            "material_id": "oak", "applied_guids": [GUID], "changed_guids": [GUID],
            "metadata_attached": True, "render_material_applied": True,
            "layer_path": LAYER_PATH, "layer_action": "created", "layer_changed_guids": [GUID],
        }})

    server = FastMCP("Material assignment workflow")
    modeling_tools.register(server, SimpleNamespace(
        _send_and_receive=bridge,
        material_library=SimpleNamespace(get=lambda material_id: MATERIAL if material_id == "oak" else None),
        construction_library=SimpleNamespace(get=lambda system_id: {"render_material_ids": ["oak"]}
                                             if system_id == "wood-joist-floor" else None),
    ))
    return server, calls


@pytest.mark.parametrize("fields", [
    {}, {"construction_detail": ""}, {"construction_reference": ""},
])
def test_by_layer_with_optional_empty(call_tool, fields):
    server, calls = assignment_server()
    reply, evidence = call_tool(server, "model_01-assign_material", guids=[GUID],
                               material_id="oak", floor="", structural_role="", **fields)

    assert not reply.is_error and evidence["status"] == "success", evidence
    assert evidence["applied_guids"] == [GUID]
    assert evidence["layer_path"] == LAYER_PATH
    assert evidence["layer_action"] == "created"
    assert evidence["layer_changed_guids"] == [GUID]
    call, = calls
    for key in ("construction_detail", "construction_reference"):
        expected = f'{{ "{key}", "" }}'
        assert (expected in call["script"]) == (key in fields)


@pytest.mark.parametrize("missing", ["floor", "structural_role"])
def test_assignment_requires_floor_and_role(missing, call_tool):
    server, calls = assignment_server()
    required_fields = {"floor": "", "structural_role": ""}
    del required_fields[missing]
    reply, evidence = call_tool(server, "model_01-assign_material", guids=[GUID],
                               material_id="oak", **required_fields)
    assert reply.is_error
    assert evidence["error_code"] == "invalid_arguments"
    assert calls == []


def test_typed_reference_is_retained(call_tool):
    server, calls = assignment_server()
    reply, evidence = call_tool(server, "model_01-assign_material", guids=[GUID], material_id="oak",
                               floor="2F", structural_role="joist", construction_detail=" ",
                               construction_reference={"kind": "construction_system", "id": "wood-joist-floor"})
    assert not reply.is_error and evidence["status"] == "success", evidence
    call, = calls
    assert '{ "construction_detail", " " }' in call["script"]
    assert 'construction_system' in call["script"] and 'wood-joist-floor' in call["script"]


def test_metadata_only_flag_is_rejected(call_tool):
    server, calls = assignment_server()
    reply, evidence = call_tool(server, "model_01-assign_material", guids=[GUID], material_id="oak",
                               floor="", structural_role="", apply_render_material=False)
    assert reply.is_error and evidence["error_code"] == "invalid_arguments"
    assert calls == []


def test_old_bridge_cannot_accept_assignment(call_tool):
    server, calls = assignment_server({
        "modeling_materials": 2, "material_assignment_metadata": 2, "material_layer_assignment": 1,
    })
    _, evidence = call_tool(server, "model_01-assign_material", guids=[GUID], material_id="oak",
                           floor="", structural_role="", construction_reference="")
    assert evidence["error_code"] == "unsupported_material_assignment_metadata"
    assert evidence["mutation_state"] == "not_started"
    assert calls == []
