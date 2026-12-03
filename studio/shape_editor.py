"""Editor daftar bentuk (`items`) untuk komponen Shape.

Menggantikan field "Bentuk (JSON)" yang dulu hanya kotak teks. Sekarang setiap
bentuk punya baris sendiri dengan field terstruktur, bisa ditambah, dihapus,
digeser, dan diubah warnanya.
"""
import json
import tkinter as tk
from tkinter import messagebox, ttk

from .schema import COLOR, INT, PAIR, STR, Field
from .widgets import hex_to_color, color_to_hex

# Field untuk tiap jenis bentuk
SHAPE_FIELDS: dict[str, list[tuple[str, str, str]]] = {
    # (nama, kind, label)
    "rect": [("xy", "box", "Posisi x0,y0,x1,y1"), ("fill", COLOR, "Isi"),
             ("radius", INT, "Sudut"), ("stroke", COLOR, "Garis tepi"),
             ("stroke_width", INT, "Tebal tepi")],
    "ellipse": [("xy", "box", "Posisi x0,y0,x1,y1"), ("fill", COLOR, "Isi"),
                ("stroke", COLOR, "Garis tepi"), ("stroke_width", INT, "Tebal tepi")],
    "line": [("from", PAIR, "Dari x,y"), ("to", PAIR, "Ke x,y"),
             ("stroke", COLOR, "Warna"), ("width", INT, "Tebal")],
    "arrow": [("from", PAIR, "Dari x,y"), ("to", PAIR, "Ke x,y"),
              ("stroke", COLOR, "Warna"), ("width", INT, "Tebal"),
              ("head", INT, "Besar ujung")],
    "polygon": [("points", "points", "Titik x,y (1 per baris)"),
                ("fill", COLOR, "Isi"), ("stroke", COLOR, "Garis tepi")],
    "text": [("at", PAIR, "Posisi x,y"), ("text", STR, "Teks"), ("size", INT, "Ukuran"),
             ("color", COLOR, "Warna"), ("anchor", STR, "Anchor (la/ma/ra)"),
             ("bold", "bool", "Tebal")],
}

KIND_LABEL = {
    "rect": "▭ Kotak", "ellipse": "◯ Oval", "line": "／ Garis",
    "arrow": "→ Panah", "polygon": "▲ Poligon", "text": "T Teks",
}


def _parse_box(s: str):
    vals = [float(v) for v in str(s).replace(" ", "").split(",") if v]
    if len(vals) != 4:
        raise ValueError("perlu 4 angka: x0,y0,x1,y1")
    return vals


def _fmt_box(v):
    return ",".join(f"{float(x):g}" for x in (v or [0, 0, 0, 0]))


def _parse_pair(s: str):
    vals = [float(v) for v in str(s).replace(" ", "").split(",") if v]
    if len(vals) != 2:
        raise ValueError("perlu 2 angka: x,y")
    return vals


def _fmt_pair(v):
    return ",".join(f"{float(x):g}" for x in (v or [0, 0]))


