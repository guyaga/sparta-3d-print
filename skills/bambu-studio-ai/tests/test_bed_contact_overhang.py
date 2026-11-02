"""Regression: faces lying on the build plate are not overhangs.

Before the fix, analyze_mesh counted the bottom face of every flat-bottomed
model as a 90-degree overhang, so a plain cube (bottom = 1/6 of its area,
16.7 % > the 10 % threshold) came back "supports: needed".
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts"))

trimesh = pytest.importorskip("trimesh")


def _on_bed(mesh):
    mesh.apply_translation([0, 0, -mesh.bounds[0][2]])
    return mesh


def _cube(size=30.0):
    return _on_bed(trimesh.creation.box(extents=[size, size, size]))


def _cylinder(r=15.0, h=40.0):
    return _on_bed(trimesh.creation.cylinder(radius=r, height=h, sections=64))


def _mushroom():
    """Thin stem with a wide cap: the cap's underside is a large real overhang."""
    stem = trimesh.creation.cylinder(radius=5.0, height=20.0, sections=48)
    stem.apply_translation([0, 0, 10.0])
    cap = trimesh.creation.cylinder(radius=25.0, height=5.0, sections=96)
    cap.apply_translation([0, 0, 22.5])
    return _on_bed(trimesh.boolean.union([stem, cap], engine="manifold"))


def _t_shape():
    """A T: narrow post, wide horizontal bar on top."""
    post = trimesh.creation.box(extents=[8, 8, 30])
    post.apply_translation([0, 0, 15])
    bar = trimesh.creation.box(extents=[60, 8, 8])
    bar.apply_translation([0, 0, 34])
    return _on_bed(trimesh.boolean.union([post, bar], engine="manifold"))


def _check4(report):
    return next(c for c in report["checks"] if c["name"] == "Overhang analysis")


@pytest.mark.parametrize("make", [_cube, _cylinder], ids=["cube", "cylinder"])
def test_flat_bottom_needs_no_supports(make):
    from analyze import analyze_mesh
    report = analyze_mesh(make(), "A1", "PLA")
    c4 = _check4(report)
    assert c4["overhang_area_pct"] == 0.0, c4
    assert c4["bed_contact_area_cm2"] > 0
    assert report["print_settings"]["supports"] == "likely not needed"


def test_raised_model_still_ignores_its_own_bottom():
    """Bed contact is measured from the mesh's own min z, wherever it sits."""
    from analyze import analyze_mesh
    cube = _cube()
    cube.apply_translation([0, 0, 12.5])
    assert analyze_mesh(cube, "A1", "PLA")["print_settings"]["supports"] == "likely not needed"


@pytest.mark.parametrize("make", [_mushroom, _t_shape], ids=["mushroom", "t-shape"])
def test_real_overhang_still_needs_supports(make):
    from analyze import analyze_mesh
    report = analyze_mesh(make(), "A1", "PLA")
    c4 = _check4(report)
    assert c4["overhang_area_pct"] > 10, c4
    assert report["print_settings"]["supports"] == "needed"


def test_bed_contact_mask_only_marks_bottom():
    from analyze import bed_contact_mask
    m = _mushroom()
    mask = bed_contact_mask(m)
    # only the stem's foot (r=5 disc, ~78.5 mm2) touches the plate
    assert abs(m.area_faces[mask].sum() - 78.5) < 2.0
