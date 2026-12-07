"""Menu entries whose code is loaded only when they are opened.

A LazyApp stands in a menu with just a name, colour and icon (its entry in
apps/catalogue.py). Clicking it
imports the module and creates the app; unload() drops both again so the
bytecode and the app's state are freed. The root menu unloads every lazy
entry when it is shown again, so games and tools cost no RAM while unused.
(A paused game still resumes as long as you stay inside its sub menu.)
"""

import gc
import sys


class LazyApp:
    """A menu entry that imports and creates its app on first open."""

    def __init__(self, ctx, entry):
        self.ctx = ctx
        self.module = entry.module          # e.g. "apps.pong"
        self.class_name = entry.class_name  # e.g. "PongApp"
        self.name = entry.name
        self.color = entry.color
        self.icon = entry.icon
        self.app = None

    def available(self):
        """Lazy entries can always be opened."""
        return True

    def load(self):
        """Import the module and create the app (once); return it."""
        if self.app is None:
            gc.collect()
            module_obj = __import__(self.module, None, None,
                                    (self.class_name,))
            self.app = getattr(module_obj, self.class_name)(self.ctx)
        return self.app

    def unload(self):
        """Drop the app and its modules so their RAM is freed."""
        if self.app is None:
            return
        unload_all(getattr(self.app, "items", ()))  # e.g. a lazy sub menu
        self.app = None
        # an app in its own package (apps.offroad.game) drops the whole
        # package (its physics, tracks...), a single module just itself
        purge = self.module
        pkg = self.module.rpartition(".")[0]
        if pkg.count(".") >= 1:                  # apps.offroad
            purge = pkg
        forget(purge)


def forget(module_name):
    """Drop a module (and its sub modules) so its RAM can be freed: out of
    sys.modules, and out of its parent package, which also keeps a
    reference to it (apps.settime stays alive as the `apps` package's
    attribute otherwise)."""
    for name in [loaded for loaded in sys.modules
                 if loaded == module_name or
                 loaded.startswith(module_name + ".")]:
        del sys.modules[name]
    parent_name, _, leaf = module_name.rpartition(".")
    parent = sys.modules.get(parent_name)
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
