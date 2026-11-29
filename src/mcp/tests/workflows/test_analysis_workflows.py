from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastmcp import FastMCP

from almond_mcp.features.structure.tools import register
from almond_mcp.retrieval_store import AlmondStore


VALIDATE = "analysis_02-validate_structure"
VISUALIZE = "analysis_03-visualize_structure"
EXPORT = "analysis_04-export_structural_report"
BEAM_ID = str(UUID(int=1))
SECOND_MEMBER_ID = str(UUID(int=2))


def analysis_server(database, bridge):
    server = FastMCP("Analysis workflow")
    register(server, SimpleNamespace(retrieval_store=AlmondStore(database), _send_and_receive=bridge))
    return server


def test_cantilever_report(tmp_path, call_tool):
    database = tmp_path / "project.sqlite3"
    length_m, breadth_m, depth_m = 2.0, 0.3, 0.5
    elasticity_kn_m2, tip_load_kn = 33_000_000, 1.0  # C30/37 in kN and m.
    model = {
        "status": "ok", "strict_native": True, "shells": 0, "tolerance_m": 0.001,
        "max_member_span_m": length_m, "max_span_m": length_m, "anchor_points": [[0, 0, 0]],
        "members": [{"source_guids": [BEAM_ID], "points": [[0, 0, 0], [length_m, 0, 0]],
                     "section": {"shape": "solid_rectangle", "width": breadth_m, "height": depth_m}}],
    }

    def bridge(raw, **_options):
        request = json.loads(raw)
        assert request["type"] == "structure_model" and request["guids"] == [BEAM_ID]
        return json.dumps(model)

    _, result = call_tool(analysis_server(database, bridge), VALIDATE, guids=[BEAM_ID],
                          engine="native", load_kn=tip_load_kn, material="Concrete", self_weight=False,
                          stability="off", structure_type="canopy", detail=True)
    assert result["status"] == "indicative" and result["passed"] is None
    assert result["execution_status"] == "completed" and result["review_status"] == "partial_pass"
    # Euler–Bernoulli displacement of a fixed cantilever with a tip load, in mm.
    inertia_m4 = breadth_m * depth_m**3 / 12
    expected_mm = 1000 * tip_load_kn * length_m**3 / (3 * elasticity_kn_m2 * inertia_m4)
    assert result["results"]["max_deflection_mm"] == pytest.approx(expected_mm, abs=0.0005)
    checks = {check["id"]: check for check in result["checks"]}
    assert checks["deflection"]["status"] == "pass" and checks["deflection"]["unit"] == "mm"
    assert checks["deflection"]["value"] == pytest.approx(expected_mm, abs=0.0005)
    assert checks["deflection"]["limit"] == pytest.approx(8)
    assert checks["capacity"]["status"] == "unreviewed" and "EN 1992" in checks["capacity"]["reason"]
    assert checks["stability"]["status"] == "unreviewed"
    assert result["supports"][0]["sls"]["Fz"] == pytest.approx(tip_load_kn)
    assert result["members"][0]["source_guids"] == [BEAM_ID]
    assert isinstance(result["run_id"], int)

    run, = AlmondStore(database).list_validation_runs()
    assert run["result"]["passed"] is None
    assert run["analysis"]["inputs"]["model"] == model
    assert run["request"]["self_weight"] is False

    def unavailable_bridge(*_args, **_options):
        pytest.fail("Persisted analysis must export without asking Rhino for geometry")

    report = tmp_path / "cantilever.md"
    _, output = call_tool(analysis_server(database, unavailable_bridge), EXPORT, path=str(report))
    assert output["status"] == "success" and output["runs"] == 1
    markdown = report.read_text(encoding="utf-8")
    assert f"### Run {result['run_id']} — canopy, native (PARTIAL PASS)" in markdown
    assert "deflection: PASS" in markdown and "capacity: UNREVIEWED" in markdown and "EN 1992" in markdown

    second_load_kn = 3.0
    _, second = call_tool(analysis_server(database, bridge), VALIDATE, guids=[BEAM_ID],
                          engine="native", load_kn=second_load_kn, material="Concrete", self_weight=False,
                          stability="off", structure_type="canopy", detail=True)
    assert second["run_id"] > result["run_id"]
    assert second["supports"][0]["sls"]["Fz"] == pytest.approx(second_load_kn)

    export_server = analysis_server(database, unavailable_bridge)
    for wanted, load_kn, other in ((result, tip_load_kn, second), (second, second_load_kn, result)):
        _, output = call_tool(export_server, EXPORT, path=str(report), run_id=wanted["run_id"])
        assert output["status"] == "success" and output["runs"] == 1
        markdown = report.read_text(encoding="utf-8")
        assert f"### Run {wanted['run_id']} —" in markdown
        assert f"### Run {other['run_id']} —" not in markdown
        assert f"load {load_kn:.1f} kN" in markdown

    _, output = call_tool(export_server, EXPORT, path=str(report), limit=1)
    assert output["status"] == "success" and output["runs"] == 1
    latest = report.read_text(encoding="utf-8")
    assert f"### Run {second['run_id']} —" in latest
    assert f"### Run {result['run_id']} —" not in latest

    missing_id = second["run_id"] + 1
    _, output = call_tool(export_server, EXPORT, path=str(report), run_id=missing_id)
    assert output["status"] == "error" and str(missing_id) in output["message"]
    assert report.read_text(encoding="utf-8") == latest


