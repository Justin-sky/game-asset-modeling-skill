"""Read a static local GLB or OBJ snapshot and report triangle geometry by instance."""
import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np
import trimesh


def edge_stats(faces):
    # Degenerate triangles do not define usable edges.
    directed = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, counts = np.unique(np.sort(directed, axis=1), axis=0, return_counts=True)
    return {
        "boundary": int((counts == 1).sum()),
        "over_two_faces": int((counts > 2).sum()),
    }


def inspect_mesh(vertices, faces, area_epsilon=0.0):
    if not len(faces) or not len(vertices):
        raise ValueError("empty triangle mesh")
    if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError("invalid vertex coordinate or face index")
    used, inverse = np.unique(faces.ravel(), return_inverse=True)
    points = vertices[used]
    p, q, r = vertices[faces].transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(q - p, r - p), axis=1) * 0.5
    if not np.isfinite(areas).all():
        raise ValueError("non-finite triangle area")
    valid = areas > area_epsilon
    _, locations = np.unique(points, axis=0, return_inverse=True)
    geometric = locations.ravel()[inverse].reshape(-1, 3)[valid]
    unique = np.unique(np.sort(geometric, axis=1), axis=0)
    return {
        "triangles": len(faces),
        "referenced_vertices": len(used),
        "bounds": [points.min(axis=0).tolist(), points.max(axis=0).tolist()],
        "degenerate": int((~valid).sum()),
        "degenerate_ids_first_10": np.flatnonzero(~valid)[:10].tolist(),
        "coincident_faces": len(geometric) - len(unique),
        "edges_by_index": edge_stats(faces[valid]),
        "edges_by_exact_position": edge_stats(geometric),
    }


def audit(path, area_epsilon=0.0, max_triangles=None):
    kind = path.suffix.lower().lstrip(".")
    if kind not in {"obj", "glb"}:
        raise ValueError("use a local OBJ or self-contained GLB")
    if not np.isfinite(area_epsilon) or area_epsilon < 0:
        raise ValueError("area epsilon must be finite and nonnegative")
    if max_triangles is not None and max_triangles < 0:
        raise ValueError("triangle budget must be nonnegative")
    # Pass a stream instead of a file path. No texture, sidecar or network resolution.
    scene = trimesh.load_scene(
        io.BytesIO(path.read_bytes()), file_type=kind, process=False,
        skip_materials=True, allow_remote=False, resolver={},
        **({"group_material": False, "split_objects": True} if kind == "obj" else {}),
    )
    instances, other, unique = [], [], {}
    for name in scene.graph.nodes_geometry:
        matrix, key = scene.graph[name]
        mesh = scene.geometry[key]
        if not isinstance(mesh, trimesh.Trimesh):
            other.append(str(name))
            continue
        vertices = trimesh.transform_points(mesh.vertices, matrix)
        info = inspect_mesh(vertices, np.asarray(mesh.faces), area_epsilon)
        instances.append({"node": str(name), "geometry": str(key), **info})
        unique[key] = info["triangles"]
    if not instances:
        raise ValueError("no triangle mesh instances found")
    bounds = np.array([m["bounds"] for m in instances])
    lower, upper = bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)
    total = sum(m["triangles"] for m in instances)
    return {
        "file": path.name,
        "scope": "static imported geometry, all loaded instances, no visibility or LOD filtering",
        "area_epsilon": area_epsilon,
        "unique_mesh_triangles": sum(unique.values()),
        "instance_triangles": total,
        "max_triangles": max_triangles,
        "over_budget": None if max_triangles is None else total > max_triangles,
        "bounds": [lower.tolist(), upper.tolist()],
        "size_in_file_units": (upper - lower).tolist(),
        "other_nodes": other,
        "instances": instances,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("--area-epsilon", type=float, default=0.0, help="area in squared file units")
    p.add_argument("--max-triangles", type=int, help="limit across ALL loaded instances")
    args = p.parse_args()
    try:
        result = audit(args.model, args.area_epsilon, args.max_triangles)
        print(json.dumps(result, indent=2, allow_nan=False))
    except Exception as exc:
        print(f"mesh_audit: {exc}", file=sys.stderr)
        return 2
    return 1 if result["over_budget"] or any(m["degenerate"] for m in result["instances"]) else 0


if __name__ == "__main__":
    sys.exit(main())
