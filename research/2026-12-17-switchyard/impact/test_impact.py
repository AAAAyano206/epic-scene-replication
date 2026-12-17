from __future__ import annotations

import unittest

from solve import bays


class ImpactLayoutTest(unittest.TestCase):
    def test_six_action_zones_and_tempered_tiles(self)->None:
        groups=bays()
        self.assertEqual(set(groups),{'north_split','first_corner','cross_market',
            'second_turn','sweep_kiosk','north_cross'})
        parts=[item for _interval,items in groups.values() for item in items]
        self.assertGreaterEqual(len(parts),290)
        panes=[item for item in parts if item['kind']=='pane']
        self.assertGreaterEqual(len(panes),100)
        self.assertTrue(all(item['dim'][2]<=.78 for item in panes))

    def test_required_render_fields(self)->None:
        required={'bay','kind','p','dim','mass','paint','yaw'}
        for name,(interval,items) in bays().items():
            self.assertLess(interval[0],interval[1],name)
            self.assertTrue(items,name)
            for item in items:
                self.assertEqual(set(item),required)
                self.assertGreater(item['mass'],0)
                self.assertEqual(len(item['p']),3)
                self.assertEqual(len(item['dim']),3)


if __name__=='__main__':
    unittest.main()
