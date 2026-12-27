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
        # Integer symmetric Win32 region: only top corners are rounded.
        from System.Drawing import Region,Color,Icon
        from System.Windows.Forms import FormWindowState
        from pathlib import Path
        import ctypes, math
        from ctypes import wintypes
        n=self._window.native
        n.BackColor=Color.FromArgb(9,20,33)
        icon_path=Path(__file__).resolve().parent/"web"/"orfeu-lira-aprovada.ico"
        if icon_path.is_file():
            self._native_icon=Icon(str(icon_path));n.Icon=self._native_icon
        u=ctypes.windll.user32;g=ctypes.windll.gdi32
        g.CreateRectRgn.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int)
        g.CreateRectRgn.restype=wintypes.HRGN
        g.CombineRgn.argtypes=(wintypes.HRGN,wintypes.HRGN,wintypes.HRGN,ctypes.c_int)
        g.CombineRgn.restype=ctypes.c_int
        g.DeleteObject.argtypes=(wintypes.HGDIOBJ,);g.DeleteObject.restype=wintypes.BOOL
        u.GetDpiForWindow.argtypes=(wintypes.HWND,);u.GetDpiForWindow.restype=wintypes.UINT
        self._native_region_key=None
        def apply_shape(*_):
            if n.IsDisposed or n.WindowState==FormWindowState.Minimized:return
            handle=int(n.Handle.ToInt64());maximized=n.WindowState==FormWindowState.Maximized
            w,h=int(n.Width),int(n.Height)
            try:dpi=int(u.GetDpiForWindow(handle)) or 96
            except Exception:dpi=96
            r=max(9,round(14*dpi/96));key=(w,h,r,maximized)
            if key==self._native_region_key or min(w,h)<=2*r:return
            # Prevent DWM from independently rounding the lower corners on supported Windows.
            try:
                pref=ctypes.c_int(1)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(handle),33,ctypes.byref(pref),ctypes.sizeof(pref))
            except (AttributeError,OSError):pass
            old=n.Region
            if maximized:n.Region=None
            else:
                # Pixel-centre circular arc with identical insets at both top edges.
                # Bottom rectangle covers both lower corners completely.
                hrgn=g.CreateRectRgn(0,r,w,h)
                if not hrgn:return
                ok=True
                try:
                    for y in range(r):
                        inset=math.ceil(r-math.sqrt(max(0,r*r-(r-y-.5)**2)))
                        band=g.CreateRectRgn(inset,y,w-inset,y+1)
                        if not band:ok=False;break
                        try:
                            if not g.CombineRgn(hrgn,hrgn,band,2):ok=False;break
                        finally:g.DeleteObject(band)
                    if not ok:return
                    from System import IntPtr,Int64
                    n.Region=Region.FromHrgn(IntPtr(Int64(ctypes.c_ssize_t(int(hrgn)).value)))
                finally:g.DeleteObject(hrgn)
            self._native_region_key=key
            if old is not None and old!=n.Region:old.Dispose()
        n.Resize+=apply_shape;n.Shown+=apply_shape
        try:n.DpiChanged+=apply_shape
        except Exception:pass
        apply_shape();self._native_shape_callback=apply_shape
    def _on_maximized(self,*_):
        self._maximized=True
    def _on_restored(self,*_):
        self._maximized=False
    def select_lazy_import_sources(self,group=''):
        from lazy_import_r44 import pick
        return pick(group)
    def chrome_capabilities(self):
        return {"native":self._window is not None,"frameless":True,"min_width":940,"min_height":640,"native_corner_policy":"top_rounded_bottom_square","native_background":"#091421"}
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
