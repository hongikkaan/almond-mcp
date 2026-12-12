"""Plan-owned artifact folders and their current references in the shared store."""
from datetime import datetime
import json
import ntpath
from pathlib import Path
import re
from typing import Literal

from pydantic import StrictBool

from almond_mcp.managed_paths import bound_model_path, project_path, relative_path
from almond_mcp.store_common import _json, _utc_now
from almond_mcp.tool_declarations import public_tool
from almond_mcp.tool_response import DocumentConnectionRequired, document_required, error_payload


ARTIFACT_ROOT = ".almond/produced"
TEMP_CLEANUP_FAILED = "temp_cleanup_failed"
CLEANUP_UNKNOWN = "unknown"


class CleanupFailure(RuntimeError):
    def __init__(self, message, state):
        super().__init__(message)
        self.state = state


def cleanup_temp_layers(send, model_path):
    """Invoke native Temp cleanup and require verified counts."""
    dispatched = False
    try:
        context = json.loads(send(b'{"type":"get_rhino_context","sections":[],"selection_limit":0}'))
        caps = context.get("capabilities", {})
        temp_version = caps.get("temp_cleanup")
        step_version = caps.get("step_temp_cleanup")
        if context.get("status") != "success" or (
            (type(temp_version) is not int or temp_version < 1)
            and (type(step_version) is not int or step_version < 1)
        ):
            raise ValueError("Load a Bridge that supports temp cleanup and reconnect.")
        request_type = "cleanup_temp" if (type(temp_version) is int and temp_version >= 1) else "cleanup_step_temp"
        payload = json.dumps({"type": request_type, "expected_model_path": model_path}).encode("utf-8")
        dispatched = True
        reply = json.loads(send(payload, timeout=60.0))
        if reply.get("status") == "error" and reply.get("cleanup_state") in {"not_started", "rolled_back", CLEANUP_UNKNOWN}:
            raise CleanupFailure(reply.get("message") or "Rhino could not clean the temp layer.", reply["cleanup_state"])
        counts = reply.get("cleanup")
        if (
            reply.get("status") != "success"
            or not isinstance(counts, dict)
            or not all(type(counts.get(key)) is int and counts[key] >= 0 for key in ("deleted_layers", "deleted_objects"))
        ):
            raise ValueError("Could not confirm the Rhino temp cleanup result.")
    except CleanupFailure:
        raise
    except Exception as exc:
        raise CleanupFailure(str(exc), CLEANUP_UNKNOWN if dispatched else "not_started") from exc


def folder_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("artifact_name must be a nonempty folder name.")
    name = name.strip()
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name.endswith((".", " ")) or name in {".", ".."}:
        raise ValueError("artifact_name must be one Windows folder name, not a path.")
    # All runtime hosts are local Windows processes using the user's local date.
    return name if re.match(r"^\d{6}_", name) else datetime.now().strftime("%y%m%d_") + name


