"""Actual pywebview native chrome bridge. No browser shell or external window control."""
from hybrid_desktop_r5 import NativeDSPApi
import threading
class NativeOrfeuApi(NativeDSPApi):
    def __init__(self):
        self._window=None
        self._maximized=False
        self._lock=threading.RLock()
    def _bind(self,window):
        self._window=window
        window.events.maximized+=self._on_maximized
        window.events.restored+=self._on_restored
        # Only this application's HWND; shape persists across normal resize/restore.
        if __import__('sys').platform == 'win32':
            window.events.before_show += self._install_native_shape
    def _install_native_shape(self,*_):
        from System.Drawing import Region
        from System.Drawing.Drawing2D import GraphicsPath
        from System.Windows.Forms import FormWindowState
        import ctypes
        n=self._window.native
        # The exact approved icon, not the old generic webview/application icon.
        from pathlib import Path
        from System.Drawing import Icon
        icon_path=Path(__file__).resolve().parent/"web"/"orfeu-lira-aprovada.ico"
        if icon_path.is_file():
            self._native_icon=Icon(str(icon_path))
            n.Icon=self._native_icon
        def apply_shape(*_):
            if n.IsDisposed or n.WindowState==FormWindowState.Minimized:
                return
            old=n.Region
            if n.WindowState==FormWindowState.Maximized:
                n.Region=None
            else:
                w,h=int(n.Width),int(n.Height)
                try:
                    dpi=int(ctypes.windll.user32.GetDpiForWindow(ctypes.c_void_p(int(n.Handle.ToInt64())))) or 96
                except Exception:
                    dpi=96
                r=max(9,round(14*dpi/96))
                if min(w,h)<=2*r:
                    return
                g=GraphicsPath()
                try:
                    g.AddArc(0,0,2*r,2*r,180,90)
                    g.AddLine(r,0,w-r,0)
                    g.AddArc(w-2*r,0,2*r,2*r,270,90)
                    g.AddLine(w,r,w,h)
                    g.AddLine(w,h,0,h)
                    g.AddLine(0,h,0,r)
                    g.CloseFigure()
                    n.Region=Region(g)
                finally:
                    g.Dispose()
            if old is not None and old!=n.Region:
                old.Dispose()
        n.Resize += apply_shape
        n.Shown += apply_shape
        # pywebview before_show is on GUI thread; initial region now, follow later resize.
        apply_shape()
        self._native_shape_callback=apply_shape
    def _on_maximized(self,*_):
        self._maximized=True
    def _on_restored(self,*_):
        self._maximized=False
    def select_lazy_import_sources(self,group=''):
        from lazy_import_r44 import pick
        return pick(group)
    def chrome_capabilities(self):
        return {"native":self._window is not None,"frameless":True,"min_width":940,"min_height":640}
    def chrome_action(self,action):
        w=self._window
        if w is None or action not in ("min","max","close"):return {"ok":False}
        if action=="min":w.minimize()
        elif action=="max":
            with self._lock:
                if self._maximized:w.restore();self._maximized=False
                else:w.maximize();self._maximized=True
        else:w.destroy()
        return {"ok":True}
    def chrome_bounds(self):
        w=self._window
        if w is None:return {"ok":False}
        return {"ok":True,"x":w.x,"y":w.y,"width":w.width,"height":w.height,"maximized":self._maximized}
    def chrome_resize(self,width,height):
        w=self._window
        if w is None or self._maximized or type(width) is not int or type(height) is not int or not 940<=width<=4096 or not 640<=height<=2160:return {"ok":False}
        w.resize(width,height);return {"ok":True}
    def chrome_move(self,x,y):
        w=self._window
        if w is None or self._maximized or type(x) is not int or type(y) is not int or not -10000<=x<=10000 or not -10000<=y<=10000:return {"ok":False}
        w.move(x,y);return {"ok":True}
