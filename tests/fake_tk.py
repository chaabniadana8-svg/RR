# Auteur : Sydney
import itertools
import types
from pathlib import Path


class VirtualClock:
    now = 0.0


def virtual_now():
    return VirtualClock.now


class FakePhotoImage:
    def __init__(self, file=None, **options):
        self.name = Path(file).stem if file else None


class Widget:
    NO_OP = {"grid", "pack", "pack_forget", "place", "destroy", "state", "title", "resizable", "yview",
             "set", "heading", "column", "add", "see", "bind", "focus_set", "update_idletasks", "mainloop",
             "columnconfigure", "rowconfigure", "tag_raise", "tag_configure", "protocol", "lift"}

    def __init__(self, master=None, *args, **options):
        self.master, self.options = master, dict(options)

    def __getattr__(self, name):
        if name in Widget.NO_OP:
            return lambda *a, **k: None
        raise AttributeError(f"fake Tk: {type(self).__name__}.{name} is not implemented")

    def config(self, **options):
        self.options.update(options)

    configure = config

    def cget(self, name):
        return self.options.get(name)

    def __getitem__(self, name):
        return self.options[name]

    def winfo_ismapped(self):
        return False


class Treeview(Widget):
    def __init__(self, master=None, *args, **options):
        super().__init__(master, *args, **options)
        self.rows = []

    def insert(self, parent, index, values=(), **options):
        self.rows.append(tuple(values))
        return str(len(self.rows))

    def get_children(self):
        return tuple(str(i + 1) for i in range(len(self.rows)))

    def delete(self, *items):
        self.rows = []


class Text(Widget):
    def __init__(self, master=None, *args, **options):
        super().__init__(master, *args, **options)
        self.content = ""

    def insert(self, index, text, *tags):
        self.content += text

    def delete(self, start, end=None):
        self.content = ""


class Variable:
    def __init__(self, master=None, value=None, **options):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class Canvas(Widget):
    def __init__(self, master=None, *args, **options):
        super().__init__(master, *args, **options)
        self.items, self._ids, self.log = {}, itertools.count(1), []

    def _create(self, kind, coords, options):
        tags = options.pop("tags", ())
        tags = {tags} if isinstance(tags, str) else set(tags)
        item = next(self._ids)
        self.items[item] = {"kind": kind, "coords": list(coords), "options": options, "tags": tags}
        return item

    def create_image(self, x, y, **options):
        return self._create("image", (x, y), options)

    def create_text(self, x, y, **options):
        return self._create("text", (x, y), options)

    def create_rectangle(self, x0, y0, x1, y1, **options):
        return self._create("rectangle", (x0, y0, x1, y1), options)

    def create_line(self, *coords, **options):
        return self._create("line", coords, options)

    def delete(self, what):
        self.log.append(("delete", what))
        if what == "all":
            self.items.clear()
        else:
            for item in [i for i, v in self.items.items() if what in v["tags"] or what == i]:
                del self.items[item]

    def coords(self, item, *xy):
        self.log.append(("coords", item))
        self.items[item]["coords"] = list(xy)

    def itemconfigure(self, item, **options):
        self.log.append(("itemconfigure", item))
        self.items[item]["options"].update(options)

    def tag_raise(self, tag):
        self.log.append(("tag_raise", tag))

    def images(self, tag=None):
        return [v for v in self.items.values() if v["kind"] == "image" and (tag is None or tag in v["tags"])]

    def count_calls(self, name, what=None):
        return sum(1 for entry in self.log if entry[0] == name and (what is None or entry[1] == what))


class Tk(Widget):
    def __init__(self, *args, **options):
        super().__init__(None, *args, **options)
        self.timers, self._timer_ids = {}, itertools.count(1)

    @property
    def now(self):
        return VirtualClock.now

    @now.setter
    def now(self, value):
        VirtualClock.now = value

    def after(self, ms, callback=None, *args):
        timer = next(self._timer_ids)
        self.timers[timer] = (self.now + ms / 1000.0, (lambda: callback(*args)) if callback else (lambda: None))
        return timer

    def after_cancel(self, timer):
        self.timers.pop(timer, None)

    def run(self, seconds):
        end = self.now + seconds
        while self.timers:
            timer = min(self.timers, key=lambda k: self.timers[k][0])
            due, callback = self.timers[timer]
            if due > end:
                break
            del self.timers[timer]
            self.now = due
            callback()
        self.now = end


class Toplevel(Widget):
    def __init__(self, master=None, *args, **options):
        super().__init__(master, *args, **options)
        self.destroyed = False

    def _root(self):
        root = self.master
        while not isinstance(root, Tk):
            root = root.master
        return root

    def after(self, ms, callback=None, *args):
        return self._root().after(ms, callback, *args)

    def after_cancel(self, timer):
        self._root().after_cancel(timer)

    def destroy(self):
        self.destroyed = True

    def winfo_exists(self):
        return not self.destroyed


def make_modules():
    ttk = types.ModuleType("tkinter.ttk")
    for name in ("Frame", "LabelFrame", "Label", "Button", "Combobox", "Entry", "Scale", "Notebook", "Scrollbar",
                 "Progressbar"):
        setattr(ttk, name, type(name, (Widget,), {}))
    ttk.Treeview = Treeview
    VirtualClock.now = 0.0
    tk = types.ModuleType("tkinter")
    tk.Tk, tk.Toplevel, tk.Canvas, tk.PhotoImage, tk.Text = Tk, Toplevel, Canvas, FakePhotoImage, Text
    tk.StringVar = tk.IntVar = Variable
    tk.ttk = ttk
    return tk, ttk
