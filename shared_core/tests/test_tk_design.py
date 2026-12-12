"""Actual Tk widget smoke tests; only skip known optional Tk failures."""
import unittest
import os

def unavailable(test,message):
    if os.environ.get("XC90_REQUIRE_TK")=="1":test.fail(message)
    test.skipTest(message)


class TkDesignTests(unittest.TestCase):
    def setUp(self):
        try:import tkinter as tk
        except ImportError as exc:
            if exc.name in ('tkinter','_tkinter'):unavailable(self,'Tk runtime unavailable')
            raise
        try:self.root=tk.Tk()
        except tk.TclError:unavailable(self,'Tk root unavailable')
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

    def test_toplevel_focus_and_wheel_routing(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        self.d.apply(self.root,'Dark',100);self.root.deiconify()
        top=tk.Toplevel(self.root);top.geometry('360x230');self.addCleanup(lambda:top.destroy() if top.winfo_exists() else None)
        viewport=self.d.ScrollViewport(top);viewport.pack(fill='both',expand=True)
        table=ttk.Treeview(viewport.body,height=3);table.pack()
        for i in range(30):table.insert('','end',text=str(i))
        labels=[]
        for i in range(24):
            b=ttk.Button(viewport.body,text='Row '+str(i));b.pack();labels.append(b)
        top.update();viewport.resize();top.update()
        before=viewport.canvas.yview();viewport.wheel(SimpleNamespace(widget=table,delta=-120,num=0,state=0))
        self.assertGreater(table.yview()[0],0);self.assertEqual(before,viewport.canvas.yview())
        table.yview_moveto(1);viewport.wheel(SimpleNamespace(widget=table,delta=-120,num=0,state=0))
        self.assertGreater(viewport.canvas.yview()[0],0)
        viewport.reveal(SimpleNamespace(widget=labels[-1]));self.assertAlmostEqual(viewport.canvas.yview()[1],1)
        self.assertIn(viewport.wheel_tag,labels[0].bindtags())
        self.assertTrue(top.bind('<FocusIn>'));viewport.destroy();self.assertFalse(top.bind('<FocusIn>').strip())
