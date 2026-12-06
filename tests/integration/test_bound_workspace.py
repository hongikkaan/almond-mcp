"""Exercise shared Plan records and separate capture folders across bound workers."""
import asyncio
import base64
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path

from bound_server_fixture import LAYOUT, METADATA_IDS, NAMED_VIEW
from render_tool_declarations import ROOT, open_stdio, stdio_parameters


CAPTURE_SIZE = 128
FULL_SCALE = 100
PLAN_GOAL = "Review the entrance"
STEP_HANDOFF = {
    "takeaways": r"Z:\review\entrance",
    "design_rationale": "Consult the section first.\nCheck the stair landing.",
}


async def call(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    assert not result.is_error, result.content
    text = result.content[0].text
    value = json.loads(text)
    if name in {"plan_02-create", "plan_05-get", "plan_12-update", "inspect_03-get_document_context"}:
        assert result.structured_content == {"result": text}
    else:
        assert result.structured_content == value
    assert value.get("status") != "error", value
    return value


async def start_plan(client, model, folder):
    created = await call(client, "plan_02-create", request={
        "target": "plan", "title": model, "goal": PLAN_GOAL,
    })
    plan_id = created["plan"]["plan_id"]
    return plan_id, await call(client, "plan_03-execute_looping", plan_id=plan_id, artifact_name=folder)


async def select_step(client, plan_id, loop):
    step = {"plan_id": plan_id, "loop_no": loop["loop_no"], "step_id": loop["next_step_id"]}
    await call(client, "plan_10-set_working", **step)
    return step


async def assert_scripts(client, model, artifact, **routing):
    user_data = {"reference": r"Z:\catalog\A.3dm", "nested": [{"object_id": "custom"}]}
    for tool, field in (("script_01-run_project_python", "code"), ("script_02-run_rhino", "script")):
        receipt = await client.call_tool(tool, {**routing, field: json.dumps(user_data)})
        assert not receipt.is_error, receipt.content
        body = json.loads(receipt.content[0].text)
        assert body["result"] == user_data and body["completed"] is True
        if field == "code":
            assert Path(body["artifact_dir"]).as_posix() == artifact

    saved = await client.call_tool("script_04-save_document", routing)
    assert not saved.is_error, saved.content
    assert json.loads(saved.content[0].text) == {"status": "success", "saved": True, "modified": False}
    assert model.read_bytes() == b"saved once"

    unclear = await client.call_tool("script_04-save_document", routing)
    evidence = json.loads(unclear.content[0].text)
    assert evidence["error_code"] == "save_result_unconfirmed"
    assert evidence["saved"] is None and evidence["requires_reconciliation"] is True
    assert model.read_bytes() == b"saved twice"


async def save_capture(client, model, directory, step, root):
    view = await call(client, "inspect_03-get_document_context", sections=["display_modes"])
    # This fixture imitates an older Bridge that only supplies a mode identity.
    assert "대표 뷰" in view["display_modes"][0]["description"]
    result = await client.call_tool("capture_04-defined_view", {
        "target_kind": "named_view", "target": "Entrance", "scale_percent": FULL_SCALE, "expected_model_path": model,
        "display_mode": view["display_modes"][0]["id"], "include_usage": True,
    })
    assert not result.is_error, result.content
    saved = result.structured_content["image_file"]
    assert saved["status"] == "saved" and saved["lifetime"] == "plan"
    path = saved["path"]
    assert Path(path).parent.as_posix() == f".almond/produced/{directory}/captures"
    image = next(content for content in result.content if content.type == "image")
    assert (root / path).read_bytes() == base64.b64decode(image.data)
    metadata, usage = [json.loads(block.text) for block in result.content if block.type == "text"]
    assert metadata == result.structured_content == {"status": "success", "image_file": saved}
    assert usage["width"] == usage["height"] == CAPTURE_SIZE
    await call(client, "plan_12-update", request={
        "target": "step", **step, "output_refs": {"add": [path]},
    })
    return path


async def step_refs(client, step):
    result = await call(client, "plan_05-get", request={"target": "step", **step, "include_details": True})
    return result["step"]["output_refs"]


async def current_work(client, *, include_ids=False):
    response = await call(client, "context_04-get_project_info",
                          option=["current_plan_loop_step"], include_ids=include_ids)
    assert set(response) == {"status", "current_plan_loop_step"}
    return response["current_plan_loop_step"]


async def assert_project_page(client, models, step, folder):
    for model in models:
        result = await call(client, "context_05-upsert_project_file", file_name=model)
        assert result == {"status": "success", "file_name": model, "description": None}

    query = {"option": ["project", "document", "current_plan_loop_step"], "files_limit": 1}
    first = await call(client, "context_04-get_project_info", **query)
    second = await call(client, "context_04-get_project_info", **query, files_offset=1, include_ids=True)
    assert set(first) == set(second) == {
        "status", "project", "document", "current_plan_loop_step", "layer_tree", "named_views", "layouts",
    }
    assert first["status"] == second["status"] == "executed"
    for offset, (page, model) in enumerate(zip((first, second), sorted(models), strict=True)):
        assert page["project"]["files"] == [{"file_name": model, "description": None}]
        assert page["project"]["files_page"] == {"total": len(models), "offset": offset}
        assert page["project"]["worksession_files"] == []
    assert "runtime_serial_number" not in first["document"]
    assert second["document"]["runtime_serial_number"] == 1
    plan = {"name": models[0], "goal": PLAN_GOAL}
    step_summary = {"name": "programme", "goal": "", **STEP_HANDOFF}
    directory = f".almond/produced/{folder}"
    expected = {
        "database": ".almond/scene.sqlite3",
        "loop_no": step["loop_no"],
        "read_only": False,
        "plan": plan,
        "step": step_summary,
        "produced_location": {"plan_artifact_dir": directory, "artifact_dir": f"{directory}/01"},
    }
    assert first["current_plan_loop_step"] == expected
    assert second["current_plan_loop_step"] == {
        **expected, "plan": {**plan, "id": step["plan_id"]}, "step": {**step_summary, "id": step["step_id"]},
    }


async def assert_worksession(client, root, model_name, registered_names):
    fixture = (root / model_name).with_suffix(".worksession.json")
    paths = ("structure/link.3dm", "envelope/link.3dm")
    fixture.write_text(json.dumps([{"file_path": str(root / path)} for path in paths]), encoding="utf-8")

    result = await call(client, "context_04-get_project_info", option=["project"])
    project = result["project"]
    assert project["is_bound_document"] is True
    assert project["files"] == [{"file_name": name, "description": None} for name in sorted(registered_names)]
    assert project["worksession_files"] == [{"file_path": path} for path in paths]

    fixture.write_text("null", encoding="utf-8")
    incomplete = await call(client, "context_04-get_project_info", option=["project"])
    assert incomplete["project"] == {**project, "worksession_files": None}
    assert any(warning.startswith("worksession_files:") for warning in incomplete["warnings"])


async def assert_document_catalogs(client):
    tool = "context_04-get_project_info"
    tree = {
        "건축": {"error": {"object_id": {}}},
        r"Z:\models\facade": {"__proto__": {}},
    }
    names = {
        "layouts": [{"name": LAYOUT["name"]}],
        "named_views": [{"name": NAMED_VIEW["name"]}],
        "layer_tree": tree,
    }
    document_only = await call(client, tool, option=["document"])
    assert set(document_only) == {"status", "document", *names}
    assert {key: document_only[key] for key in names} == names
    mixed = await call(client, tool, option=["document", "layouts"], include_ids=True)
    assert {key: mixed[key] for key in names} == names

    catalogues = {"layouts": [LAYOUT], "named_views": [NAMED_VIEW], "layer_tree": tree}
    standalone = await call(client, tool, option=list(catalogues))
    assert standalone == {"status": "executed", **catalogues}
    default = await call(client, tool)
    assert {key: default[key] for key in catalogues} == catalogues
    inspect = await call(client, "inspect_03-get_document_context", sections=["layer_tree"])
    assert inspect["layer_tree"] == "건축\n  error\n    object_id\nZ:\\models\\facade\n  __proto__"


def test_bound_workspace_isolation(tmp_path):
    async def run():
        models = ("entrance.3dm", "courtyard.3dm")
        folders = ("261126_entrance", "261126_courtyard")
        async with AsyncExitStack() as stack:
            clients = []
            for model, slot, prefix in zip(models, ("A", "B"), ("a", "b"), strict=True):
                params = stdio_parameters("terminal", tmp_path, model_name=model)
                params.env.update(ALMOND_TEST_SLOT=slot, ALMOND_TEST_TOKEN=prefix * 32)
                client, _ = await stack.enter_async_context(open_stdio(params))
                clients.append(client)

            entrance, courtyard = clients
            assert await current_work(entrance, include_ids=True) == {
                "database": ".almond/scene.sqlite3", "plan": None, "step": None,
                "produced_location": {"plan_artifact_dir": None, "artifact_dir": None},
            }
            entrance_plan, loop = await start_plan(entrance, models[0], folders[0])
            entrance_step = await select_step(entrance, entrance_plan, loop)
            blocked_step = {**entrance_step, "step_id": loop["steps"][1]["step_id"]}
            selection, start = await asyncio.gather(
                courtyard.call_tool("plan_10-set_working", blocked_step),
                entrance.call_tool("plan_12-update", {"request": {"target": "step", "status": "running", **blocked_step}}),
            )
            for reply in (selection, start):
                error = json.loads(reply.content[0].text)
                assert error["status"] == "error" and error["error_code"] == "step_predecessor_incomplete"
                assert entrance_step["step_id"] in error["message"]
            assert (await current_work(courtyard))["plan"] is None
            assert (await current_work(entrance, include_ids=True))["step"]["id"] == entrance_step["step_id"]
            courtyard_plan, _ = await start_plan(courtyard, models[1], folders[1])
            assert (await current_work(courtyard))["step"] is None
            next_loop = await call(courtyard, "plan_03-execute_looping", plan_id=courtyard_plan)
            courtyard_step = await select_step(courtyard, courtyard_plan, next_loop)
            await call(entrance, "plan_12-update", request={"target": "step", **entrance_step, **STEP_HANDOFF})
            await assert_document_catalogs(entrance)
            await assert_project_page(entrance, models, entrance_step, folders[0])
            await assert_worksession(courtyard, tmp_path, models[1], models)
            await assert_scripts(entrance, tmp_path / models[0], f".almond/produced/{folders[0]}/01")
            invalid = await entrance.call_tool("analysis_04-export_structural_report", {
                "path": "rejected/report.md", "unknown_field": True,
            })
            assert invalid.is_error
            assert not (tmp_path / ".almond" / "produced" / folders[0] / "01" / "rejected").exists()
            first = await save_capture(entrance, models[0], f"{folders[0]}/01", entrance_step, tmp_path)
            second = await save_capture(courtyard, models[1], f"{folders[1]}/02", courtyard_step, tmp_path)
            assert await step_refs(courtyard, entrance_step) == [first]
            assert await step_refs(entrance, courtyard_step) == [second]
            assert await step_refs(entrance, {**courtyard_step, "loop_no": 1}) == []
            assert (tmp_path / first).read_bytes() != (tmp_path / second).read_bytes()

            rejected = await entrance.call_tool("capture_04-defined_view", {
                "target_kind": "layout", "target": "Entrance", "scale_percent": FULL_SCALE,
                "width": CAPTURE_SIZE, "height": CAPTURE_SIZE,
            })
            assert rejected.is_error
            value = rejected.structured_content
            assert set(value) == {"status", "message", "error_code"}
            assert value["status"] == "error" and value["error_code"] == "invalid_arguments"
            assert json.loads(rejected.content[0].text) == value

            # One connection keeps its original selection while another advances the Plan.
            original_work = await current_work(entrance, include_ids=True)
            plan_id = entrance_step["plan_id"]
            new_loop = await call(courtyard, "plan_03-execute_looping", plan_id=plan_id)
            new_step = await select_step(courtyard, plan_id, new_loop)
            assert new_step["step_id"] == entrance_step["step_id"]
            await call(courtyard, "plan_12-update", request={
                "target": "plan", "plan_id": plan_id, "loop_no": new_loop["loop_no"], "goal": "Review the courtyard",
            })
            await call(courtyard, "plan_12-update", request={
                "target": "step", **new_step, "takeaways": "Updated for the next Loop",
            })
            assert (await current_work(courtyard))["step"]["takeaways"] == "Updated for the next Loop"
            assert await current_work(entrance, include_ids=True) == {**original_work, "read_only": True}

    asyncio.run(run())


def test_beyond_plan_step_handoff(tmp_path):
    async def run():
        params = stdio_parameters("beyond", tmp_path)
        params.args[-2:] = [str(ROOT / "tests/integration/bound_server_fixture.py"), "--beyond"]
        params.env["PYTHONPATH"] += os.pathsep + str(ROOT / "src/runtime/beyond/tests")
        async with open_stdio(params) as (client, _):
            connection = await call(client, "connect_02-session", host_id="disposable",
                                    model_path=str(tmp_path / "model" / "disposable.3dm"))
            routing = {"connection_id": connection["connection_id"]}
            phase = await call(client, "plan_02-create", **routing, request={
                "target": "phase", "name": "Review", "previous_id": "phase_future",
            })
            created = await call(client, "plan_02-create", **routing, request={
                "target": "plan", "title": "Entrance", "goal": PLAN_GOAL, "phase_id": phase["phase"]["phase_id"],
                "previous_id": "plan_future", "depends_on": ["plan_future"],
            })
            plan_id = created["plan"]["plan_id"]
            loop = await call(client, "plan_03-execute_looping", **routing, plan_id=plan_id)
            first, second = [s["step_id"] for s in loop["steps"][:2]]
            await call(client, "plan_10-set_working", **routing, plan_id=plan_id, step_id=first)
            blocked = await client.call_tool("plan_12-update", {**routing, "request": {
                "target": "step", "plan_id": plan_id, "step_id": second, "status": "completed",
            }})
            error = json.loads(blocked.content[0].text)
            assert error["status"] == "error" and error["error_code"] == "step_predecessor_incomplete"
            assert first in error["message"]

            await call(client, "plan_12-update", **routing, request={
                "target": "step", "plan_id": plan_id, "step_id": first, "status": "completed", **STEP_HANDOFF,
            })
            next_step = await call(client, "plan_10-set_working", **routing, plan_id=plan_id, step_id=second)
            assert next_step["previous_step"] == STEP_HANDOFF
            await assert_scripts(client, tmp_path / "model/disposable.3dm", next_step["artifact_dir"], **routing)

    asyncio.run(run())


def test_terminal_reads_late_receipt(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "src/runtime/beyond/tests"))
    from offline_rhino import Execution
    from project import connection_paths, read_json

    async def run():
        model = tmp_path / "disposable.3dm"
        params = stdio_parameters("terminal", tmp_path)
        async with open_stdio(params) as (client, _):
            locations = connection_paths(model, "A", "a" * 32)
            # Simulate the CLI exiting before Rhino writes its completion receipt.
            execution = Execution({**read_json(locations["ready_path"]), **locations}, publish=True)
            args = {"request_id": execution.request_id}
            pending = await call(client, "script_03-get_execution", **args)
            assert pending["request_id"] == execution.request_id and pending["pending"]
            assert not pending["completed"]

            value = {"rows": [{"object_id": "user value", "label": r"Z:\한글\view"}]}
            execution.finish(value)
            result = await call(client, "script_03-get_execution", **args, include_diagnostics=True)
            assert result["status"] == "executed" and result["completed"]
            assert result["result"] == value
            assert result["diagnostics"]["operation_id"] == execution.operation_id

            (execution.directory / "result.json").write_bytes(b"0")
            unreadable = await call(client, "script_03-get_execution", **args)
            assert unreadable["request_id"] == execution.request_id and unreadable["completed"]
            assert "result_display_error" in unreadable and "result" not in unreadable

    asyncio.run(run())