class ShapeEditor(ttk.Frame):
    """Panel edit daftar bentuk untuk satu komponen Shape."""

    def __init__(self, parent, items: list, on_change=None, before_change=None):
        super().__init__(parent)
        self.items = items if isinstance(items, list) else []
        self.on_change = on_change
        self.before_change = before_change   # dipanggil sebelum ubah struktur (undo)
        self._sel = 0 if self.items else -1
        self._fields: list = []

        outer = ttk.Frame(self)
        outer.pack(fill="x")

        self.listbox = tk.Listbox(outer, height=7, exportselection=False)
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        ctl = ttk.Frame(outer)
        ctl.pack(side="left", fill="y", padx=(6, 0))

        def add_menu():
            m = tk.Menu(self, tearoff=0)
            for kind, label in KIND_LABEL.items():
                m.add_command(label=label, command=lambda k=kind: self.add(k))
            m.tk_popup(ctl.winfo_pointerx(), ctl.winfo_pointery())

        ttk.Button(ctl, text="+", width=3, command=add_menu).pack(fill="x")
        ttk.Button(ctl, text="⧉", width=3, command=self.duplicate).pack(fill="x", pady=1)
        ttk.Button(ctl, text="−", width=3, command=self.remove).pack(fill="x")
        ttk.Button(ctl, text="↑", width=3, command=lambda: self.move(-1)).pack(fill="x", pady=(6, 1))
        ttk.Button(ctl, text="↓", width=3, command=lambda: self.move(1)).pack(fill="x")

        self.form = ttk.Frame(self)
        self.form.pack(fill="x", pady=(6, 0))
        self.refresh()

    # ---- daftar ----
    def refresh(self):
        cur = self._sel
        self.listbox.delete(0, "end")
        for i, it in enumerate(self.items):
            kind = str(it.get("kind") or "rect")
            label = KIND_LABEL.get(kind, kind)
            extra = ""
            if kind == "text":
                extra = f"  {str(it.get('text') or '')[:22]}"
            elif "xy" in it:
                extra = f"  {_fmt_box(it.get('xy'))}"
            self.listbox.insert("end", f"{i + 1}. {label}{extra}")
        if self.items and 0 <= cur < len(self.items):
            self.listbox.selection_set(cur)
            self._sel = cur
        else:
            self._sel = 0 if self.items else -1
            if self.items:
                self.listbox.selection_set(0)
        self._build_form()

    def _on_select(self, _e=None):
        sel = self.listbox.curselection()
        if sel:
            self._sel = sel[0]
            self._build_form()

    # ---- form per bentuk ----
    def _build_form(self):
        for w in self.form.winfo_children():
            w.destroy()
        self._fields = []
        if self._sel < 0 or self._sel >= len(self.items):
            ttk.Label(self.form, text="(belum ada bentuk — tekan + untuk menambah)",
                      foreground="#888").pack(anchor="w", pady=4)
            return
        item = self.items[self._sel]
        kind = str(item.get("kind") or "rect")
        for name, fkind, label in SHAPE_FIELDS.get(kind, []):
            self._row(name, fkind, label, item)

    def _row(self, name, fkind, label, item):
        row = ttk.Frame(self.form)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, width=20, anchor="w").pack(side="left")
        value = item.get(name)

        if fkind == COLOR:
            var = tk.StringVar(value="" if value is None else color_to_hex(value))
            sw = tk.Label(row, width=3, relief="sunken")
            sw.pack(side="left", padx=(0, 4))
            try:
                sw.configure(bg=color_to_hex(hex_to_color(var.get())))
            except Exception:
                sw.configure(bg="#cccccc")
            ent = ttk.Entry(row, textvariable=var, width=12)
            ent.pack(side="left")

            def pick(v=var, s=sw):
                from tkinter import colorchooser
                try:
                    cur = color_to_hex(hex_to_color(v.get()))
                except Exception:
                    cur = "#ffffff"
                rgb, hx = colorchooser.askcolor(color=cur, title=label)
                if hx:
                    v.set(hx)
                    s.configure(bg=hx)
                    self._commit()

            ttk.Button(row, text="🎨", width=3, command=pick).pack(side="left", padx=2)
            ent.bind("<KeyRelease>", lambda e, s=sw, v=var: self._commit())
            ent.bind("<FocusOut>", lambda e: self._commit())
            self._fields.append((name, "color", var))
        elif fkind == "bool":
            var = tk.BooleanVar(value=bool(value if value is not None else True))
            chk = ttk.Checkbutton(row, variable=var, command=self._commit)
            chk.pack(side="left")
            self._fields.append((name, "bool", var))
        elif fkind == "box":
            var = tk.StringVar(value=_fmt_box(value))
            ent = ttk.Entry(row, textvariable=var, width=26)
            ent.pack(side="left")
            ent.bind("<KeyRelease>", lambda e: self._commit())
            self._fields.append((name, "box", var))
        elif fkind == PAIR:
            var = tk.StringVar(value=_fmt_pair(value))
            ent = ttk.Entry(row, textvariable=var, width=14)
            ent.pack(side="left")
            ent.bind("<KeyRelease>", lambda e: self._commit())
            self._fields.append((name, "pair", var))
        elif fkind == "points":
            txt = tk.Text(row, height=4, width=30)
            for p in (value or []):
                txt.insert("end", _fmt_pair(p) + "\n")
            txt.pack(side="left", fill="x", expand=True)
            txt.bind("<KeyRelease>", lambda e: self._commit())
            self._fields.append((name, "points", txt))
        elif fkind == INT:
            var = tk.StringVar(value="" if value is None else str(int(value)))
            ent = ttk.Entry(row, textvariable=var, width=8)
            ent.pack(side="left")
            ent.bind("<KeyRelease>", lambda e: self._commit())
            self._fields.append((name, "int", var))
        else:  # STR
            var = tk.StringVar(value="" if value is None else str(value))
            ent = ttk.Entry(row, textvariable=var, width=30)
            ent.pack(side="left", fill="x", expand=True)
            ent.bind("<KeyRelease>", lambda e: self._commit())
            self._fields.append((name, "str", var))

    def _commit(self):
        """Tulis nilai form ke item; abaikan input yang belum valid."""
        if self._sel < 0 or self._sel >= len(self.items):
            return
        item = self.items[self._sel]
        changed = False
        for name, fkind, widget in self._fields:
            try:
                if fkind == "color":
                    s = widget.get().strip()
                    if not s:
                        if name in item:
                            item.pop(name)
                            changed = True
                    else:
                        item[name] = list(hex_to_color(s))
                        changed = True
                elif fkind == "bool":
                    item[name] = bool(widget.get())
                    changed = True
                elif fkind == "box":
                    item[name] = _parse_box(widget.get())
                    changed = True
                elif fkind == "pair":
                    item[name] = _parse_pair(widget.get())
                    changed = True
                elif fkind == "points":
                    pts = []
                    for line in widget.get("1.0", "end").splitlines():
                        if line.strip():
                            pts.append(_parse_pair(line))
                    item[name] = pts
                    changed = True
                elif fkind == "int":
                    s = widget.get().strip()
                    if s:
                        item[name] = int(float(s))
                        changed = True
                else:
                    item[name] = widget.get()
                    changed = True
            except (ValueError, KeyError):
                continue  # input setengah jadi: biarkan nilai lama
        if changed and self.on_change:
            self.on_change()

    # ---- aksi ----
    def add(self, kind: str):
        if self.before_change:
            self.before_change()
        item = _new_item(kind)
        self.items.append(item)
        self._sel = len(self.items) - 1
        self.refresh()
        if self.on_change:
            self.on_change()

    def duplicate(self):
        if 0 <= self._sel < len(self.items):
            if self.before_change:
                self.before_change()
            self.items.insert(self._sel + 1, json.loads(json.dumps(self.items[self._sel])))
            self._sel += 1
            self.refresh()
            if self.on_change:
                self.on_change()

    def remove(self):
        if 0 <= self._sel < len(self.items):
            if self.before_change:
                self.before_change()
            self.items.pop(self._sel)
            self._sel = min(self._sel, len(self.items) - 1)
            self.refresh()
            if self.on_change:
                self.on_change()

    def move(self, delta: int):
        i = self._sel
        j = i + delta
        if 0 <= i < len(self.items) and 0 <= j < len(self.items):
            if self.before_change:
                self.before_change()
            self.items[i], self.items[j] = self.items[j], self.items[i]
            self._sel = j
            self.refresh()
            if self.on_change:
                self.on_change()


def _new_item(kind: str) -> dict:
    base = {"kind": kind}
    if kind == "rect":
        base.update({"xy": [40, 40, 400, 200], "fill": [45, 55, 72], "radius": 10})
    elif kind == "ellipse":
        base.update({"xy": [40, 40, 200, 200], "fill": [56, 189, 248]})
    elif kind == "line":
        base.update({"from": [40, 40], "to": [400, 40], "stroke": [148, 163, 184], "width": 4})
    elif kind == "arrow":
        base.update({"from": [40, 40], "to": [400, 200], "stroke": [255, 115, 36], "width": 5})
    elif kind == "polygon":
        base.update({"points": [[40, 200], [200, 40], [360, 200]],
                     "fill": [74, 222, 128]})
    else:  # text
        base.update({"at": [60, 60], "text": "Teks", "size": 32,
                     "color": [248, 250, 252], "anchor": "la", "bold": True})
    return base