@pytest.mark.parametrize(
    ("structure_type", "anchors", "axes", "force", "expected"),
    [
        ("truss", [[-1, 0, 0], [1, 0, 0]], [[[-1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 0, 1]]],
         "n_compression_kn", 10.607),
        ("frame", [[0, 0, 0]], [[[0, 0, 0], [2, 0, 0]], [[2, 0, 0], [2, 1, 0]]], "t_max_knm", 7.5),
    ],
)
def test_member_design_forces(tmp_path, call_tool, structure_type, anchors, axes, force, expected):
    guids = [BEAM_ID, SECOND_MEMBER_ID]
    # A symmetric 45° truss splits the factored load over its struts.
    # The offset cantilever transfers half the factored load at a 1 m lever arm.
    members = [{"source_guids": [guid], "points": axis,
                "section": {"shape": "solid_rectangle", "width": 0.3, "height": 0.5}}
               for guid, axis in zip(guids, axes, strict=True)]
    if structure_type == "truss":
        for member in members:
            member["release"] = "pinned"
    model = {"status": "ok", "strict_native": True, "shells": 0, "anchor_points": anchors, "members": members}
    server = analysis_server(tmp_path / "project.sqlite3", lambda *_args, **_options: json.dumps(model))
    _, result = call_tool(server, VALIDATE, guids=guids, engine="native", load_kn=10, self_weight=False,
                          stability="off", structure_type=structure_type, detail=True)
    member = result["members"][0]
    assert member[force] == pytest.approx(expected, abs=0.001)
    assert member["n_tension_kn"] == 0
    assert member["section"] and member["governing_check"] and member["governing_combination"]


def test_invalid_model_has_no_run(tmp_path, call_tool):
    database = tmp_path / "project.sqlite3"

    def bridge(raw, **_options):
        assert json.loads(raw)["type"] == "structure_model"
        return json.dumps({"status": "ok", "strict_native": True, "members": []})

    server = analysis_server(database, bridge)
    _, result = call_tool(server, VALIDATE, guids=[BEAM_ID], engine="native")
    assert result["status"] == "error"
    assert "run_id" not in result
    assert AlmondStore(database).list_validation_runs() == []
    report = tmp_path / "invalid.md"
    assert call_tool(server, EXPORT, path=str(report))[1]["status"] == "error"
    assert not report.exists()


@pytest.mark.parametrize("tool", [VALIDATE, VISUALIZE])
@pytest.mark.parametrize("reason", ["missing", "unsupported", "unconvertible"])
def test_bad_input_does_not_analyse_the_other_members(tmp_path, call_tool, tool, reason):
    database = tmp_path / "project.sqlite3"
    issues = [{"guid": SECOND_MEMBER_ID, "reason": reason, "message": f"Object is {reason}."}]

    def bridge(raw, **_options):
        assert json.loads(raw) == {"type": "structure_model", "guids": [BEAM_ID, SECOND_MEMBER_ID], "strict_native": True}
        return json.dumps({"status": "error", "error_code": "invalid_structure_inputs",
                           "message": "Some objects cannot be analysed.", "invalid_objects": issues})

    server = analysis_server(database, bridge)
    _, result = call_tool(server, tool, guids=[BEAM_ID, SECOND_MEMBER_ID], engine="auto")
    assert result["status"] == "error" and result["execution_status"] == "failed"
    assert result["invalid_objects"] == issues and "run_id" not in result
    assert AlmondStore(database).list_validation_runs() == []


