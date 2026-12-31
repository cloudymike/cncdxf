import unittest

from nested_contour_preparation import classify, prepare_entities, relayer
from test_decorative_examples import ROOT, parse, val


def circle(x, y, radius, layer="0"):
    return [(0, "CIRCLE"), (8, layer), (10, str(x)), (20, str(y)), (40, str(radius))]


class NestedPreparation(unittest.TestCase):
    def test_actual_examples_and_preservation(self):
        for name, holes in (("05_decorative_frame", 1), ("06_ornament", 8)):
            original = parse(ROOT / (name + ".dxf"))
            self.assertEqual(classify(original), [0] + [1] * holes)
            self.assertEqual(classify([relayer(e, "0") for e in original]), [0] + [1] * holes)
            for inner in (False, True):
                with self.subTest(name=name, inner=inner):
                    prepared = prepare_entities(original, inside_first=inner)
                    expected = original[1:] + original[:1] if inner else original
                    self.assertEqual(prepared, [relayer(e, "0") for e in expected])
                    self.assertTrue(all(val(e, 8) == "0" for e in prepared))
                    self.assertEqual(val(original[0], 8), "OUTSIDE")

    def test_ambiguous_unsupported_or_mislabeled_rejected(self):
        outer = circle(0, 0, 30)
        for contours in (
            [outer, circle(28, 0, 2)],  # touching
            [outer, circle(29, 0, 3)],  # crossing
            [outer, circle(0, 0, 10), circle(0, 0, 3)],  # island
            [outer, circle(50, 0, 3)],  # separate exterior
            [outer, circle(0, 0, 3, "OUTSIDE")],  # incorrect label
            [outer, circle(0, 0, 3, "BREAKS")],
            [outer, [(0, "LINE"), (8, "0")]],
            [outer, circle(0, 0, float("nan"))],
            [outer, circle(0, 0, 3) + [(210, "1")]],
        ):
            with self.subTest(contours=contours), self.assertRaises(ValueError):
                classify(contours)

    def test_bbox_false_containment_rejected(self):
        # Concave U, with independent hole sitting in its open notch.
        u = [(0, "LWPOLYLINE"), (8, "0"), (70, "1"), (90, "8")]
        for x, y in ((-15,-15),(15,-15),(15,15),(5,15),(5,-5),(-5,-5),(-5,15),(-15,15)):
            u += [(10, str(x)), (20, str(y))]
        with self.assertRaisesRegex(ValueError, "Bounding-box"):
            classify([circle(0, 0, 40), u, circle(0, 8, 2)])
