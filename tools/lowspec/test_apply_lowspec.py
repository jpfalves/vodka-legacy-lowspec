import unittest
import apply_lowspec as p


class OverlayTests(unittest.TestCase):
    def test_card(self):
        out = p.transform(p.CARD, "prefix\n" + p.CARD_OLD + "\nsuffix")
        self.assertIn(p.CARD_NEW, out)
        self.assertNotIn(p.CARD_OLD, out)
        self.assertIn("lowspec_memory_margin_is_bounded_and_opt_in", out)
        self.assertIn("prefix\n", out)
        self.assertIn("\nsuffix", out)

    def test_host(self):
        out = p.transform(p.HOST, p.HOST_OLD)
        self.assertEqual(out, p.HOST_NEW)
        self.assertIn("lowspec_shared_trim_for", out)

    def test_mesh(self):
        fixture = "fn mesh_ring_candidates(" + "\n" + p.MESH_OLD
        out = p.transform(p.MESH, fixture)
        self.assertIn(p.MESH_NEW, out)
        self.assertIn("lowspec_mesh_ring_preserves_capacity_and_fallback", out)
        self.assertNotIn(p.MESH_OLD, out)

    def test_missing_or_ambiguous_anchor_fails(self):
        for path, old in [(p.CARD, p.CARD_OLD), (p.HOST, p.HOST_OLD), (p.MESH, p.MESH_OLD)]:
            with self.assertRaises(ValueError):
                p.transform(path, "missing")
            with self.assertRaises(ValueError):
                p.transform(path, old + "\n" + old)
        with self.assertRaises(ValueError):
            p.transform(p.MESH, p.MESH_OLD)

    def test_repeat_application_fails(self):
        for path, fixture in [(p.CARD, p.CARD_OLD), (p.HOST, p.HOST_OLD),
                              (p.MESH, "fn mesh_ring_candidates(\n" + p.MESH_OLD)]:
            with self.assertRaises(ValueError):
                p.transform(path, p.transform(path, fixture))


if __name__ == "__main__":
    unittest.main()
