"""Real-widget sidebar tests; no Collector task or subprocess is executed."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_gui_support import create_root


class CenterSidebarTests(unittest.TestCase):
    def setUp(self):
        self.root=create_root(self,visible=True)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        import research_center as rc
        self.rc=rc
        p=patch('center_state.path_for',return_value=Path(self.temp.name)/'settings.json');p.start();self.addCleanup(p.stop)
        guard=patch.object(rc.subprocess,'Popen',side_effect=AssertionError('No task launch allowed'));self.launch=guard.start();self.addCleanup(guard.stop)
        rc.open_center(self.root);self.root.update()

    def descendants(self,w):
        for child in w.winfo_children():
            yield child;yield from self.descendants(child)

    def button(self,text):
        from tkinter import ttk
        self.root.update()
        found=[w for w in self.descendants(self.root) if isinstance(w,ttk.Button) and w.cget('text')==text and w.winfo_ismapped()]
        self.assertTrue(found, 'Mapped button missing: '+text)
        return found[0]

    def test_default_off_preserve_inputs_and_group_equivalence(self):
        from tkinter import ttk
        import task_groups as groups
        combos=[w for w in self.descendants(self.root) if isinstance(w,ttk.Combobox)]
        group,task=combos[:2]
        self.assertTrue(group.winfo_ismapped());self.assertEqual(group.get(),'VIDA SQL')
        entry=next(w for w in self.descendants(self.root) if type(w)==ttk.Entry);entry.delete(0,'end');entry.insert(0,'synthetic setting')
        toggle=self.button('Try sidebar');self.assertLessEqual(toggle.winfo_rootx()+toggle.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width());toggle.invoke();self.root.update()
        self.assertFalse(group.winfo_ismapped());self.assertEqual(entry.get(),'synthetic setting')
        for name in groups.names():
            self.button(name).invoke();self.root.update_idletasks()
            self.assertEqual(group.get(),name);self.assertEqual(tuple(task['values']),groups.tasks_for(name,self.rc.TASKS))
        self.assertEqual(tuple(task['values']),tuple(self.rc.TASKS))
        # Original form and selector are retained, not duplicated.
        toggle.invoke();self.root.update_idletasks();self.assertTrue(group.winfo_ismapped());self.assertEqual(group.get(),groups.LEGACY)
        self.launch.assert_not_called()

    def test_sidebar_uses_pending_guard(self):
        from center_sidebar_ui import GroupSidebar
        from tkinter import ttk,StringVar
        from tk_design import ScrollViewport
        viewport=ScrollViewport(self.root);viewport.pack(fill='both');calls=[]
        s=GroupSidebar(self.root,viewport,('Capture','Verify'),calls.append,lambda:calls.append('exit'),StringVar(value='Ready'))
        s.show(True);s.update('Capture',True);s.buttons['Verify'].invoke();s.exit.invoke();self.assertEqual(calls,[])
        s.update('Capture',False);s.buttons['Verify'].invoke();self.assertEqual(calls,['Verify']);s.show(False);self.assertEqual(s.keys,[])

    def test_center_destroy_cancels_owned_timer(self):
        root=self.root
        before=set(root.tk.splitlist(root.tk.call('after','info')))
        self.assertTrue(before)
        root.destroy()
        after=set(root.tk.splitlist(root.tk.call('after','info')))
        self.assertFalse(before & after)
        self.launch.assert_not_called()

    def test_capture_close_cancels_owned_timer(self):
        from capture_gui import open_capture
        root=self.root;finished=[]
        before=set(root.tk.splitlist(root.tk.call('after','info')))
        win=open_capture(root,[],finished.append)
        owned=set(root.tk.splitlist(root.tk.call('after','info')))-before
        self.assertTrue(owned)
        root.tk.call(win.protocol('WM_DELETE_WINDOW'))
        self.assertEqual(finished,[0])
        self.assertFalse(owned & set(root.tk.splitlist(root.tk.call('after','info'))))
        self.launch.assert_not_called()