def test_partial_observations_and_camera(tmp_path):
    async def check():
        async with open_stdio(stdio_parameters("terminal", tmp_path)) as (client, _):
            nested = await client.call_tool("inspect_01-analyze_nested_blocks", {
                "mode": "resolve-block", "options": {"path": METADATA_IDS[:2]}, "include_ids": True,
            })
            assert not nested.is_error, nested.content
            data = json.loads(nested.structured_content["result"])["data"]
            assert data["id"] == METADATA_IDS[1] and data["definition_impact"] == {
                "complete": False, "observed_occurrence_count": 1, "occurrence_count": None,
            }

            sheet = await client.call_tool("capture_02-inspection", {
                "views": [{"direction": "current", "object_ids": []}, {"direction": "top", "object_ids": METADATA_IDS}],
                "width": CAPTURE_SIZE, "height": CAPTURE_SIZE,
            })
            assert not sheet.is_error, sheet.content
            body = sheet.structured_content
            assert body["complete"] is False and body["tiles"][1]["error_code"] == "scope_filter_unverified"
            image, = (item for item in sheet.content if item.type == "image")
            assert (tmp_path / body["image_file"]["path"]).read_bytes() == base64.b64decode(image.data)

            camera = await client.call_tool("capture_05-manipulate_view", {"operation": "zoom", "factor": 2})
            assert camera.is_error
            evidence = camera.structured_content
            assert evidence["error_code"] == "view_manipulation_bridge_error"
            assert evidence["mutation_applied"] is None and evidence["requires_reconciliation"] is True

    asyncio.run(check())
