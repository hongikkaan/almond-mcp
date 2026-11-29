from contextlib import closing
import asyncio
import json
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

from almond_mcp.retrieval_store import AlmondStore
from mcp_server import main as run_worker
from project import (
    ExclusiveFile, SharedStorageLease, STORAGE_PROTOCOL, connection_paths, process_start_ticks, read_json, write_json,
)
from native_request import RequestBatch
from shared_store import ProjectRuntime, StoreGate
from storage_cleanup import cleanup_retired_sessions, migrate_database
from workspace import Workspace


pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Almond runtime uses Windows file leases")


def _connect(root, model_name, slot):
    model = root / model_name
    model.touch()
    token = uuid4().hex
    return token, connection_paths(model, slot, token, create=True)


def test_failed_worker_configure_releases_locks(tmp_path, monkeypatch):
    token, paths = _connect(tmp_path, "Study.3dm", "A")
    storage, session = Path(paths["storage"]), Path(paths["session_dir"])
    pid = os.getpid()
    port = 5501
    write_json(paths["ready_path"], {
        "schema": "almond-project", "token": token, "label": "A", "port": port,
        "storage_protocol": STORAGE_PROTOCOL, "valid": True, "document_serial": 1,
        "pid": pid, "process_start_ticks": process_start_ticks(pid),
        **{key: paths[key] for key in ("model_path", "storage", "temp", "session_dir", "ready_path")},
    })
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ALMOND_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("ALMOND_MODEL_PATH", paths["model_path"])

    async def reject_worker(mcp, args, binding, locations, runtime):
        # A worker adapter can use the shared DB gate after initialization.
        with StoreGate(storage, timeout=0):
            raise RuntimeError("Worker adapter refused the session")

    with pytest.raises(RuntimeError, match="Worker adapter refused the session"):
        run_worker(["--port", str(port), "--token", token, "--session", paths["ready_path"]], configure=reject_worker)

    with ExclusiveFile(session / "mcp.lock"), ExclusiveFile(storage / "mcp.lock"):
        receipt = read_json(session / "worker.json")
        assert receipt["token"] == token and receipt["closed"] is True


def test_retiring_one_connection_keeps_the_other_and_shared_work(tmp_path):
    token_a, paths_a = _connect(tmp_path, "Lobby.3dm", "A")
    _, paths_b = _connect(tmp_path, "Courtyard.3dm", "B")
    storage = Path(paths_a["storage"])
    proof = "the drawing belongs to this Loop"

    with SharedStorageLease(storage), SharedStorageLease(storage), StoreGate(storage):
        first = Workspace(paths_a, AlmondStore(paths_a["state_db"]))
        second = Workspace(paths_b, AlmondStore(paths_b["state_db"]))
        plan_id = first.store.create_plan(goal="Record the lobby proposal")["plan_id"]
        first.select(plan_id, artifact_name="261126_lobby")
        second.select(plan_id)
        first.execute_looping(plan_id)

        drawing = first.artifact_path() / "section.txt"
        drawing.parent.mkdir(parents=True)
        drawing.write_text(proof, encoding="utf-8")
        assert second.store.get_plan(plan_id)["loop_no"] == 1
        assert second.current()["loop_no"] == 0
        with pytest.raises(ValueError, match="read-only"):
            second.artifact_path()

        scratch_a, scratch_b = Path(paths_a["call_root"]), Path(paths_b["call_root"])
        for scratch in (scratch_a, scratch_b):
            scratch.mkdir(parents=True)
            (scratch / "operation.txt").write_text(scratch.name, encoding="utf-8")
        write_json(paths_a["ready_path"], {"valid": False})
        assert cleanup_retired_sessions(storage) == [token_a]

        assert not scratch_a.exists()
        assert (scratch_b / "operation.txt").read_text(encoding="utf-8") == scratch_b.name
        assert drawing.read_text(encoding="utf-8") == proof
        second.select(plan_id)
        assert second.artifact_path() == drawing.parent


