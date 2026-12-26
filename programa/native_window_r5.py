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
    def _on_maximized(self,*_):
        self._maximized=True
    def _on_restored(self,*_):
        self._maximized=False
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
