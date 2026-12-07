"""build_in placement_rel_to_container and keeping an existing container placement in build()."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
from ifcopenshell.util.placement import get_local_placement

from ifcfactory import BIMFactoryElement, Box, Transform


def _model_with_site():
    model = ifcopenshell.file(schema="IFC4")
    project = ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(model, length={"is_metric": True, "raw": "METERS"})
    model_context = ifcopenshell.api.context.add_context(model, context_type="Model")
    ifcopenshell.api.context.add_context(
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_context,
    )
    site = ifcopenshell.api.root.create_entity(model, ifc_class="IfcSite", name="S")
    ifcopenshell.api.aggregate.assign_object(model, relating_object=project, products=[site])
    ifcopenshell.api.geometry.edit_object_placement(model, product=site)
    return model, site


def _translation(x: float, y: float, z: float) -> np.ndarray:
    matrix = np.eye(4)
    matrix[:3, 3] = (x, y, z)
    return matrix


def _box(name: str, xyz):
    return Transform(
        translation=xyz,
        item=BIMFactoryElement(type="IfcBuildingElementProxy", name=name, children=[Box(width=1, depth=1, height=1)]),
    )


def test_build_in_default_keeps_world_placements_when_the_site_has_no_placement():
    model, site = _model_with_site()
    site.ObjectPlacement = None
    (entity,) = BIMFactoryElement.build_in(model, inst=site, items=[_box("A", (10.0, 20.0, 3.0))])

    assert entity.ObjectPlacement.PlacementRelTo is None
    np.testing.assert_allclose(get_local_placement(entity.ObjectPlacement)[:3, 3], (10.0, 20.0, 3.0))


def test_build_in_option_creates_a_site_placement_when_missing():
    model, site = _model_with_site()
    site.ObjectPlacement = None
    (entity,) = BIMFactoryElement.build_in(
        model, inst=site, items=[_box("A", (10.0, 20.0, 3.0))], placement_rel_to_container=True
    )

    assert site.ObjectPlacement is not None
    assert entity.ObjectPlacement.PlacementRelTo == site.ObjectPlacement
    np.testing.assert_allclose(get_local_placement(entity.ObjectPlacement)[:3, 3], (10.0, 20.0, 3.0))


def test_build_in_option_parents_placement_to_the_site():
    model, site = _model_with_site()
    (entity,) = BIMFactoryElement.build_in(
        model, inst=site, items=[_box("A", (10.0, 20.0, 3.0))], placement_rel_to_container=True
    )

    assert entity.ObjectPlacement.PlacementRelTo == site.ObjectPlacement
    np.testing.assert_allclose(get_local_placement(entity.ObjectPlacement)[:3, 3], (10.0, 20.0, 3.0))
    np.testing.assert_allclose(entity.ObjectPlacement.RelativePlacement.Location.Coordinates, (10.0, 20.0, 3.0))


def test_build_does_not_reset_an_existing_container_placement():
    model, site = _model_with_site()
    ifcopenshell.api.geometry.edit_object_placement(model, product=site, matrix=_translation(100.0, 200.0, 5.0))
    (first,) = BIMFactoryElement.build_in(model, inst=site, items=[_box("A", (110.0, 220.0, 8.0))])
    BIMFactoryElement(inst=site, children=[_box("B", (101.0, 202.0, 5.0))]).build(model)

    np.testing.assert_allclose(get_local_placement(site.ObjectPlacement)[:3, 3], (100.0, 200.0, 5.0))
    np.testing.assert_allclose(first.ObjectPlacement.RelativePlacement.Location.Coordinates, (10.0, 20.0, 3.0))


def test_build_in_option_also_places_the_parent_of_the_container():
    model, site = _model_with_site()
    site.ObjectPlacement = None
    building = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuilding", name="B")
    ifcopenshell.api.aggregate.assign_object(model, relating_object=site, products=[building])
    (entity,) = BIMFactoryElement.build_in(
        model, inst=building, items=[_box("A", (10.0, 20.0, 3.0))], placement_rel_to_container=True
    )

    assert building.ObjectPlacement.PlacementRelTo == site.ObjectPlacement
    assert entity.ObjectPlacement.PlacementRelTo == building.ObjectPlacement
    np.testing.assert_allclose(get_local_placement(entity.ObjectPlacement)[:3, 3], (10.0, 20.0, 3.0))