def test_auto_preserves_shell_only_fallback_but_native_reports_issue(tmp_path, call_tool):
    issue = {"guid": BEAM_ID, "reason": "unsupported", "message": "This object needs shell analysis."}

    def bridge(raw, **_options):
        request = json.loads(raw)
        if request["type"] == "structure_model":
            return json.dumps({"status": "error", "error_code": "invalid_structure_inputs", "message": issue["message"],
                               "invalid_objects": [issue], "can_fallback_to_karamba": True})
        assert request["type"] == "validate"
        return json.dumps({"status": "pass", "passed": True, "results": {"analysis_method": "api"}})

    server = analysis_server(tmp_path / "project.sqlite3", bridge)
    explicit, native = call_tool(server, VALIDATE, guids=[BEAM_ID], engine="native")
    assert explicit.is_error and native["invalid_objects"] == [issue]
    _, fallback = call_tool(server, VALIDATE, guids=[BEAM_ID], engine="auto")
    assert fallback["results"]["analysis_method"] == "api"
    assert any("Fell back" in warning for warning in fallback["warnings"])


def test_explicit_support_must_reach_an_analysis_node(tmp_path, call_tool):
    model = {"status": "ok", "strict_native": True, "tolerance_m": 0.001,
             "members": [{"source_guids": [BEAM_ID], "points": [[0, 0, 0], [2, 0, 0]]}],
             "anchor_guids": [SECOND_MEMBER_ID], "anchor_points": [[0, 1, 0]]}
    server = analysis_server(tmp_path / "project.sqlite3", lambda *_args, **_options: json.dumps(model))

    for tool in (VALIDATE, VISUALIZE):
        _, result = call_tool(server, tool, guids=[BEAM_ID, SECOND_MEMBER_ID], engine="native")
        assert result["status"] == "error" and "run_id" not in result
        [issue] = result["invalid_objects"]
        assert issue["guid"] == SECOND_MEMBER_ID and issue["reason"] == "unconvertible"
        assert "nearest node" in issue["message"]


def test_response_overlay_and_report_share_counts_precision_and_verdict(tmp_path, call_tool):
    # One authored curve split into two solver elements, with a separate support GUID.
    model = {
        "status": "ok", "strict_native": True, "input_object_count": 2, "member_count": 1, "shells": 0,
        "max_member_span_m": 2, "max_span_m": 2,
        "anchor_guids": [SECOND_MEMBER_ID], "anchor_points": [[0, 0, 0]],
        "members": [
            {"source_guids": [BEAM_ID], "points": [[0, 0, 0], [1, 0, 0]],
             "section": {"shape": "solid_rectangle", "width": 0.3, "height": 0.5}},
            {"source_guids": [BEAM_ID], "points": [[1, 0, 0], [2, 0, 0]],
             "section": {"shape": "solid_rectangle", "width": 0.3, "height": 0.5}},
        ],
    }
    draw_commands = []

    def bridge(raw, **_options):
        request = json.loads(raw)
        if request["type"] == "structure_model":
            return json.dumps(model)
        assert request["type"] == "structure_draw"
        draw_commands.append(request)
        return json.dumps({"status": "pass", "analysis_method": "native", "overlay_id": "test-overlay"})

    server = analysis_server(tmp_path / "project.sqlite3", bridge)
    args = dict(guids=[BEAM_ID, SECOND_MEMBER_ID], engine="native", load_kn=0.001, material="Concrete",
                self_weight=False, stability="off")
    _, run = call_tool(server, VALIDATE, **args)
    _, drawing = call_tool(server, VISUALIZE, **args)
    counts = {"input_objects": 2, "members": 1, "supports": 1, "solver_elements": 2}
    assert run["counts"] == drawing["counts"] == draw_commands[0]["result"]["counts"] == counts
    physical_mm = run["results"]["max_deflection_mm"]
    assert 0 < physical_mm < 0.001
    assert drawing["max_displacement_mm"] == draw_commands[0]["result"]["max_displacement_mm"] == physical_mm
    assert drawing["checks"] == run["checks"]
    assert draw_commands[0]["review_status"] == drawing["review_status"] == run["review_status"] == "partial_pass"
    assert drawing["status"] == "indicative" and drawing["passed"] is None

    report = tmp_path / "model.md"
    assert call_tool(server, EXPORT, path=str(report))[1]["status"] == "success"
    markdown = report.read_text(encoding="utf-8")
    assert f"{physical_mm:.6g}" in markdown
    assert "| 2 | 1 | 1 | 2 | PARTIAL PASS |" in markdown


