"""Actual Tk widget smoke tests; only skip known optional Tk failures."""
import unittest


class TkDesignTests(unittest.TestCase):
    def setUp(self):
        try:import tkinter as tk
        except ImportError as exc:
            if exc.name in ('tkinter','_tkinter'):self.skipTest('Tk runtime unavailable')
            raise
        try:self.root=tk.Tk()
        except tk.TclError:self.skipTest('Tk root unavailable')
        self.addCleanup(self.root.destroy);self.root.withdraw()
        try:from xc90 import tk_design as design
        except ModuleNotFoundError as exc:
            if exc.name!='xc90':raise
            import tk_design as design
        self.d=design

    def test_theme_font_and_scale(self):
        from tkinter import ttk,font
        heights=[]
        for theme,scale in (('Light',100),('Dark',150),('Legacy',200)):
            self.d.apply(self.root,theme,scale)
            self.assertEqual(self.d.settings(self.root),(theme,scale))
            self.assertIn('XC90Value',font.names(self.root))
            heights.append(int(ttk.Style(self.root).lookup('Treeview','rowheight')))
        self.assertEqual(heights,sorted(set(heights)))

    def test_value_card_and_status(self):
        import tkinter as tk
        self.d.apply(self.root,'Dark',100)
        top=tk.Toplevel(self.root);self.assertEqual(top.cget('background').lower(),self.d.tokens.THEMES['Dark']['bg'].lower());top.destroy()
        card=self.d.ValueCard(self.root,'Synthetic voltage');card.pack()
        model=self.d.tokens.present(None,'V',self.d.tokens.provenance('synthetic',availability='missing'))
        card.show(model);self.assertEqual(card.value.cget('text'),'—');self.assertIn('SYNTHETIC',card.detail.cget('text'))
        status=self.d.StatusLine(self.root,text='Test');status.severity('error');self.assertEqual(status.cget('style'),'XC90.error.TLabel')
        colors=self.d.graph_style(self.root);self.assertNotEqual(colors['grid'],colors['series'][0]);self.assertNotEqual(colors['axis'],colors['series'][0])

    def test_scroll_viewport_keeps_large_content_reachable(self):
        from tkinter import ttk
        self.root.geometry('320x200');self.root.deiconify()
        self.d.apply(self.root,'Dark',150)
        viewport=self.d.ScrollViewport(self.root);viewport.pack(fill='both',expand=True)
        ttk.Label(viewport.body,text='Wide '+('content '*80)).pack()
        for i in range(20):ttk.Label(viewport.body,text='row '+str(i)).pack()
        self.root.update();viewport.resize();self.root.update()
        self.assertLess(viewport.canvas.xview()[1],1)
        self.assertLess(viewport.canvas.yview()[1],1)
        viewport.canvas.xview_moveto(1);viewport.canvas.yview_moveto(1)
        self.assertAlmostEqual(viewport.canvas.xview()[1],1)
        self.assertAlmostEqual(viewport.canvas.yview()[1],1)
