"""Publish each document connection's selection after the shared Plan commits."""
from pathlib import Path
import re
from uuid import uuid4

from almond_mcp.managed_paths import project_path
from almond_mcp.plan.workspace import PlanArtifacts
from project import read_json, write_json


class Workspace:
    def __init__(self, locations: dict, store):
        self.locations, self.store = locations, store
        self.root = Path(locations["project_dir"])
        self.state_path = Path(locations["session_dir"]) / "work.json"
        self.artifacts = PlanArtifacts(store, self.root, Path(locations["storage"]) / "workspace-rename.json",
                                       read_json, write_json)
        self.loop_path = self.state_path.with_name("workspace-loop.json")

    def _read_loop(self):
        try:
            intent = read_json(self.loop_path)
        except FileNotFoundError:
            return None
        if (intent.get("schema") != "almond-workspace-loop"
                or not isinstance(intent.get("transition_id"), str)
                or not re.fullmatch(r"[0-9a-f]{32}", intent["transition_id"])):
            raise ValueError("Invalid workspace Loop recovery record.")
        plan = self.store.get_loop_transition(intent["transition_id"])
        if plan and (plan["plan_id"] != intent["plan_id"] or plan["loop_no"] != intent["loop_no"]):
            raise ValueError("Workspace Loop receipt does not match its intent.")
        return intent, plan

    def _recover_loop(self):
        pending = self._read_loop()
        if pending is None:
            return None
        intent, plan = pending
        if plan is None:
            self.loop_path.unlink()
            return None
        self._publish(plan, "")
        return intent, plan

    def current(self) -> dict:
        self.artifacts.recover()
        self._recover_loop()
        try:
            state = read_json(self.state_path)
        except FileNotFoundError:
            return {"plan_id": "", "step_id": "", "artifact_dir": ""}
        plan = self.store.get_plan(state["plan_id"])
        if plan is None:
            raise ValueError("The selected Plan no longer exists.")
        selected = state.get("loop_no", 0)
        current = plan["loop_no"]
        if selected != current:
            plan = self.store.get_plan(state["plan_id"], loop_no=selected)
            if plan is None:
                raise ValueError("The selected Loop no longer exists; select current work again.")
        return {"plan_id": state["plan_id"], "step_id": state.get("step_id", ""),
                "loop_no": selected, "read_only": selected != current,
                "plan_artifact_dir": plan["artifact_dir"], "artifact_dir": plan["loop_artifact_dir"]}

    def artifact_path(self, work=None) -> Path:
        work = self.current() if work is None else work
        if work.get("read_only"):
            raise ValueError("The selected Loop is now read-only. Select the current Loop before writing artifacts.")
        value = work["artifact_dir"]
        if not value:
            raise ValueError("Select a Plan with plan_10-set_working tool before writing artifacts.")
        self.artifacts.artifact_root(work["plan_artifact_dir"])
        return project_path(value, base=self.root)

    def select(self, plan_id: str, step_id: str = "", artifact_name: str = "", loop_no: int | None = None) -> dict:
        pending = self._read_loop()
        result = self.artifacts.select(plan_id, step_id, artifact_name, loop_no)
        if pending:
            # Finish the old committed transition before publishing its replacement.
            _, prior = pending
            if prior:
                self._publish(prior, "")
            self.loop_path.unlink()
        self._publish(result, step_id)
        return result

    def _publish(self, plan, step_id):
        write_json(self.state_path, {"plan_id": plan["plan_id"], "step_id": step_id, "loop_no": plan["loop_no"]})

    def execute_looping(self, plan_id: str, resume: bool = False, feedback: str = "", artifact_name: str = "") -> dict:
        if type(resume) is not bool or not isinstance(feedback, str):
            raise ValueError("resume must be boolean and feedback must be text.")
        recovered = self._recover_loop()
        if recovered:
            intent, plan = recovered
            if (plan_id, resume, feedback, artifact_name) == (
                    intent["plan_id"], intent["resume"], intent["requested_feedback"], intent["artifact_name"]):
                result = self.artifacts.loop_result(plan)
                self.loop_path.unlink(missing_ok=True)
                return result

        def record_intent(number, effective_feedback):
            transition_id = uuid4().hex
            write_json(self.loop_path, {"schema": "almond-workspace-loop", "transition_id": transition_id,
                "plan_id": plan_id, "loop_no": number, "resume": resume, "feedback": effective_feedback,
                "requested_feedback": feedback, "artifact_name": artifact_name})
            return transition_id

        plan = self.artifacts.start_loop(plan_id, resume, feedback, artifact_name, record_intent)
        self._publish(plan, "")
        result = self.artifacts.loop_result(plan)
        self.loop_path.unlink(missing_ok=True)
        return result

    def rename(self, name: str, plan_id: str = "") -> dict:
        return self.artifacts.rename(name, plan_id or self.current()["plan_id"])