def test_failed_history_write_has_no_run_id(tmp_path, call_tool):
    database = tmp_path / "project.sqlite3"

    def bridge(raw, **_options):
        assert json.loads(raw)["type"] == "validate"
        return json.dumps({"status": "indicative", "run_id": 42})

    server = analysis_server(database, bridge)
    # Force the real store to reject the write after analysis completes.
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("""
            CREATE TRIGGER reject_validation_run BEFORE INSERT ON validation_runs
            BEGIN SELECT RAISE(ABORT, 'History unavailable'); END
        """)

    _, result = call_tool(server, VALIDATE, guids=[BEAM_ID], engine="karamba")
    assert result["status"] == "indicative"
    assert "run_id" not in result

    report = tmp_path / "unstored.md"
    _, output = call_tool(server, EXPORT, path=str(report))
    assert output["status"] == "error"
    assert not report.exists()


def test_display_only_requires_an_overlay_owned_by_the_session(tmp_path, call_tool):
    def bridge(*_args, **_options):
        pytest.fail("An unrecognized overlay must not be updated")

    server = analysis_server(tmp_path / "project.sqlite3", bridge)
    transport, result = call_tool(server, VISUALIZE, reanalyze=False)
    assert transport.is_error and result["error_code"] == "overlay_changed"


@pytest.mark.parametrize(("load_kn", "expected"), [(1, "partial_pass"), (1000, "fail")])
def test_replay_in_a_new_session_preserves_the_saved_result(tmp_path, call_tool, load_kn, expected):
    model = {"status": "ok", "strict_native": True, "input_object_count": 2, "member_count": 1,
             "anchor_guids": [SECOND_MEMBER_ID], "anchor_points": [[0, 0, 0]], "max_member_span_m": 2,
             "members": [{"source_guids": [BEAM_ID], "points": [[0, 0, 0], [2, 0, 0]],
                          "section": {"shape": "solid_rectangle", "width": 0.3, "height": 0.5}}]}
    database = tmp_path / "project.sqlite3"
    validating = analysis_server(database, lambda *_args, **_options: json.dumps(model))
    _, run = call_tool(validating, VALIDATE, guids=[BEAM_ID, SECOND_MEMBER_ID], engine="native", material="Concrete",
                       self_weight=False, load_kn=load_kn, stability="off")
    assert run["review_status"] == expected
    overlay_id = "saved-overlay"
    calls = []

    def bridge(raw, **_options):
        request = json.loads(raw)
        calls.append(request)
        if request.get("clear"):
            return json.dumps({"status": "cleared"})
        assert request["type"] == "structure_draw"
        if request.get("expected_overlay_id") and request["expected_overlay_id"] != overlay_id:
            return json.dumps({"status": "error", "error_code": "overlay_changed", "message": "Overlay was replaced."})
        return json.dumps({"status": "pass", "analysis_method": "native", "overlay_id": overlay_id, "scale": request.get("scale", 1)})

    replaying = analysis_server(database, bridge)
    _, replay = call_tool(replaying, VISUALIZE, run_id=run["run_id"], color_by="utilization")
    assert replay["run_id"] == run["run_id"] and replay["review_status"] == expected
    assert replay["max_displacement_mm"] == run["results"]["max_deflection_mm"]
    assert replay["checks"] == run["checks"] and replay["passed"] == run["passed"]
    assert calls[0]["load_kn"] == load_kn and calls[0]["material"] == "Concrete"
    assert calls[0]["result"]["elements"][0]["source_guids"] == [BEAM_ID]

    _, updated = call_tool(replaying, VISUALIZE, reanalyze=False, scale=42)
    assert updated["scale"] == 42 and updated["run_id"] == run["run_id"] and updated["review_status"] == expected
    assert calls[-1] == {"scale": 42, "type": "structure_draw", "expected_overlay_id": overlay_id}

    call_tool(replaying, VISUALIZE, reanalyze=False, scale=None)
    assert calls[-1] == {"scale": None, "type": "structure_draw", "expected_overlay_id": overlay_id}

    overlay_id = "an-overlapping-session-result"
    transport, rejected = call_tool(replaying, VISUALIZE, reanalyze=False, scale=18)
    assert transport.is_error and rejected["error_code"] == "overlay_changed" and "run_id" not in rejected

    assert call_tool(replaying, VISUALIZE, run_id=run["run_id"])[1]["run_id"] == run["run_id"]
    assert call_tool(replaying, VISUALIZE, clear=True)[1]["status"] == "cleared"
    assert call_tool(replaying, VISUALIZE, reanalyze=False)[1]["status"] == "error"
    assert call_tool(replaying, VISUALIZE, run_id=run["run_id"], guids=[BEAM_ID])[1]["status"] == "error"
    assert call_tool(replaying, VISUALIZE, run_id=run["run_id"] + 1)[1]["status"] == "error"
    assert len(AlmondStore(database).list_validation_runs()) == 1


