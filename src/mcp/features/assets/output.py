"""Public projections shared by the asset shortlist and details."""

import math

from almond_mcp.features.assets.model_index import display_category, display_name


_DETAIL_FIELDS = (
    "asset_id", "product", "variant", "asset_dimension", "match_status", "source_only",
    "model_status", "verification_issue", "conversion_target", "drawing_roles", "description",
)


def _finite_number(value) -> bool:
    return type(value) is int or type(value) is float and math.isfinite(value)


def search_record(asset: dict) -> dict:
    volume = asset.get("volume_m3")
    return {"name": display_name(asset), "category": display_category(asset),
            "volume_m3": volume if _finite_number(volume) else None}


def name_candidate(asset: dict) -> dict:
    return {"asset_id": asset["asset_id"], "name": display_name(asset), "category": display_category(asset)}


def detail_record(asset: dict, *, drawing_present: bool, model_present: bool) -> dict:
    record = {key: asset[key] for key in _DETAIL_FIELDS if key in asset}
    record.update(search_record(asset))
    record["2d_ready"] = drawing_present
    record["3d_ready"] = model_present
    dimensions = asset.get("dimensions_mm")
    if isinstance(dimensions, dict):
        measured = {key: value for key, value in dimensions.items() if _finite_number(value)}
        if measured:
            record["dimensions_mm"] = measured
    tags = asset.get("tags")
    if isinstance(tags, list):
        record["tag"] = [tag for tag in tags if isinstance(tag, str)]
    return record