class PlanArtifacts:
    """Shared Plan operations. The runtime supplies atomic recovery-file I/O."""

    def __init__(self, store, root, rename_path, read_json, write_json):
        self.store = store
        self.root = root
        self.rename_path = rename_path
        self.read_json = read_json
        self.write_json = write_json

    def recover(self) -> None:
        """Reconcile interrupted filesystem moves with committed DB ownership."""
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._recover_rename(db)

    def _recover_rename(self, db):
        try:
            intent = self.read_json(self.rename_path)
        except FileNotFoundError:
            return
        if intent.get("schema") != "almond-workspace-rename":
            raise ValueError("Invalid workspace rename recovery record.")
        plan = self.store._read_generation_plan(db, intent["plan_id"])
        original, destination = intent["original"], intent["destination"]
        source = project_path(original, base=self.root)
        target = self.artifact_root(destination)
        if source.parent not in {project_path(p, base=self.root) for p in (ARTIFACT_ROOT, "tmp", ".almond/tmp")}:
            raise ValueError("Invalid workspace rename recovery source.")
        if plan is None or plan["plan_artifact_dir"] not in (original, destination):
            raise ValueError("Workspace rename recovery conflicts with current Plan ownership.")
        if intent["source_existed"]:
            expected, other = (source, target) if plan["plan_artifact_dir"] == original else (target, source)
            if expected.exists() == other.exists():
                raise ValueError("Workspace rename recovery requires exactly one owned folder; preserve both paths for review.")
            if other.exists():
                expected.parent.mkdir(parents=True, exist_ok=True)
                other.rename(expected)
        self.rename_path.unlink()

    def artifact_root(self, value: str) -> Path:
        target = project_path(value, base=self.root)
        if target.parent != project_path(ARTIFACT_ROOT, base=self.root):
            raise ValueError(
                "Plan artifacts must be under .almond/produced. "
                "Use plan_09-rename_artifact_folder tool with this Plan ID to migrate its legacy folder."
            )
        return target

    def _claim_folder(self, db, plan, artifact_name):
        plan_id = plan["plan_id"]
        directory = plan["plan_artifact_dir"]
        if not directory:
            basis = plan["title"] or plan["goal"] or plan["grounding"]
            label = artifact_name or re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", basis)[:60].strip(". ") or "work"
            directory = ARTIFACT_ROOT + "/" + folder_name(label)
            existing = db.execute("SELECT 1 FROM generation_plans WHERE artifact_dir = ? COLLATE NOCASE", (directory,)).fetchone()
            if existing or project_path(directory, base=self.root).exists():
                if artifact_name:
                    raise ValueError("That artifact folder is already in use; choose another name.")
                directory += "_" + plan_id.removeprefix("plan_")
            if project_path(directory, base=self.root).exists():
                raise ValueError("The artifact folder already exists and is not owned by this Plan.")
            db.execute("UPDATE generation_plans SET artifact_dir = ? WHERE plan_id = ?", (directory, plan_id))
            plan = self.store._record_generation_revision(db, plan_id, "set_artifact_dir")
        else:
            self.artifact_root(directory)
            if artifact_name and directory != ARTIFACT_ROOT + "/" + folder_name(artifact_name):
                raise ValueError("This Plan already owns an artifact folder. Use plan_09-rename_artifact_folder tool to rename it.")
        return plan

    def set_working(
        self,
        plan_id: str,
        mode: str = "continue",
        feedback: str = "",
        artifact_name: str = "",
    ) -> dict:
        if mode not in ("continue", "new_version"):
            raise ValueError("mode must be 'continue' or 'new_version'.")
        if not isinstance(feedback, str):
            raise ValueError("feedback must be text.")
        if not isinstance(artifact_name, str):
            raise ValueError("artifact_name must be text.")

        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            plan = self.store._read_generation_plan(db, plan_id)
            if plan is None:
                raise KeyError(f"Unknown plan_id: {plan_id}")
            self._recover_rename(db)
            plan = self._claim_folder(db, plan, artifact_name)
            plan_dir = plan["plan_artifact_dir"]

            if mode == "continue":
                version_no = plan["version_no"]
                version_dir = f"{plan_dir}/v{version_no:02d}"
                target_path = project_path(version_dir, base=self.root)
                if target_path.exists() and not target_path.is_dir():
                    raise ValueError("The version artifact path exists and is not a directory.")
                new_feedback = feedback if feedback else plan["feedback"]
                changed = (version_dir != plan["artifact_dir"]) or (new_feedback != plan["feedback"])
                if changed:
                    db.execute(
                        "UPDATE plan_versions SET artifact_dir = ?, feedback = ? WHERE plan_id = ? AND version_no = ?",
                        (version_dir, new_feedback, plan_id, version_no),
                    )
                    plan = self.store._record_generation_revision(db, plan_id, "set_working")
            else:
                version_no = plan["version_no"] + 1
                version_dir = f"{plan_dir}/v{version_no:02d}"
                target_path = project_path(version_dir, base=self.root)
                if target_path.exists():
                    raise ValueError(
                        "The next version folder already exists; preserve or relocate those files before creating a new version."
                    )
                now = _utc_now()
                db.execute(
                    """
                    INSERT INTO plan_versions(
                        plan_id, version_no, grounding, goal, artifact_dir, feedback,
                        status, revision, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'pending', 1, ?, ?)
                    """,
                    (plan_id, version_no, plan["grounding"], plan["goal"], version_dir, feedback, now, now),
                )
                db.execute(
                    "UPDATE generation_plans SET version_no = ?, updated_at = ? WHERE plan_id = ?",
                    (version_no, now, plan_id),
                )
                plan = self.store._record_generation_revision(
                    db, plan_id, "new_version", bump_revision=False
                )

        project_path(plan["artifact_dir"], base=self.root).mkdir(parents=True, exist_ok=True)
        return plan

    def rename(self, name: str, plan_id: str) -> dict:
        self.recover()
        destination = ARTIFACT_ROOT + "/" + folder_name(name)
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            plan = self.store._read_generation_plan(db, plan_id)
            if not plan or not plan["plan_artifact_dir"]:
                raise ValueError("Select an existing Plan artifact folder before renaming it.")
            original = plan["plan_artifact_dir"]
            source, target = project_path(original, base=self.root), project_path(destination, base=self.root)
            if source == target:
                return {"artifact_dir": original}
            if plan["version_no"] > 1:
                raise ValueError(
                    "Cannot rename a Plan folder after creating additional versions; earlier version file paths must remain unchanged."
                )
            if target.exists() or db.execute("SELECT 1 FROM generation_plans WHERE artifact_dir = ? COLLATE NOCASE", (destination,)).fetchone():
                raise ValueError("The target artifact folder already exists or belongs to another Plan.")
            allowed_roots = {project_path(relative, base=self.root) for relative in (ARTIFACT_ROOT, "tmp", ".almond/tmp")}
            if source.parent not in allowed_roots:
                raise ValueError("Only a directly owned Plan artifact folder can be renamed.")

            def rewrite(ref):
                if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", ref) and not re.match(r"^[A-Za-z]:[/\\]", ref):
                    return ref
                value = ntpath.normpath(relative_path(ref, str(self.root))).replace("\\", "/")
                prefix = ntpath.normpath(original).replace("\\", "/")
                key, prefix_key = ntpath.normcase(value), ntpath.normcase(prefix)
                matches = key == prefix_key or key.startswith(prefix_key + "\\")
                return destination + value[len(prefix):] if matches else ref

            def rewrite_typed_ref(ref):
                kind, marker, value = ref.partition(":")
                if not marker or re.match(r"^[A-Za-z]:[/\\]", ref):
                    return rewrite(ref)
                if kind.strip().casefold() not in {"file", "파일"}:
                    return ref
                path = value.lstrip()
                return kind + marker + value[:len(value) - len(path)] + rewrite(path) if path else ref

            for row in db.execute(
                """
                SELECT r.snapshot_json FROM plan_revisions r
                JOIN generation_plans p ON p.plan_id = r.plan_id
                WHERE r.version_no < p.version_no
                """
            ):
                snapshot = json.loads(row[0])
                refs = snapshot.get("artifact_refs", [])
                typed = [*snapshot.get("input_refs", []), *snapshot.get("output_refs", [])]
                if any(rewrite(ref) != ref for ref in refs) or any(rewrite_typed_ref(ref) != ref for ref in typed):
                    raise ValueError("Cannot rename a folder referenced by a past version; its file paths must remain unchanged.")

            try:
                self.write_json(
                    self.rename_path,
                    {
                        "schema": "almond-workspace-rename",
                        "plan_id": plan_id,
                        "original": original,
                        "destination": destination,
                        "source_existed": source.exists(),
                    },
                )
                if source.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source.rename(target)
                for row in db.execute("SELECT plan_id FROM generation_plans").fetchall():
                    current = self.store._read_generation_plan(db, row["plan_id"])
                    if current is None:
                        continue
                    refs = [rewrite(ref) for ref in current["artifact_refs"]]
                    inputs = [rewrite_typed_ref(ref) for ref in current["input_refs"]]
                    outputs = [rewrite_typed_ref(ref) for ref in current["output_refs"]]
                    ver_dir = current["artifact_dir"]
                    new_ver_dir = rewrite(ver_dir) if ver_dir else ""
                    new_plan_dir = destination if current["plan_id"] == plan_id else current["plan_artifact_dir"]
                    changed = (
                        current["plan_id"] == plan_id
                        or refs != current["artifact_refs"]
                        or inputs != current["input_refs"]
                        or outputs != current["output_refs"]
                        or new_ver_dir != ver_dir
                    )
                    if changed:
                        db.execute(
                            "UPDATE generation_plans SET artifact_dir = ? WHERE plan_id = ?",
                            (new_plan_dir, current["plan_id"]),
                        )
                        db.execute(
                            """
                            UPDATE plan_versions
                            SET artifact_dir = ?, artifact_refs_json = ?, input_refs_json = ?, output_refs_json = ?
                            WHERE plan_id = ? AND version_no = ?
                            """,
                            (
                                new_ver_dir,
                                _json(refs),
                                _json(inputs),
                                _json(outputs),
                                current["plan_id"],
                                current["version_no"],
                            ),
                        )
                        self.store._record_generation_revision(db, current["plan_id"], "rename_artifact_folder")
                db.commit()
            except BaseException:
                db.rollback()
                self.recover()
                raise
        self.rename_path.unlink(missing_ok=True)
        return {"artifact_dir": destination, "previous_artifact_dir": original}