def test_conflicting_artifact_rename_preserves_both_folders_and_references(tmp_path):
    _, paths = _connect(tmp_path, "Study.3dm", "A")
    store = AlmondStore(paths["state_db"])
    workspace = Workspace(paths, store)
    owner = store.create_plan(goal="Prepare the drawing")["plan_id"]
    reader = store.create_plan(goal="Review the drawing")["plan_id"]
    original = workspace.select(owner, artifact_name="261126_draft")["artifact_dir"]
    folder = workspace.artifact_path()
    folder.mkdir(parents=True)
    (folder / "section.txt").write_text("owned drawing", encoding="utf-8")
    reference = f"{original}/section.txt"
    store.update_plan(reader, artifact_refs=[reference])

    destination = folder.with_name("261126_review")
    destination.mkdir()
    (destination / "notes.txt").write_text("existing review", encoding="utf-8")
    with pytest.raises(ValueError, match="already exists"):
        workspace.rename(destination.name)
    assert store.get_plan(reader)["artifact_refs"] == [reference]
    assert (folder / "section.txt").read_text(encoding="utf-8") == "owned drawing"
    assert (destination / "notes.txt").read_text(encoding="utf-8") == "existing review"

    renamed = workspace.rename("261126_issued")["artifact_dir"]
    assert not folder.exists()
    assert (tmp_path / renamed / "section.txt").read_text(encoding="utf-8") == "owned drawing"
    assert store.get_plan(reader)["artifact_refs"] == [f"{renamed}/section.txt"]


def test_legacy_database_migrates_exclusively_and_refuses_a_collision(tmp_path):
    token, paths = _connect(tmp_path, "Existing.3dm", "A")
    storage = Path(paths["storage"])
    legacy, current = storage / "DB", Path(paths["state_db"])
    with closing(sqlite3.connect(legacy)) as writer, writer:
        writer.execute('CREATE TABLE notes(label TEXT)')
        writer.execute('INSERT INTO notes VALUES ("existing survey")')

    with SharedStorageLease(storage), StoreGate(storage):
        with pytest.raises(OSError):
            ExclusiveFile(storage / "mcp.lock")
        with pytest.raises(TimeoutError):
            with StoreGate(storage, timeout=0):
                pytest.fail("A second connection entered the project write gate")
        assert not current.exists()

    with StoreGate(storage, timeout=0):
        assert migrate_database(paths, token)
        assert not legacy.exists()
        with closing(sqlite3.connect(current)) as migrated:
            assert migrated.execute("SELECT label FROM notes").fetchall() == [("existing survey",)]

        legacy.write_bytes(b"conflicting old database")
        before = current.read_bytes()
        with pytest.raises(RuntimeError, match="Both scene.sqlite3 and DB exist"):
            migrate_database(paths, token)
        assert legacy.read_bytes() == b"conflicting old database"
        assert current.read_bytes() == before


