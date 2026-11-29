"""Register asset tools and resources against the calling server's live context."""
from almond_mcp.tool_response import error_payload
from almond_mcp.query_output import query_output, validate_field_groups
from almond_mcp.features.assets.output import GROUPS, project, search_record
from almond_mcp.tool_declarations import public_tool
from almond_mcp.public_names import public_tool_name

import json
import math
from pathlib import Path
from typing import Literal

from fastmcp.resources import ResourceContent, ResourceResult

from almond_mcp.features.structure import asset_loads
from almond_mcp import managed_paths
from almond_mcp.features.assets import asset_passport
from almond_mcp.features.assets import drawing_assets, drafting, model_index
from almond_mcp.features.assets.mutation import send_placement
from almond_mcp.features.exchange import exchange
from almond_mcp.features.exchange.tools import Exchange


EXPORT_FAILURE = 'Asset files and manifest were published. Reconnect to refresh the index; do not repeat registration: {0}'
MISSING_DRAWING = 'No stored drawing for this asset'
MIN_DRAWING_ASSET_EXTRACT = 4


def register(mcp, context):
    """Register the existing asset API without freezing mutable server services."""

    @public_tool(mcp, annotations={'readOnlyHint': True, 'openWorldHint': False})
    def search_drawing_assets(
        query: str = "",
        category: str = "",
        asset_dimension: Literal["2d", "3d", "all"] = "all",
        max_width_mm: float = 0,
        max_depth_mm: float = 0,
        max_height_mm: float = 0,
        limit: int = 10,
        offset: int = 0,
        asset_id: str | None = None,
    ) -> str:
        if asset_id is not None:
            return json.dumps(_drawing_details(asset_id))

        try:
            page = model_index.for_context(context).search_page(
                query=query,
                category=category,
                asset_dimension=asset_dimension,
                max_width_mm=max_width_mm,
                max_depth_mm=max_depth_mm,
                max_height_mm=max_height_mm,
                limit=limit,
                offset=offset,
            )
        except ValueError as exc:
            return json.dumps(error_payload(str(exc), error_code="invalid_arguments"))
        page["assets"] = [search_record(asset) for asset in page["assets"]]
        return json.dumps(page)


    @public_tool(mcp, annotations={'readOnlyHint': True, 'openWorldHint': False})
    @query_output(preserve_cross_drive_fields=managed_paths.ASSET_LIBRARY_PATHS)
    def get_drawing_asset(asset_id: str, field_groups: list[str] | None = None) -> str:
        validate_field_groups(field_groups, GROUPS)
        index = model_index.for_context(context)
        asset = index.get(asset_id)
        if not asset:
            return json.dumps(project(error_payload(f"Unknown drawing asset_id: {asset_id}"), field_groups))
        return json.dumps(project({"status": "success", "asset": index.public_record(asset)}, field_groups))


    def _extract_drawing_asset(source_path: str, normalized_path: str, output_path: str) -> dict:
        rhino_context = json.loads(context._send_and_receive(b'{"type":"get_rhino_context","selection_limit":0}'))
        version = rhino_context.get("capabilities", {}).get("drawing_asset_extract", 0)
        if rhino_context.get("status") != "success" or version < MIN_DRAWING_ASSET_EXTRACT:
            raise ValueError(
                f"Load a Bridge with drawing_asset_extract >= {MIN_DRAWING_ASSET_EXTRACT} "
                "to preserve visibility before registering or refreshing a 3DM asset"
            )
        response = context._send_and_receive(json.dumps({"type": "drawing_asset_extract",
            "source_path": source_path, "normalized_path": normalized_path,
            "output_path": output_path}).encode("utf-8"), timeout=90.0)
        if len(response.encode("utf-8")) > 262144:
            raise ValueError("Native extraction acknowledgement exceeds 256 KiB")
        return json.loads(response)


    @public_tool(mcp, annotations={'destructiveHint': True, 'openWorldHint': False})
    def register_drawing_asset(source_3dm: str, asset_id: str, name: str,
                               category: str = "other", tags: list[str] | None = None,
                               description: str = "", source_url: str = "",
                               replace_existing: bool = False, preparation_job: str = "") -> dict:
        try:
            if asset_id in context.diagram_asset_indexer.assets:
                raise ValueError('This asset ID belongs to the separate Diagram collection')
            legacy = context.generated_asset_indexer.get(asset_id)
            previous = context.drawing_asset_indexer.get(asset_id)
            if previous and model_index.is_model_source(previous) and Path(previous.get("file", "")).suffix.lower() != ".3dm":
                legacy = previous
            result = drawing_assets.register_prepared_3dm(Path(context.DRAWING_LIBRARY_DIR),
                source_3dm=source_3dm, asset_id=asset_id, name=name, category=category,
                tags=tags, description=description, source_url=source_url,
                replace_existing=replace_existing, preparation_job=preparation_job,
                extract=_extract_drawing_asset, legacy_source=legacy)
        except drawing_assets.PublicationUnconfirmed as exc:
            return {"status": "error", "registration_applied": None, "requires_reconciliation": True,
                    "error_code": "asset_publication_unconfirmed", "message": str(exc)}
        except Exception as exc:
            return {"status": "error", "registration_applied": False, "message": str(exc)}
        try:
            context.drawing_asset_indexer._load()
        except Exception as exc:
            return {**result, "status": "error", "registration_applied": True,
                    "live_index_refreshed": False,
                    "message": EXPORT_FAILURE.format(exc)}
        return {**result, "registration_applied": True, "live_index_refreshed": True}


    @public_tool(mcp, annotations={'destructiveHint': True, 'openWorldHint': False})
    def refresh_asset(asset_id: str) -> dict:
        try:
            result = drawing_assets.refresh_registered_asset(Path(context.DRAWING_LIBRARY_DIR),
                asset_id, extract=_extract_drawing_asset)
        except drawing_assets.PublicationUnconfirmed as exc:
            return {"status": "error", "registration_applied": None, "requires_reconciliation": True,
                    "error_code": "asset_publication_unconfirmed", "message": str(exc)}
        except Exception as exc:
            return {"status": "error", "registration_applied": False, "message": str(exc)}
        try:
            context.drawing_asset_indexer._load()
        except Exception as exc:
            return {**result, "status": "error", "live_index_refreshed": False,
                    "message": EXPORT_FAILURE.format(exc)}
        return {**result, "live_index_refreshed": True}


    def list_assets(
        category: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> str:
        """
    Lists the redistributable generated asset library: 3D entourage (people,
    trees, vehicles), site furniture, columns, balustrades,
    sanitary/kitchen fixtures, and unbranded
    furniture placeholders. Every asset is a GLB normalised to real-world
    millimetres with a measured spatial contract and an Almond material_id,
    so placement, collision checks and material restore work without any
    third-party download. Place with place_asset.
    """
        page = context.retrieval_store.search_assets(
            library_id="generated_assets",
            category=category,
            limit=limit,
            offset=offset,
        )
        return json.dumps({
            "library_id": "generated_assets",
            "purpose": "redistributable generated entourage, components and fixtures",
            "license": "CC-BY-4.0",
            **page,
        })


    def search_assets(
        query: str = "",
        category: str = "",
        max_width_mm: float = 0,
        max_depth_mm: float = 0,
        max_height_mm: float = 0,
        limit: int = 10,
        offset: int = 0,
    ) -> str:
        """Searches only the generated asset library (FTS over product, variant,
    category and tags; dimension filters use the measured GLB bounds)."""
        return json.dumps(context.retrieval_store.search_assets(
            query=query,
            library_id="generated_assets",
            category=category,
            max_width_mm=max_width_mm,
            max_depth_mm=max_depth_mm,
            max_height_mm=max_height_mm,
            limit=limit,
            offset=offset,
        ))


    def recommend_assets(
        query: str = "", category: str = "", room_type: str = "",
        width_mm: float = 0, depth_mm: float = 0, height_mm: float = 0,
        max_triangles: int = 0, include_clearances: bool = True, limit: int = 5,
    ) -> dict:
        """Shortlist available models with explicit reasons, quality notes and fit
    options. Query matches product/variant/tags; room_type is an inferred usage
    filter (e.g. living_room, dining_room, office, bathroom, landscape).
    Supply width AND depth for rectangular fit at 0/90 degrees; height 0 is
    unbounded. Authored clearances count by default. No Rhino connection needed.
    """
        try:
            return asset_passport.recommend(
                list(context.generated_asset_indexer.assets.values()), query, category, room_type,
                width_mm, depth_mm, height_mm, max_triangles, include_clearances, limit)
        except ValueError as exc:
            return error_payload(str(exc))


    def get_asset_passport(asset_id: str) -> dict:
        """Read portable asset metadata: measured vs nominal dimensions, provenance,
    materials, spatial contract, usage suggestions, quality limits and rights."""
        asset = context.generated_asset_indexer.get(asset_id)
        if not asset:
            return error_payload(f"Unknown generated asset_id: {asset_id}")
        if not asset.get("passport"):
            return error_payload('Library has no passport; upgrade the asset pack.')
        out = {"status": "success", "passport": asset["passport"],
               "file_available": asset.get("file_available", False),
               "preview_uri": f"almond://assets/{asset_id}/preview"}
        try:
            table = asset_loads.LoadTable.from_library(context.GENERATED_LIBRARY_DIR)
            entry = table.lookup(asset_id, asset.get("category", ""))
            if entry:
                out["structural_loads"] = {**entry, "basis": table.basis}
        except Exception:
            pass
        return out


    def evaluate_asset_fit(
        asset_id: str, width_mm: float, depth_mm: float, height_mm: float = 0,
        rotation_degrees: float = 0, include_clearances: bool = True,
    ) -> dict:
        """Check one model's rotated clearance envelope against a rectangle in mm.
    This is a preflight size check, not obstacle detection or code certification.
    Mounting heights and actual scene positions are not evaluated."""
        asset = context.generated_asset_indexer.get(asset_id)
        if not asset:
            return error_payload(f"Unknown generated asset_id: {asset_id}")
        try:
            return {"status": "success", **asset_passport.evaluate_fit(
                asset, width_mm, depth_mm, height_mm, rotation_degrees, include_clearances)}
        except ValueError as exc:
            return error_payload(str(exc))


    def get_asset_sources(asset_id: str) -> dict:
        """Get original recorded provider/task IDs, prompt, transformations and evidence gaps.
    Includes Higgsfield image job IDs where recorded before the Meshy stage.
    This is local evidence, not an independent provider/account verification."""
        path = Path(context.GENERATED_LIBRARY_DIR)/"source-register.json"
        if not path.exists():
            return error_payload('Source register missing; update the asset pack')
        data = json.loads(path.read_text(encoding="utf-8"))
        record = next((a for a in data["assets"] if a["asset_id"] == asset_id), None)
        if not record:
            return error_payload("Unknown generated asset ID")
        asset = context.generated_asset_indexer.get(asset_id)
        if not asset or record["model_sha256"] != asset["sha256"]:
            return error_payload("Source register is stale for this asset")
        return {"status": "success", "record": record}


    def registered_source(asset, root):
        if not asset:
            return None
        root = Path(root).resolve()
        source = (root / asset["file"]).resolve()
        source.relative_to(root)
        return source


    def registered_drawing(asset_id):
        asset = model_index.for_context(context).assets.get(asset_id)
        if asset and asset.get("drawing_package"):
            root = Path(asset["_library_root"])
            package = drafting.package_file(root, asset["drawing_package"])
            return package, registered_source(asset, root), True
        root = Path(context.DRAFTING_LIBRARY_DIR).resolve()
        try:
            data = json.loads((root/"manifest.json").read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return None
        record = next((a for a in data["assets"] if a["asset_id"] == asset_id), None)
        if not record:
            return None
        # Drafting packages were projected from the generated source, even
        # when the preferred model is now a separately registered 3DM.
        source = registered_source(context.generated_asset_indexer.get(asset_id), context.GENERATED_LIBRARY_DIR)
        return drafting.package_file(root, record["package"]), source, False


    def _drawing_details(asset_id: str) -> dict:
        try:
            drawing = registered_drawing(asset_id)
            if not drawing:
                return error_payload(MISSING_DRAWING)
            package, _, embedded = drawing
            manifest = drafting.read_package_manifest(package)
            if manifest["source"]["asset_id"] != asset_id:
                raise ValueError("Drawing manifest identifies a different asset")
        except (OSError, KeyError, TypeError, ValueError) as exc:
            return error_payload(f"Cannot read the stored drawing: {exc}", error_code="invalid_drawing_package")
        resource = "drawing" if embedded else "assets"
        return {"status": "success", "package_dir": managed_paths.relative_path(str(package), preserve_cross_drive=True),
                "manifest": manifest, "plan_svg_uri": f"almond://{resource}/{asset_id}/drawing/plan/{drafting.PLAN_SCALE}"}


    @mcp.resource("almond://assets/{asset_id}/sources", mime_type="application/json")
    def generation_sources_resource(asset_id: str) -> ResourceResult:
        return ResourceResult([ResourceContent(get_asset_sources(asset_id), mime_type="application/json")])


    @mcp.resource("almond://assets/{asset_id}/drawing/{view}/{scale}", mime_type="image/svg+xml")
    def asset_drawing_resource(asset_id: str, view: str, scale: str) -> ResourceResult:
        if view not in {"plan", "front", "right"} or scale not in {"50", "100"}:
            raise ValueError("Unknown bundled view or scale")
        drawing = registered_drawing(asset_id)
        if not drawing:
            raise ValueError(MISSING_DRAWING)
        package, source, _ = drawing
        content = drafting.read_verified_svg(package, asset_id, view, int(scale), source)
        return ResourceResult([ResourceContent(content.decode("utf-8"), mime_type="image/svg+xml")])


    @mcp.resource("almond://drawing/{asset_id}/drawing/{view}/{scale}", mime_type="image/svg+xml")
    def drawing_asset_view_resource(asset_id: str, view: str, scale: str) -> ResourceResult:
        return asset_drawing_resource(asset_id, view, scale)


    @mcp.resource("almond://assets/catalogue", mime_type="application/json")
    def asset_catalogue_resource() -> ResourceResult:
        """Compact catalogue; retrieve individual passports/previews on demand."""
        return ResourceResult([ResourceContent({"library_id": "model_assets", "assets": [
            {"asset_id": a["asset_id"], "product": a.get("product", a["asset_id"]), "category": a.get("category", "other"),
             "dimensions_mm": a.get("dimensions_mm"), "file_available": a.get("file_available"),
             "model_status": a["model_status"], "source_only": a.get("source_only", False),
             "record_uri": f"almond://repository/{a['asset_id']}"}
            for a in model_index.for_context(context).assets.values()]}, mime_type="application/json")])


    @mcp.resource("almond://assets/{asset_id}/passport", mime_type="application/json")
    def asset_passport_resource(asset_id: str) -> ResourceResult:
        return ResourceResult([ResourceContent(get_asset_passport(asset_id), mime_type="application/json")])


    @mcp.resource("almond://assets/{asset_id}/preview", mime_type="image/png")
    def asset_preview_resource(asset_id: str) -> ResourceResult:
        """Existing Blender preview for a known catalogue id."""
        if asset_id not in context.generated_asset_indexer.assets:
            raise ValueError("Unknown generated asset id")
        root = Path(context.GENERATED_LIBRARY_DIR).resolve()
        preview = (root / "previews" / f"{asset_id}.png").resolve()
        preview.relative_to(root)
        return ResourceResult([ResourceContent(preview.read_bytes(), mime_type="image/png")])


    def get_asset(asset_id: str) -> str:
        """Returns one generated asset's measured dimensions, spatial contract,
    material, generation provenance (Meshy task ids, prompt) and availability."""
        asset = context.retrieval_store.get_asset(asset_id, library_id="generated_assets")
        if not asset:
            return json.dumps(error_payload(f"Unknown generated asset_id: {asset_id}"))
        return json.dumps({"status": "success", "asset": asset})


    @public_tool(mcp)
    def place_drawing_asset(
        asset_id: str,
        x: float = 0,
        y: float = 0,
        z: float = 0,
        rotation_degrees: float = 0,
        scale: float = 1,
        floor: str | None = None,
    ) -> str:
        asset = model_index.for_context(context).get(asset_id)
        if not asset:
            return json.dumps(error_payload(f"Unknown drawing asset_id: {asset_id}"))
        if asset.get("source_only"):
            return json.dumps({"status": "error", "error_code": "asset_needs_conversion",
                "mutation_state": "not_started", "conversion_target": asset["conversion_target"],
                "message": "Convert this source to 3DM, then use "
                           f"{public_tool_name('register_drawing_asset')} tool with the same asset_id before placement."})
        if not asset.get("file_available"):
            return json.dumps(error_payload(f"Drawing asset file is missing for {asset_id}."))
        is_model = asset["asset_dimension"] == "3d"
        if is_model and floor is None:
            return json.dumps({"status": "error", "error_code": "asset_floor_required",
                "mutation_state": "not_started", "message": 'Provide floor for a 3D model asset. Use "" for an empty floor.'})
        if not is_model and floor is not None:
            return json.dumps({"status": "error", "error_code": "asset_floor_not_applicable",
                "mutation_state": "not_started", "message": "Omit floor when placing a 2D asset."})

        numeric_values = [x, y, z, rotation_degrees, scale]
        if not all(
            isinstance(value, (int, float))
            and abs(value) != float("inf")
            and value == value
            for value in numeric_values
        ):
            return json.dumps(error_payload("Placement values must be finite numbers."))
        if scale <= 0 or scale > 100:
            return json.dumps(error_payload("scale must be greater than 0 and no more than 100."))
        if is_model:
            try:
                observed = json.loads(context._send_and_receive(b'{"type":"get_rhino_context","sections":[],"selection_limit":0}'))
                capabilities = observed.get("capabilities", {})
                if observed.get("status") != "success" or capabilities.get("drawing_asset_linked", 0) < 1:
                    return json.dumps({"status": "error", "error_code": "linked_asset_unsupported", "mutation_state": "not_started",
                        "message": "Load a Bridge with drawing_asset_linked=1 before placing a 3DM model asset."})
                if capabilities.get("drawing_asset_instance_floor", 0) < 1:
                    return json.dumps({"status": "error", "error_code": "asset_floor_unsupported", "mutation_state": "not_started",
                        "message": "Load a Bridge with 3D asset instance Floor support before placement."})
            except Exception as exc:
                return json.dumps({"status": "error", "error_code": "linked_asset_not_started", "mutation_state": "not_started", "message": str(exc)})

        result = send_placement(
            context._send_and_receive, asset_id=asset_id, asset=asset, position=(x, y, z),
            rotation_degrees=rotation_degrees, scale=scale, library_id="model_assets",
            action="Drawing asset placement", floor=floor,
            extra_metadata={
                "warehouse_url": asset.get("warehouse_url"),
                "match_status": asset.get("match_status"),
                "sha256": asset.get("sha256"),
            },
        )
        if result.get("error_code") == "asset_needs_refresh" and result.get("mutation_state") == "not_started":
            result["next_tool"] = public_tool_name("refresh_asset")
            # Older loaded plugins still name the private handler in their error.
            if "message" in result:
                result["message"] = result["message"].replace("refresh_asset(asset_id)", result["next_tool"] + " tool")
        return json.dumps(result)


    def place_asset(
        asset_id: str,
        x_mm: float = 0,
        y_mm: float = 0,
        z_mm: float = 0,
        rotation_degrees: float = 0,
        layer: str = "ALMOND-GEN",
    ) -> str:
        """
    Imports a generated-library asset into the open Rhino document and places
    it at a point (contract anchor = bottom centre, mm), restoring its Almond
    material and object metadata and verifying the landed size against the
    contract. Use search_assets to choose an asset_id; afterwards inspect
    the resulting geometry and relevant Rhino views.

    Args:
        asset_id: e.g. "gen-park-bench-1".
        x_mm, y_mm, z_mm: placement point in millimetres.
        rotation_degrees: rotation about world Z.
        layer: destination layer, created if absent.
    """
        asset = context.generated_asset_indexer.get(asset_id)
        if not asset:
            return json.dumps(error_payload(f"Unknown generated asset_id: {asset_id}"))
        if not asset.get("file_available"):
            return json.dumps(error_payload('Model file missing for {0}; run almond-mcp fetch-assets to download it.'.format(asset_id)))
        values = [x_mm, y_mm, z_mm, rotation_degrees]
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
            return json.dumps(error_payload("Placement values must be finite numbers."))
        contract_rel = str(asset.get("contract_file") or "").strip()
        if not contract_rel:
            return json.dumps(error_payload(f"{asset_id} has no contract_file."))
        library_root = Path(context.GENERATED_LIBRARY_DIR).resolve()
        contract_path = (library_root / contract_rel).resolve()
        try:
            contract_path.relative_to(library_root)
            contract = exchange.load_contract(contract_path)
        except Exception as exc:
            return json.dumps(error_payload(str(exc)))
        importer = Exchange(context._send_and_receive, context.material_library, context.exchange_reports)
        result = importer.receive_contract(contract, x_mm, y_mm, z_mm, rotation_degrees, layer)
        if result.get("status") == "success":
            result.update({
                "library_id": "generated_assets",
                "product": asset.get("product"),
                "dimensions_mm": asset.get("dimensions_mm"),
                "clearance_mm": (asset.get("spatial") or {}).get("clearance_mm"),
                "render_material_id": asset.get("render_material_id"),
                "next_step_guide": 'Inspect the placed geometry and relevant Rhino views before concluding the placement is correct.',
            })
        return json.dumps(result)


    def asset_repository():
        from almond_mcp.features.assets.asset_repository import AssetRepository

        return AssetRepository({
            "drawing": Path(context.DRAWING_LIBRARY_DIR),
            "drafting": Path(context.DRAFTING_LIBRARY_DIR),
            "generated": Path(context.GENERATED_LIBRARY_DIR),
        }, model_index=model_index.for_context(context))

    @mcp.resource("almond://repository/{asset_id}")
    def repository_asset_resource(asset_id: str) -> str:
        """Unified object metadata, source evidence, representations and local files."""
        repository = asset_repository()
        record = repository.records.get(asset_id)
        if not record:
            raise ValueError("Unknown repository asset ID")
        record = repository.verify_record(record)
        # HTTP URLs are relative to `almond-mcp library`; provide resolved locations
        # for MCP clients that do not have a browser server running.
        urls = {record["model"], record["preview"], record["contract"], record.get("generation_image"), record.get("source_file")}
        if record["drawing"]:
            urls.add(record["drawing"]["record"])
            for view in record["drawing"]["views"]:
                urls.update([view["svg"], view["dxf"]])
            urls.update(sheet["svg"] for sheet in record["drawing"]["sheets"])
        record["local_files"] = {url: str(repository.files[url][1]) for url in urls if url in repository.files}
        return json.dumps(record)


    return {
        "search_drawing_assets": search_drawing_assets,
        "get_drawing_asset": get_drawing_asset,
        "_extract_drawing_asset": _extract_drawing_asset,
        "register_drawing_asset": register_drawing_asset,
        "refresh_asset": refresh_asset,
        "list_assets": list_assets,
        "search_assets": search_assets,
        "recommend_assets": recommend_assets,
        "get_asset_passport": get_asset_passport,
        "evaluate_asset_fit": evaluate_asset_fit,
        "get_asset_sources": get_asset_sources,
        "generation_sources_resource": generation_sources_resource,
        "asset_drawing_resource": asset_drawing_resource,
        "drawing_asset_view_resource": drawing_asset_view_resource,
        "asset_catalogue_resource": asset_catalogue_resource,
        "asset_passport_resource": asset_passport_resource,
        "asset_preview_resource": asset_preview_resource,
        "get_asset": get_asset,
        "place_drawing_asset": place_drawing_asset,
        "place_asset": place_asset,
        "repository_asset_resource": repository_asset_resource,
    }
