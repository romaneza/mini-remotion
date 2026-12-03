"""Widget Tk siap pakai untuk Studio."""
import tkinter as tk
from tkinter import colorchooser, ttk

from .schema import (
    BOOL,
    CHILDREN,
    COLOR,
    COLOROPT,
    ENUM,
    FLOAT,
    INT,
    INTOPT,
    PAIR,
    PATH,
    TEXT,
    WORDS,
    ITEMS,
)


def color_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % (int(rgb[0]), int(rgb[1]), int(rgb[2]))


def hex_to_color(value: str) -> tuple[int, int, int]:
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f"Warna tidak valid: {value!r} (pakai #rrggbb)")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


class ScrollableFrame(ttk.Frame):
    """Frame dengan scrollbar vertikal."""

    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.inner = ttk.Frame(canvas)
        self._win = canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.bind(
            "<Configure>", lambda e: canvas.itemconfigure(self._win, width=e.width)
        )
        self._canvas = canvas
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", self._wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

    def _wheel(self, event):
        self._canvas.yview_scroll(int(-event.delta), "units")


class FieldRow:
    """Satu baris editor untuk satu Field. get() mengembalikan nilai terkoersi."""

    def __init__(self, parent, field, value, on_change):
        self.field = field
        self.on_change = on_change
        self._var = None
        self._text = None
        self._pair_vars = None
        self._widgets = []

        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        label = ttk.Label(row, text=field.label, width=22, anchor="w")
        label.pack(side="left")

        k = field.kind
        if k == BOOL:
            var = tk.BooleanVar(value=bool(value))
            ttk.Checkbutton(row, variable=var, command=self._changed).pack(side="left")
            self._var = var
        elif k == ENUM:
            var = tk.StringVar(value=str(value))
            cb = ttk.Combobox(row, textvariable=var, values=list(field.options or ()),
                              state="readonly", width=18)
            cb.pack(side="left", fill="x", expand=True)
            cb.bind("<<ComboboxSelected>>", lambda e: self._changed())
            self._var = var
        elif k == PAIR:
            v = value or [0, 0]
            self._pair_vars = [tk.StringVar(value=str(int(v[0]))), tk.StringVar(value=str(int(v[1])))]
            for i, pv in enumerate(self._pair_vars):
                e = ttk.Entry(row, textvariable=pv, width=7)
                e.pack(side="left", padx=(0, 4))
                e.bind("<KeyRelease>", lambda ev: self._changed())
                e.bind("<FocusOut>", lambda ev: self._changed())
                self._widgets.append(e)
                if i == 0:
                    ttk.Label(row, text=",").pack(side="left", padx=(0, 4))
        elif k == COLOR:
            self._var = tk.StringVar(value=color_to_hex(value))
            self._build_color_row(row, allow_none=False)
        elif k == COLOROPT:
            self._var = tk.StringVar(value="" if value is None else color_to_hex(value))
            self._build_color_row(row, allow_none=True)
        elif k == TEXT:
            self._text = tk.Text(row, height=4, width=42, wrap="word")
            self._text.insert("1.0", str(value if value is not None else ""))
            self._text.pack(side="left", fill="x", expand=True)
            self._text.bind("<KeyRelease>", lambda e: self._changed())
        elif k == WORDS:
            n = len(value or [])
            ttk.Label(row, text=f"{n} kata (dibuat otomatis dari naskah)",
                      foreground="#888").pack(side="left")
        elif k == ITEMS:
            # Diedit lewat ShapeEditor, bukan di sini.
            ttk.Label(row, text=f"{len(value or [])} bentuk — edit di panel bawah",
                      foreground="#888").pack(side="left")
        elif k == CHILDREN:
            n = len(value or [])
            ttk.Label(row, text=f"{n} anak (kelola di pohon komponen)",
                      foreground="#888").pack(side="left")
        else:  # STR / PATH / INT / FLOAT / INTOPT
            txt = "" if value is None else str(value)
            self._var = tk.StringVar(value=txt)
            entry = ttk.Entry(row, textvariable=self._var)
            entry.pack(side="left", fill="x", expand=True)
            entry.bind("<KeyRelease>", lambda e: self._changed())
            entry.bind("<FocusOut>", lambda e: self._changed())
            if field.kind == PATH:
                ttk.Button(row, text="...", width=3,
                           command=self._browse_path).pack(side="left")

    def _build_color_row(self, row, allow_none: bool):
        sw = tk.Label(row, width=3, relief="sunken")
        sw.pack(side="left", padx=(0, 4))
        entry = ttk.Entry(row, textvariable=self._var, width=12)
        entry.pack(side="left")
        entry.bind("<KeyRelease>", lambda e: (self._sync_swatch(sw), self._changed()))
        entry.bind("<FocusOut>", lambda e: self._changed())
        ttk.Button(row, text="🎨", width=3,
                   command=lambda: self._pick_color(sw)).pack(side="left", padx=2)
        if allow_none:
            ttk.Button(row, text="none", width=5,
                       command=lambda: (self._var.set(""), self._sync_swatch(sw),
                                        self._changed())).pack(side="left")
        self._swatch = sw
        self._sync_swatch(sw)

    def _sync_swatch(self, sw):
        try:
            sw.configure(bg=color_to_hex(hex_to_color(self._var.get())))
        except Exception:
            sw.configure(bg="#cccccc")

    def _pick_color(self, sw):
        try:
            cur = color_to_hex(hex_to_color(self._var.get()))
        except Exception:
            cur = "#ffffff"
        rgb, hx = colorchooser.askcolor(color=cur, title=self.field.label)
        if hx:
            self._var.set(hx)
            self._sync_swatch(sw)
            self._changed()

    def _browse_path(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title=self.field.label,
            filetypes=[("Gambar", "*.png *.jpg *.jpeg *.webp *.gif *.bmp *.tif *.tiff"),
                       ("Semua file", "*.*")],
        )
        if path:
            self._var.set(path)
            self._changed()

    def _changed(self):
        if self.on_change:
            self.on_change()

    def get(self):
        """Nilai terkoersi; ValueError kalau input tidak valid."""
        k = self.field.kind
        if k == BOOL:
            return bool(self._var.get())
        if k == ENUM:
            return self._var.get()
        if k == PAIR:
            return (int(float(self._pair_vars[0].get())), int(float(self._pair_vars[1].get())))
        if k == COLOR:
            return list(hex_to_color(self._var.get()))
        if k == COLOROPT:
            s = self._var.get().strip()
            return None if not s or s.lower() == "none" else list(hex_to_color(s))
        if k == TEXT:
            return self._text.get("1.0", "end-1c")
        if k in (WORDS, CHILDREN, ITEMS):
            return None  # tidak diedit lewat form ini
        s = self._var.get()
        if k == INT:
            return int(float(s))
        if k == INTOPT:
            return None if not s.strip() else int(float(s))
        if k == FLOAT:
            return float(s)
        return s