@pytest.mark.parametrize("settled_by", ["exact_receipt", "drain", "rhino_exit"])
def test_duplicate_timeout_fences_scene_add(tmp_path, monkeypatch, settled_by):
    token, paths = _connect(tmp_path, "Study.3dm", "A")
    session = Path(paths["session_dir"])
    identity = {"pid": os.getpid(), "process_start_ticks": process_start_ticks(os.getpid())}
    write_json(session / "worker.json", identity)
    write_json(session / "ready.json", {"token": token, **identity})
    sender = ProjectRuntime(SimpleNamespace(token=token), identity, paths)
    monkeypatch.setattr(sender, "validate", lambda: None)
    object_id, other_id = str(uuid4()), str(uuid4())
    batch = RequestBatch(token, uuid4().hex)
    sender.scope.set(batch)
    wire = {}

    def loses_reply(raw):
        wire.update(json.loads(raw))
        marker = read_json(session / "duplicate-removal.json")
        assert marker["request_id"] == wire["request_id"] and marker["operation_id"] == wire["operation_id"]
        raise TimeoutError("The delegate may still run.")

    removal = {"type": "intersection_resolve", "operation": "remove_duplicate", "trim": {"object_id": object_id}}
    with StoreGate(paths["storage"]), pytest.raises(TimeoutError):
        sender.send(loses_reply, json.dumps(removal).encode("utf-8"))

    # Earlier idle acknowledgement from this same operation never releases a later frame.
    native = {"schema": "almond-native", "storage_protocol": STORAGE_PROTOCOL, "token": token,
              "operation_id": batch.operation_id, "request_id": uuid4().hex, "phase": "listening",
              "sequence": 1, "pending": 0, "completion_status": "completed"}
    write_json(session / "native.json", native)

    def admitted(model_name, name, requested):
        other_token, other_paths = _connect(tmp_path, model_name, "B")
        write_json(Path(other_paths["session_dir"]) / "worker.json", identity)
        receiver = ProjectRuntime(SimpleNamespace(token=other_token), identity, other_paths)
        monkeypatch.setattr(receiver, "validate", lambda: None)

        async def record(*args):
            return "admitted"

        monkeypatch.setattr(receiver, "_owned_call", record)
        context = SimpleNamespace(message=SimpleNamespace(name=name, arguments={"object_ids": requested}))
        return asyncio.run(receiver.on_call_tool(context, None))

    assert admitted("Study.3dm", "scene_06-get_objects", [object_id]) == "admitted"
    assert admitted("Courtyard.3dm", "scene_01-add_objects", [object_id]) == "admitted"
    assert admitted("Study.3dm", "scene_01-add_objects", [other_id]) == "admitted"
    with pytest.raises(RuntimeError, match="duplicate removal"):
        admitted("Study.3dm", "scene_01-add_objects", [object_id.upper()])

    if settled_by == "exact_receipt":
        native.update(request_id=wire["request_id"], sequence=2, pending=1, phase="sending")
        write_json(session / "native.json", native)
        with pytest.raises(RuntimeError, match="duplicate removal"):
            admitted("Study.3dm", "scene_01-add_objects", [object_id])
        native.update(sequence=3, pending=0, phase="listening")
    elif settled_by == "drain":
        native.update(phase="stopped")
    else:
        monkeypatch.setattr("storage_cleanup.process_identity_alive", lambda record: False if record == identity else None)
    write_json(session / "native.json", native)
    assert admitted("Study.3dm", "scene_01-add_objects", [object_id]) == "admitted"
    assert not (session / "duplicate-removal.json").exists()


@pytest.mark.parametrize("published", [True, False])
def test_retiring_duplicate_marker(tmp_path, published):
    token, paths = _connect(tmp_path, "Study.3dm", "A")
    storage, session = Path(paths["storage"]), Path(paths["session_dir"])
    identity = {"pid": os.getpid(), "process_start_ticks": process_start_ticks(os.getpid())}
    write_json(paths["ready_path"], {"valid": False, "token": token, **identity})
    intent = {"schema": "almond-duplicate-removal", "storage_protocol": STORAGE_PROTOCOL, "token": token,
              "rhino": identity, "model_path": paths["model_path"], "object_id": str(uuid4()),
              "operation_id": uuid4().hex, "request_id": uuid4().hex}
    (session / ("duplicate-removal.json.new-" + uuid4().hex)).write_text("{", encoding="utf-8")
    if published:
        write_json(session / "duplicate-removal.json", intent)

    native = {"schema": "almond-native", "storage_protocol": STORAGE_PROTOCOL, "token": token,
              "operation_id": intent["operation_id"], "request_id": uuid4().hex, "phase": "listening",
              "pending": 0, "sequence": 1, "completion_status": "completed"}
    write_json(session / "native.json", native)
    with StoreGate(storage):
        if published:
            assert cleanup_retired_sessions(storage) == []
            assert (session / "duplicate-removal.json").exists()
            native.update(request_id=intent["request_id"], sequence=2)
            write_json(session / "native.json", native)
        assert cleanup_retired_sessions(storage) == [token]
        assert not session.exists()
