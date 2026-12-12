"""Pure presentation contract tests, independent of Tk."""
import unittest
try:
    from xc90 import design_tokens as d
except ModuleNotFoundError as exc:
    if exc.name!='xc90':raise
    import design_tokens as d


class DesignTokenTests(unittest.TestCase):
    def test_contrast_and_schema(self):
        self.assertEqual(set(d.THEMES['Light']),set(d.THEMES['Dark']))
        for theme in ('Light','Dark'):
            c=d.THEMES[theme]
            for name in ('text','muted','accent','success','warning','error','live','replay','historical','synthetic','unverified','unknown'):
                for bg in ('bg','surface'):
                    with self.subTest(theme=theme,name=name,bg=bg):self.assertGreaterEqual(d.contrast(c[name],c[bg]),4.5)
            self.assertGreaterEqual(d.contrast(c['selection'],c['text']),7)
            self.assertGreaterEqual(d.contrast(c['banner_bg'],c['banner_fg']),7)
            for color in c['series']:self.assertGreaterEqual(d.contrast(color,c['surface']),4.5)

    def test_missing_never_zero_but_measured_zero_is_valid(self):
        for state in ('missing','not_supported','not_interrogated','withheld'):
            m=d.present(0,'rpm',d.provenance('synthetic',availability=state))
            self.assertEqual(m['text'],'—');self.assertIn('SYNTHETIC',m['badges']);self.assertTrue(m['reason'])
        self.assertEqual(d.present(0,'rpm',d.provenance('synthetic'))['text'],'0 rpm')
        self.assertEqual(d.present(None,'V',d.provenance('unknown'))['text'],'—')

    def test_independent_dimensions(self):
        m=d.present(52,'°C',d.provenance('historical',verification='unverified'))
        self.assertEqual(m['badges'],('HISTORICAL','UNVERIFIED'))
        self.assertEqual(d.present(12,'V',d.provenance('live','stale'))['badges'],('STALE',))
        self.assertEqual(d.present(12,'V',d.provenance('live','unknown'))['badges'],('UNKNOWN',))
        self.assertEqual(d.present(2,'rpm',d.provenance('replay',verification='withheld'))['text'],'—')
        self.assertEqual(d.present(float('nan'),'V',d.provenance('unknown'))['text'],'—')
        with self.assertRaises(ValueError):d.provenance('synthetic','fresh')
        with self.assertRaises(ValueError):d.provenance('invented')

    def test_font_resolution_and_scale(self):
        self.assertEqual(d.resolve_family(['Noto Sans','atkinson hyperlegible']),'atkinson hyperlegible')
        self.assertIsNone(d.resolve_family(['unrelated']))
        self.assertEqual(d.scale_value(150),150)
        self.assertEqual(d.scale_value('150'),100)
        self.assertEqual(d.scale_value(250),100)

    def test_unknown_verification_and_invalid_numeric_values(self):
        from decimal import Decimal
        for origin in ('replay','historical','unknown'):
            self.assertIn('UNVERIFIED',d.present(1,'V',d.provenance(origin))['badges'])
        for val in (True,'nan',Decimal('NaN')):
            with self.assertRaises(ValueError):d.present(val,'V',d.provenance('unknown'))
        with self.assertRaises(ValueError):d.present(1,'V',None)