def test_incomplete_legacy_run_remains_exportable_with_unknown_counts(tmp_path, call_tool):
    database = tmp_path / "project.sqlite3"
    run_id = AlmondStore(database).record_validation_run({}, {"status": "indicative", "verdict": "Original verdict",
        "results": {"analysis_method": "native", "max_deflection_mm": 0.021}}, [BEAM_ID, SECOND_MEMBER_ID])
    server = analysis_server(database, lambda *_args, **_options: pytest.fail("Legacy history must not query Rhino"))
    report = tmp_path / "historical.md"

    transport, result = call_tool(server, VISUALIZE, run_id=run_id)
    assert transport.is_error and result["error_code"] == "run_not_replayable"

    assert call_tool(server, EXPORT, path=str(report), run_id=run_id)[1]["status"] == "success"
    markdown = report.read_text(encoding="utf-8")
    assert "0.021" in markdown and "Original verdict" in markdown
    assert "| 2 | — | — | — | INDICATIVE |" in markdown


def test_replay_keeps_recorded_buckling_factor_across_uls_cases(tmp_path, call_tool):
    # The two ULS combinations require refinement of different compression members.
    anchors = [[0, 0, 0], [3, 0, 0]]
    supports = [str(UUID(int=3)), str(UUID(int=4))]
    members = [BEAM_ID, SECOND_MEMBER_ID]
    model = {
        "status": "ok", "strict_native": True, "input_object_count": 4, "member_count": 2,
        "anchor_guids": supports, "anchor_points": anchors, "max_member_span_m": 2,
        "members": [{"source_guids": [guid], "points": [base, [base[0], 0, 2]],
                     "section": {"shape": "solid_rectangle", "width": width, "height": width}}
                    for base, guid, width in zip(anchors, members, [0.25, 0.013], strict=True)],
    }
    database = tmp_path / "project.sqlite3"
    validating = analysis_server(database, lambda *_args, **_options: json.dumps(model))
    _, run = call_tool(validating, VALIDATE, guids=members + supports, engine="native", load_kn=0.07,
                       material="Steel", uls_combination="6.10ab")
    [stored] = AlmondStore(database).list_validation_runs(run_id=run["run_id"])
    factors = stored["result"]["results"]["stability"]["alpha_cr"]
    assert factors == {"ULS 6.10a": pytest.approx(6.436, abs=0.002), "ULS 6.10b": pytest.approx(4.978, abs=0.002)}

    def bridge(raw, **_options):
        request = json.loads(raw)
        assert request["type"] == "structure_draw" and request["buckling_alpha"] == factors["ULS 6.10a"]
        return json.dumps({"status": "pass", "analysis_method": "native", "overlay_id": "buckling-overlay"})

    _, drawing = call_tool(analysis_server(database, bridge), VISUALIZE, run_id=run["run_id"], view="buckling")
    assert drawing["buckling"] == {"alpha_cr": factors["ULS 6.10a"], "combination": "ULS 6.10a"}
    assert drawing["review_status"] == run["review_status"]
    assert "max_displacement_mm" not in drawing
