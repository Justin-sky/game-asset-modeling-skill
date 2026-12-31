"""Run with python -m unittest discover -s tests -v from the repository root."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / "skills" / "game-asset-modeling" / "scripts"
sys.path.insert(0, str(TOOLS))
import compare_views as views
import mesh_audit as meshes


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def cli(self, script, *args, expected=0):
        result = subprocess.run(
            [sys.executable, str(TOOLS / script), *args],
            capture_output=True, text=True, cwd=self.folder,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout


class Views(Case):
    def setUp(self):
        super().setUp()
        self.a = np.zeros((4, 6, 4), dtype=np.uint8)
        self.b = self.a.copy()
        self.a[1:3, 1:4] = [30, 80, 0, 255]
        self.b[1:3, 2:5] = [10, 90, 3, 255]

    def test_moved_shape_and_color(self):
        stats, *_ = views.measure(self.a, self.b)
        self.assertEqual(stats["size_px"], [6, 4])
        self.assertEqual(stats["extra_px"], 2)
        self.assertEqual(stats["missing_px"], 2)
        self.assertEqual(stats["iou"], 0.5)
        self.assertEqual(stats["common_rgb"], {"pixels": 4, "mean_abs_rgb": [20, 10, 3]})

    def test_explicit_masks_and_region(self):
        paths = [self.folder / name for name in ("a.png", "b.png", "region.png")]
        region = np.zeros_like(self.a[..., 3])
        region[:, 2] = 255
        for arr, path in zip((self.a[..., 3], self.b[..., 3], region), paths):
            Image.fromarray(arr).save(path)
        self.a[..., 3] = self.b[..., 3] = 255
        stats, *_ = views.measure(self.a, self.b, paths[:2], regions=[("edge", paths[2])])
        self.assertEqual(stats["regions"]["edge"]["pixels"], 2)
        self.assertEqual(stats["iou"], 0.5)

    def test_no_intersection(self):
        self.a[:, 2:] = 0
        stats, *_ = views.measure(self.a, self.b)
        self.assertEqual(stats["iou"], 0)
        self.assertIsNone(stats["common_rgb"]["mean_abs_rgb"])

    def test_threshold(self):
        self.b[1:3, 4, 3] = 127
        self.assertEqual(views.measure(self.a, self.b)[0]["extra_px"], 0)
        self.assertEqual(views.measure(self.a, self.b, threshold=127)[0]["extra_px"], 2)

    def test_invalid_views(self):
        for bad in (self.b[1:], np.zeros_like(self.a), np.full_like(self.a, 255)):
            with self.subTest(shape=bad.shape), self.assertRaises(ValueError):
                views.measure(self.a, bad)

    def test_html_is_standalone_and_write_once(self):
        src = self.folder / "view.png"
        out = self.folder / "check.html"
        Image.fromarray(self.a).save(src)
        args = ("compare_views.py", src, src, "--html", out)
        self.assertEqual(json.loads(self.cli(*args))["iou"], 1)
        page = out.read_bytes()
        self.assertEqual(page.count(b"data:image/png;base64,"), 3)
        self.cli(*args, expected=2)
        self.assertEqual(out.read_bytes(), page)


class Mesh(Case):
    def test_obj_and_budget_exits(self):
        path = self.folder / "box.obj"
        trimesh.creation.box(extents=(1, 2, 3)).export(path)
        result = json.loads(self.cli("mesh_audit.py", path, "--max-triangles", "12"))
        self.assertEqual(result["size_in_file_units"], [1, 2, 3])
        self.assertFalse(result["over_budget"])
        self.assertEqual(result["instances"][0]["edges_by_index"]["boundary"], 0)
        over = self.cli("mesh_audit.py", path, "--max-triangles", "11", expected=1)
        self.assertTrue(json.loads(over)["over_budget"])

    def test_instanced_glb_world_bounds(self):
        path = self.folder / "boxes.glb"
        scene = trimesh.Scene()
        scene.add_geometry(trimesh.creation.box(), geom_name="box", node_name="a")
        shift = trimesh.transformations.translation_matrix([3, 0, 0])
        scene.graph.update(frame_to="b", geometry="box", matrix=shift)
        scene.export(path)
        result = meshes.audit(path)
        self.assertEqual(result["unique_mesh_triangles"], 12)
        self.assertEqual(result["instance_triangles"], 24)
        self.assertEqual(result["size_in_file_units"], [4, 1, 1])

    def test_seam_split_vertices(self):
        points = np.array([[0,0,0], [1,0,0], [0,1,0], [1,0,0], [1,1,0], [0,1,0]])
        result = meshes.inspect_mesh(points, np.array([[0,1,2], [3,4,5]]))
        self.assertEqual(result["edges_by_index"]["boundary"], 6)
        self.assertEqual(result["edges_by_exact_position"]["boundary"], 4)

    def test_coincident_and_nonmanifold(self):
        points = np.array([[0,0,0], [1,0,0], [0,1,0], [0,0,1]])
        result = meshes.inspect_mesh(points, np.array([[0,1,2], [2,1,0], [0,1,3]]))
        self.assertEqual(result["coincident_faces"], 1)
        self.assertEqual(result["edges_by_index"]["over_two_faces"], 1)

    def test_degenerate_obj(self):
        path = self.folder / "line.obj"
        path.write_text("v 0 0 0\nv 1 0 0\nv 2 0 0\nf 1 2 3\n", encoding="ascii")
        result = json.loads(self.cli("mesh_audit.py", path, expected=1))
        self.assertEqual(result["instances"][0]["degenerate_ids_first_10"], [0])

    def test_invalid_input(self):
        self.cli("mesh_audit.py", "bad.fbx", expected=2)
        with self.assertRaises(ValueError):
            meshes.audit(self.folder / "not_read.obj", area_epsilon=float("nan"))


if __name__ == "__main__":
    unittest.main()
