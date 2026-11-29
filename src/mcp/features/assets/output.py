"""Drawing/repository shortlist fields and explicit detail groups."""
from almond_mcp.public_names import public_tool_name
from almond_mcp.query_output import select_fields, select_records, requires_full_evidence


CORE = {"asset_id", "name", "product", "variant", "category", "file_available",
        "drawing_ready", "drawing_status", "format", "match_status", "asset_dimension",
        "model_status", "source_only", "source_available", "next_tool", "conversion_target", "verification_issue"}
GROUPS = {
    "dimensions": {"dimensions_mm", "dimension_basis", "bounds_mm", "spatial", "clearance_mm"},
    "source": {"source", "source_url", "warehouse_url", "license", "provenance", "sha256"},
    "paths": {"file", "model_path", "source_path"},
    "drawing": {"drawing_roles", "lod", "drawing_package"},
    "metadata": {"metadata", "description", "tags", "series", "material_id", "render_material_id", "passport"},
    "audit": {"created_at", "updated_at", "generated_at", "refreshed_at", "verification_basis"},
}
_SEARCH_FIELDS = ("asset_id", "name", "product", "asset_dimension", "model_status", "drawing_status",
                  "drawing_ready", "source_only", "source_available", "next_tool",
                  "conversion_target", "verification_issue")


def _public_next_tool(record: dict) -> dict:
    if "next_tool" not in record:
        return record
    return {**record, "next_tool": public_tool_name(record["next_tool"])}


def search_record(asset: dict) -> dict:
    record = {key: asset[key] for key in _SEARCH_FIELDS if key in asset}
    if not (record.get("name") or record.get("product")):
        record["name"] = asset["asset_id"]
    record["category"] = asset.get("category") or "other"
    if asset["dimensions_mm"]:
        record["dimensions_mm"] = asset["dimensions_mm"]
    return _public_next_tool(record)


def project(payload: dict, groups: list[str] | None) -> dict:
    if requires_full_evidence(payload):
        return payload
    result = dict(payload)
    for key in ("asset", "assets"):
        if key in result:
            records = result[key]
            records = [_public_next_tool(item) for item in records] if isinstance(records, list) else _public_next_tool(records)
            result[key] = select_records(records, groups, CORE, GROUPS)
    return select_fields(result, groups,
        {"status", "library_id", "purpose", "asset", "assets", "total", "limit", "offset",
         "next_offset", "truncated", "has_more", "asset_id", "hint"}, GROUPS)
