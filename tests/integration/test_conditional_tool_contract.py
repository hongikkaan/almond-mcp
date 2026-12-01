import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
COMPILER = Path("tests/integration/compile_tool_contracts.cjs")
DECLARATIONS = Path("TOOL-DECLARATIONS-CURRENT.md")
CONTRACT = Path("src/mcp/public_contract_data.json")


def test_conditional_tool_contract(tmp_path):
    # Compile the public declarations in an isolated checkout shape.
    for name in (COMPILER, DECLARATIONS, CONTRACT):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
    for name in (COMPILER, DECLARATIONS):
        shutil.copyfile(ROOT / name, tmp_path / name)
    result = subprocess.run(["node", str(tmp_path / COMPILER)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    tools = json.loads((tmp_path / CONTRACT).read_text(encoding="utf-8"))["tools"]

    asset = tools["asset_00-search_list"]["input_schema"]
    capture = tools["capture_05-manipulate_view"]["input_schema"]
    # Root unions hide shared fields in Codex. Preserve a single object input.
    for schema, numbers in ((asset, ("max_width_mm",)), (capture, ("factor", "yaw_deg"))):
        assert schema["type"] == "object" and "anyOf" not in schema
        assert "connection_id" in schema["required"]
        assert all(schema["properties"][name]["type"] == "number" for name in numbers)