def register(mcp, runtime, send):
    def workspace():
        if runtime is None or runtime.workspace is None:
            raise RuntimeError("The project workspace is not connected.")
        return runtime.workspace

    @public_tool(mcp, "plan_03-set_working")
    def set_working(
        plan_id: str,
        mode: Literal["continue", "new_version"] = "continue",
        feedback: str = "",
        cleanup_temp: StrictBool = False,
        artifact_name: str = "",
    ) -> dict:
        try:
            model_path = None
            if cleanup_temp:
                if send is None:
                    raise DocumentConnectionRequired
                model_path = bound_model_path()
            plan = workspace().set_working(plan_id, mode=mode, feedback=feedback, artifact_name=artifact_name)
        except DocumentConnectionRequired:
            return {**document_required(), "changed": False, "cleanup_state": "not_started"}
        except Exception as exc:
            return error_payload(str(exc))

        result = {
            "status": "executed",
            "plan_id": plan["plan_id"],
            "version_no": plan["version_no"],
            "revision": plan["revision"],
            "plan_artifact_dir": plan["plan_artifact_dir"],
            "artifact_dir": plan["artifact_dir"],
            "working": True,
            "title": plan["title"],
            "grounding": plan["grounding"],
            "goal": plan["goal"],
            "feedback": plan["feedback"],
            "plan_status": plan["status"],
        }
        if model_path is not None:
            try:
                cleanup_temp_layers(send, model_path)
            except CleanupFailure as exc:
                detail = (
                    "the Temp cleanup result is unknown"
                    if exc.state == CLEANUP_UNKNOWN
                    else "Temp cleanup did not complete"
                )
                return {
                    **error_payload(
                        f"The working Plan version was set, but {detail}. Check the Rhino document before continuing.",
                        error_code=TEMP_CLEANUP_FAILED,
                    ),
                    "changed": True,
                    "cleanup_state": exc.state,
                    "requires_reconciliation": True,
                    "plan_id": plan["plan_id"],
                    "version_no": plan["version_no"],
                    "artifact_dir": plan["artifact_dir"],
                    "working": True,
                    "next_step_guide": (
                        "Check the Plan with plan_05-get tool and inspect Rhino's Temp tree with "
                        "context_04-get_project_info tool (option=['layer_tree']), or directly in Rhino. "
                        "Resolve Temp before continuing."
                    ),
                }
        return result

    @public_tool(mcp, "plan_09-rename_artifact_folder")
    def rename_artifact_folder(name: str, plan_id: str = "") -> dict:
        return {"status": "success", **workspace().rename(name, plan_id)}
