"""Project discovery for an explicitly selected Rhino connection."""
import sys
from pathlib import Path

from almond_mcp.features.context.context_query import (
    DISCOVERY_SECTIONS,
    VIEW_CATALOGUES,
    document_metadata,
    layer_tree_object,
    observe,
    project_discovery_section,
)
from almond_mcp.features.planning.output import STEP_HANDOFF_FIELDS
from almond_mcp.managed_paths import relative_output, relative_path
from almond_mcp.query_output import project_query


CURRENT_WORK = "current_plan_loop_step"
DEFAULT_OPTIONS = ("project", *DISCOVERY_SECTIONS, CURRENT_WORK)
OPTIONS = (*DEFAULT_OPTIONS, "runtime")


def _current_work(runtime, database, include_ids):
    work = runtime.current_workspace() if runtime and runtime.workspace else {}
    result = {"database": database, "plan": None, "step": None,
              "produced_location": {key: work.get(key) or None for key in ("plan_artifact_dir", "artifact_dir")}}
    if not work.get("plan_id"):
        return result

    # Read the selected Loop once so the Plan and Step use the same snapshot.
    plan = runtime.workspace.store.get_plan(work["plan_id"], loop_no=work["loop_no"])
    if plan is None:
        raise ValueError("The selected Plan or Loop no longer exists; select current work again.")
    step = next((item for item in plan["steps"] if item["step_id"] == work["step_id"]), None)
    result.update(loop_no=plan["loop_no"], read_only=plan["read_only"],
                  plan={"name": plan["title"], "id": plan["plan_id"], "goal": plan["goal"]})
    if step is not None:
        result["step"] = {"name": step["name"], "id": step["step_id"], "goal": step.get("goal") or "",
                          **{key: step[key] for key in STEP_HANDOFF_FIELDS}}
    return project_query(result, include_ids=include_ids)


def query_project_info(option, include_ids, files_limit, files_offset, *,
                       verify_binding, binding, locations, sender, runtime):
    document_summary = isinstance(option, list) and "document" in option
    options = list(DEFAULT_OPTIONS) if option is None else option
    if not isinstance(options, list) or any(value not in OPTIONS for value in options):
        raise ValueError("option must contain " + ", ".join(OPTIONS) + ".")
    if type(files_limit) is not int or not 1 <= files_limit <= 500 or type(files_offset) is not int or files_offset < 0:
        raise ValueError("files_limit must be 1–500 and files_offset must be nonnegative integers.")
    verify_binding()
    result = {"status": "executed"}
    root = locations["project_dir"]
    observation_sections = [section for section in DISCOVERY_SECTIONS
                            if document_summary or section in options
                            or (section == "document" and "project" in options)]
    if "project" in options:
        observation_sections.append("worksession_files")
    live = {}
    warnings = []
    if observation_sections:
        if sender is None:
            raise RuntimeError("The live document observer is not connected.")
        live = observe(sender, observation_sections, selection_limit=0)
        if not isinstance(live, dict):
            return {"status": "error", "message": "The live document observation is incomplete."}
        document = live.get("document")
        missing_identity = "document" in observation_sections and (
            not isinstance(document, dict) or not isinstance(document.get("path"), str))
        if live.get("status") != "success" or missing_identity:
            evidence = {key: live[key] for key in ("error_code", "warnings") if key in live}
            return {**evidence, "status": "error",
                "message": live.get("message") or "The live document observation is incomplete."}
        warnings.extend(live.get("warnings") or [])
    if "project" in options:
        if runtime is None or runtime.workspace is None:
            raise RuntimeError("The project workspace is not connected.")
        page = runtime.workspace.store.list_project_files(files_limit, files_offset)
        path = document["path"]
        is_bound_document = bool(path and Path(path).resolve() == Path(locations["model_path"]).resolve())
        attachments = live.get("worksession_files")
        worksession_files = None
        if isinstance(attachments, list) and all(
            isinstance(row, dict) and isinstance(row.get("file_path"), str) for row in attachments
        ):
            worksession_files = [{"file_path": relative_path(row["file_path"], root, preserve_cross_drive=True)}
                for row in attachments]
        elif not any(str(warning).startswith("worksession_files:") for warning in warnings):
            warnings.append("worksession_files: Rhino did not return the attachment list.")
        result["project"] = {"project_root": root, "file_name": document.get("name"),
            "file_path": relative_path(path, root),
            "is_bound_document": is_bound_document,
            "files": page["files"],
            "worksession_files": worksession_files,
            "files_page": {key: page[key] for key in ("total", "offset")}}
    if "document" in options:
        result["document"] = document_metadata(document, angle_key="angle_tolerance_radians")
        if include_ids and "runtime_serial_number" in document:
            result["document"]["runtime_serial_number"] = document["runtime_serial_number"]
    for section in observation_sections:
        if section in ("document", "worksession_files"):
            continue
        value = project_discovery_section(section, live.get(section), warnings, format_layers=layer_tree_object)
        if document_summary and section in VIEW_CATALOGUES:
            value = project_query(value)
        result[section] = value
    if warnings:
        result["warnings"] = warnings
    if CURRENT_WORK in options:
        result[CURRENT_WORK] = _current_work(runtime, relative_path(locations["state_db"], root), include_ids)
    if "runtime" in options:
        availability = (runtime.rhinocode_availability() if runtime is not None else
                        {"available": False, "languages": [], "message": "RhinoCode runtime is not connected."})
        if not include_ids:
            availability = {key: value for key, value in availability.items() if key != "pipe_id"}
        result["runtime"] = {**relative_output({"slot": binding["label"],
            "scratch_root": str(Path(locations["temp"]) / "python"), "python_executable": sys.executable}),
            "rhinocode": availability}
    return result
