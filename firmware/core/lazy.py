# Menu entries whose code is loaded only when they are opened.
#
# A LazyApp stands in a menu with just a name, colour and icon. Clicking it
# imports the module and creates the app; unload() drops both again so the
# bytecode and the app's state are freed. The root menu unloads every lazy
# entry when it is shown again, so games and tools cost no RAM while unused.
# (A paused game still resumes as long as you stay inside its sub menu.)

import gc
import sys


class LazyApp:
    def __init__(self, ctx, module, cls, name, color, icon):
        self.ctx = ctx
        self.module = module   # e.g. "apps.pong"
        self.cls = cls         # e.g. "PongApp"
        self.name = name
        self.color = color
        self.icon = icon
        self.app = None

    def available(self):
        return True

    def load(self):
        if self.app is None:
            gc.collect()
            mod = __import__(self.module, None, None, (self.cls,))
            self.app = getattr(mod, self.cls)(self.ctx)
        return self.app

    def unload(self):
        if self.app is None:
            return
        unload_all(getattr(self.app, "items", ()))  # e.g. a lazy sub menu
        self.app = None
        sys.modules.pop(self.module, None)
        pkg, _, leaf = self.module.rpartition(".")
        parent = sys.modules.get(pkg)
        if parent is not None and hasattr(parent, leaf):
            try:
                delattr(parent, leaf)
            except (AttributeError, TypeError):
                pass


def unload_all(items):
    """Unload every lazy entry in a menu (and inside its sub menus)."""
    for item in items:
        if isinstance(item, LazyApp):
            item.unload()
        else:
            sub = getattr(item, "items", None)
            if sub:
                unload_all(sub)
