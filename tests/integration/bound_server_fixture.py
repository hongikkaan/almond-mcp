"""Open a disposable bound worker with a simulated native transport."""
import base64
import io
import json
import os
from pathlib import Path
import sys

from PIL import Image

from almond_mcp.bridge_transport import BridgeTransport
from mcp_server import main as run_worker
from project import STORAGE_PROTOCOL, connection_paths, process_start_ticks, write_json
from shared_store import ProjectRuntime


DISPLAY_MODE_ID = "01020304-0000-0000-0000-000000000001"
NAMED_VIEW = {"id": "01020304-0000-0000-0000-000000000002", "name": "Entrance"}
LAYOUT = {"id": "01020304-0000-0000-0000-000000000003", "name": "Sheet 01"}
CAPTURE_SIZE = 128


def native_transport(model, token, session):
    sequence = 0

    def respond(_transport, payload, **_options):
        nonlocal sequence
        request = json.loads(payload)
        operation = json.loads(request["payload"])
        match operation["type"]:
            case "get_rhino_context":
                value = {"status": "success", "capabilities": {
                    "view_capture": 1, "display_mode_menu": 1, "context_sections": 2, "face_edit_batch": 2,
                }}
                sections = operation["sections"]
                if "document" in sections:
                    value["document"] = {"name": model.name, "path": str(model), "runtime_serial_number": 1}
                if "worksession_files" in sections:
                    value["worksession_files"] = []
                if "layer_tree" in sections:
                    value["layer_tree"] = [
                        {"id": "c", "parent_id": "b", "name": "object_id"},
                        {"id": "a", "parent_id": None, "name": "건축"},
                        {"id": "b", "parent_id": "a", "name": "error"},
                        {"id": "d", "parent_id": None, "name": r"Z:\models\facade"},
                        {"id": "e", "parent_id": "d", "name": "__proto__"},
                    ]
                if "named_views" in sections:
                    value["named_views"] = [NAMED_VIEW]
                if "layouts" in sections:
                    value["layouts"] = [LAYOUT]
                if "display_modes" in sections:
                    value["display_modes"] = [{"id": DISPLAY_MODE_ID, "name": "Fixture mode"}]
            case "edit_planar_faces" if Path(operation["expected_model_path"]) == model:
                edits = operation["edits"]
                stale = any(edit["expected_geometry_crc"] != 123 for edit in edits)
                items = []
                for edit in edits:
                    guid = edit["object_id"]
                    if edit["expected_geometry_crc"] != 123:
                        items.append({"object_id": guid, "status": "rejected",
                                      "reason": "이전 상태에서 조회한 면을 입력해 이 항목을 적용하지 않았습니다. 조작할 면을 다시 조회하세요."})
                    elif stale and operation["stop_on_prepare_error"]:
                        items.append({"object_id": guid, "status": "not_attempted",
                                      "reason": "다른 항목의 실패로 이 객체의 교체를 시도하지 않았습니다."})
                    else:
                        items.append({"object_id": guid, "status": "applied", "edited": True,
                                      "previous_geometry_crc": 123, "geometry_crc": 456})
                value = {"status": "error" if stale else "success", "result": {"items": items}}
                if stale:
                    value["error_code"] = "face_edit_batch_preparation_failed"
            case "get_defined_viewcapture" if (Path(operation["expected_model_path"]) == model
                                              and operation["display_mode"] == DISPLAY_MODE_ID):
                output = io.BytesIO()
                Image.new("RGB", (CAPTURE_SIZE, CAPTURE_SIZE), "#" + token[0] * 3).save(output, format="PNG")
                value = {"status": "success", "image": {
                    "mime_type": "image/png", "data": base64.b64encode(output.getvalue()).decode("ascii"),
                    "width": CAPTURE_SIZE, "height": CAPTURE_SIZE,
                    "source_width": CAPTURE_SIZE, "source_height": CAPTURE_SIZE,
                }}
            case _:
                raise ValueError(f"Fixture cannot serve {operation['type']} for {model.name}")

        # The bound worker requires a receipt for the exact completed frame.
        sequence += 1
        identity = {key: request[key] for key in ("token", "operation_id", "request_id", "storage_protocol")}
        write_json(session / "native.json", {**identity, "schema": "almond-native", "pending": 0,
                   "sequence": sequence, "completion_status": "completed"})
        return json.dumps({**identity, "schema": "almond-native-response", "native_sequence": sequence,
                           "completion_status": "completed", "payload": json.dumps(value)})

    return respond


def main(model_name):
    root = Path(os.environ["ALMOND_TEST_ROOT"]).resolve(strict=True)
    model = (root / model_name).resolve(strict=True)
    if model.parent != root or not model.is_file():
        raise ValueError("Use a model fixture inside the scratch directory")
    token = os.environ.get("ALMOND_TEST_TOKEN", "a" * 32)
    slot = os.environ.get("ALMOND_TEST_SLOT", "A")
    port = 5501 + ord(slot) - ord("A")
    locations = connection_paths(model, slot, token, create=True)
    binding = {"schema": "almond-project", "token": token, "label": slot, "port": port,
               "document_serial": 1, "storage_protocol": STORAGE_PROTOCOL, "valid": True,
               "pid": os.getpid(), "process_start_ticks": process_start_ticks(os.getpid()),
               **{key: locations[key] for key in ("model_path", "storage", "temp", "session_dir", "ready_path")}}
    write_json(locations["ready_path"], binding)
    BridgeTransport.__call__ = native_transport(model, token, Path(locations["session_dir"]))
    # Return the supplied JSON as user data through the real bound middleware.
    def simulated_script(self, code, language, timeout, *, working_directory=None):
        return {"status": "executed", "completed": True, "result": json.loads(code)}

    ProjectRuntime.execute_rhinocode = simulated_script
    return run_worker(["--port", str(port), "--token", token, "--session", locations["ready_path"]])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
