"""Mini-Remotion Studio — aplikasi desktop (Tkinter) untuk engine mini-remotion.

Alur: pilih/buka proyek JSON -> edit scene & komponen lewat form -> lihat preview
-> Render MP4. Semua render memakai engine yang sama seperti CLI.
"""
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from .build import (
    audio_from_flat,
    audio_to_flat,
    build_composition,
    composition_from_flat,
    composition_to_dict,
    composition_to_flat,
    cues_from_text,
    cues_to_text,
    silence_from_text,
    silence_to_text,
)
from .project import (
    example_project,
    load_project,
    new_project,
    save_project,
)
from .schema import (
    ADDABLE_TYPES,
    AUDIO_FIELDS,
    CHILDREN,
    COLOROPT,
    COMPOSITION_EDIT_FIELDS,
    CONTAINER_TYPES,
    INTOPT,
    ITEMS,
    RENDER_FIELDS,
    SCENE_FIELDS,
    SCHEMA,
    WORDS,
    default_component,
)
from .shape_editor import ShapeEditor
from .widgets import FieldRow, ScrollableFrame

PRESETS = {
    "Gelap + Amber": {
        "badge_bg": [255, 107, 0], "badge_text": [15, 18, 26],
        "text": [245, 245, 247], "accent": [255, 107, 0],
    },
    "Gelap + Cyan": {
        "badge_bg": [0, 140, 255], "badge_text": [255, 255, 255],
        "text": [233, 240, 250], "accent": [0, 140, 255],
    },
    "Terang": {
        "badge_bg": [26, 26, 32], "badge_text": [255, 255, 255],
        "text": [22, 22, 28], "accent": [230, 80, 0], "bg": [246, 246, 248],
    },
}


def _is_caption_scene(seq: dict) -> bool:
    """True kalau scene ini hasil auto-caption (bukan scene konten)."""
    root = seq.get("root") or {}
    if root.get("type") not in ("VStack", "Stack"):
        return False
    kids = root.get("children") or []
    if not kids:
        return False
    types = {k.get("type") for k in kids}
    return "CaptionHighlight" in types and types <= {"CaptionHighlight", "Badge"}


class Form:
    """Kumpulan FieldRow untuk satu dict. apply() menulis balik ke dict."""

    def __init__(self, parent, fields, store, special=None):
        self.fields = fields
        self.store = store
        self.special = special or {}
        self.rows = []
        for f in fields:
            if f.name in self.special:
                val = self.special[f.name][0](store)
            else:
                val = store.get(f.name, f.default)
            row = FieldRow(parent, f, val, None)
            self.rows.append((f, row))

    def bind_change(self, callback):
        for _f, row in self.rows:
            row.on_change = callback

    def apply(self) -> list[str]:
        """Tulis nilai form ke store; kembalikan daftar pesan error."""
        errors = []
        for f, row in self.rows:
            if f.kind in (CHILDREN, WORDS, ITEMS):
                continue
            try:
                v = row.get()
                if v is None and f.kind not in (COLOROPT, INTOPT):
                    continue
                if f.name in self.special:
                    self.special[f.name][1](self.store, v)
                else:
                    self.store[f.name] = v
            except Exception as e:
                errors.append(f"{f.label}: {e}")
        return errors


class StudioApp(tk.Tk):
    def __init__(self, project_path: str | None = None):
        super().__init__()
        self.title("Mini-Remotion Studio")
        self.geometry("1280x820")
        self.minsize(1000, 640)

        self.project = (
            load_project(project_path) if project_path else example_project()
        )
        self.path: str | None = str(project_path) if project_path else None
        self.dirty = project_path is None

        self.comp = None
        self.cur_sec = 0.0
        self.sel_scene = 0 if self.project["sequences"] else -1
        self.sel_path: tuple[int, ...] | None = None  # jalur node komponen
        self._photo = None
        self._queue: queue.Queue = queue.Queue()
        self._preview_job = None
        self._apply_job = None
        self._busy = False
        self._tree_map: dict[str, tuple[int, ...]] = {}
        self._last_build_err: str | None = None
        self._seen_warnings: set[str] = set()
        self._undo: list[dict] = []
        self._redo: list[dict] = []

        self._build_menu()
        self._build_toolbar()
        self._build_layout()
        self.refresh_scenes()
        self._set_status()
        self.after(150, self.refresh_preview)

    # ------------------------------------------------------------------ UI
    def _build_menu(self):
        m = tk.Menu(self)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label="Baru (contoh)", command=self.act_new)
        fm.add_command(label="Buka Proyek…", command=self.act_open)
        fm.add_separator()
        fm.add_command(label="Simpan", command=self.act_save)
        fm.add_command(label="Simpan Sebagai…", command=self.act_save_as)
        fm.add_separator()
        fm.add_command(label="Urungkan", accelerator="Cmd+Z", command=self.act_undo)
        fm.add_command(label="Ulangi", accelerator="Shift+Cmd+Z", command=self.act_redo)
        fm.add_separator()
        fm.add_command(label="Impor scene.py → proyek", command=self.act_import_scene)
        fm.add_separator()
        fm.add_command(label="Keluar", command=self.destroy)
        m.add_cascade(label="Berkas", menu=fm)

        am = tk.Menu(m, tearoff=0)
        am.add_command(label="Pengaturan Proyek…", command=self.act_settings)
        am.add_separator()
        am.add_command(label="Auto-caption dari naskah…", command=self.act_caption)
        am.add_command(label="Cek Tata Letak (QC)", command=self.act_qc_layout)
        am.add_command(label="Cek Keterbacaan Teks", command=self.act_readcheck)
        am.add_separator()
        am.add_command(label="Simpan Poster…", command=self.act_poster)
        am.add_command(label="Terapkan Style (STYLE.md)…", command=self.act_apply_style)
        m.add_cascade(label="Alat", menu=am)

        pm = tk.Menu(m, tearoff=0)
        for name in PRESETS:
            pm.add_command(label=name, command=lambda n=name: self.act_preset(n))
        m.add_cascade(label="Preset Tema", menu=pm)
        self.config(menu=m)
        # Pintasan keyboard undo/redo
        self.bind_all("<Command-z>", self.act_undo)
        self.bind_all("<Command-Z>", self.act_redo)
        self.bind_all("<Command-Shift-z>", self.act_redo)

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="Buka", command=self.act_open).pack(side="left")
        ttk.Button(bar, text="Simpan", command=self.act_save).pack(side="left", padx=2)
        ttk.Button(bar, text="↶", width=3, command=self.act_undo).pack(side="left", padx=(10, 0))
        ttk.Button(bar, text="↷", width=3, command=self.act_redo).pack(side="left", padx=1)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(bar, text="Pengaturan Proyek", command=self.act_settings).pack(side="left")
        ttk.Button(bar, text="Galeri Diagram", command=self.act_gallery).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="Auto-caption", command=self.act_caption).pack(side="left", padx=2)
        ttk.Button(bar, text="QC Layout", command=self.act_qc_layout).pack(side="left", padx=2)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        self.render_btn = ttk.Button(bar, text="▶  Render MP4", command=self.act_render)
        self.render_btn.pack(side="left")
        self.status = ttk.Label(bar, text="", anchor="e", padding=(8, 0))
        self.status.pack(side="right")

    def _build_layout(self):
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        # kiri: daftar scene
        left = ttk.Frame(paned, width=250)
        paned.add(left, weight=0)
        ttk.Label(left, text="Scene", font=("", 12, "bold")).pack(anchor="w", pady=(2, 4))
        self.scene_list = tk.Listbox(left, exportselection=False, activestyle="dotbox")
        self.scene_list.pack(fill="both", expand=True)
        self.scene_list.bind("<<ListboxSelect>>", self._on_scene_select)
        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=4)
        ttk.Button(btns, text="+", width=3, command=self.act_add_scene).pack(side="left")
        ttk.Button(btns, text="⧉", width=3, command=self.act_dup_scene).pack(side="left", padx=2)
        ttk.Button(btns, text="−", width=3, command=self.act_del_scene).pack(side="left")
        ttk.Button(btns, text="↑", width=3, command=lambda: self.act_move_scene(-1)).pack(side="left", padx=(8, 2))
        ttk.Button(btns, text="↓", width=3, command=lambda: self.act_move_scene(1)).pack(side="left")

        # tengah: preview + scrub
        mid = ttk.Frame(paned)
        paned.add(mid, weight=1)
        self.preview_canvas = tk.Canvas(mid, bg="#101014", highlightthickness=0,
                                        width=320, height=560)
        self.preview_canvas.pack(fill="both", expand=True)
        self.preview_canvas.bind("<Configure>", lambda e: self._schedule_preview())
        scrub = ttk.Frame(mid)
        scrub.pack(fill="x", pady=4)
        self.scrub = ttk.Scale(scrub, from_=0.0, to=1.0, orient="horizontal",
                               command=self._on_scrub)
        self.scrub.pack(side="left", fill="x", expand=True)
        self.sec_label = ttk.Label(scrub, text="0.00s", width=10, anchor="e")
        self.sec_label.pack(side="right")
        ttk.Button(scrub, text="⟲", width=3, command=self.act_refresh).pack(side="right", padx=4)

        # kanan: inspector
        right = ttk.Frame(paned, width=430)
        paned.add(right, weight=0)
        ttk.Label(right, text="Komponen", font=("", 12, "bold")).pack(anchor="w", pady=(2, 4))
        self.tree = ttk.Treeview(right, height=8, show="tree")
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        nb = ttk.Frame(right)
        nb.pack(fill="x", pady=3)
        ttk.Button(nb, text="+ Anak", command=self.act_add_child).pack(side="left")
        ttk.Button(nb, text="⧉", width=3, command=self.act_dup_node).pack(side="left", padx=2)
        ttk.Button(nb, text="−", width=3, command=self.act_del_node).pack(side="left")
        ttk.Button(nb, text="↑", width=3, command=lambda: self.act_move_node(-1)).pack(side="left", padx=(8, 2))
        ttk.Button(nb, text="↓", width=3, command=lambda: self.act_move_node(1)).pack(side="left")

        self.form_area = ScrollableFrame(right)
        self.form_area.pack(fill="both", expand=True, pady=(4, 0))

        # bawah: log
        logf = ttk.Labelframe(self, text="Log", padding=4)
        logf.pack(fill="x", padx=8, pady=(0, 8))
        self.log_text = tk.Text(logf, height=7, wrap="word", state="disabled")
        self.log_text.pack(fill="both", expand=True)

    # ------------------------------------------------------------- util/state
    def log(self, msg: str):
        self._queue.put(("log", msg))

    def _drain_log(self):
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", str(payload).rstrip() + "\n")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
                elif kind == "done":
                    self._busy = False
                    self.render_btn.configure(state="normal")
        except queue.Empty:
            pass
        self.after(150, self._drain_log)

    def _set_status(self, extra: str = ""):
        name = Path(self.path).name if self.path else "(belum disimpan)"
        mark = " •" if self.dirty else ""
        text = f"{name}{mark}"
        if extra:
            text = f"{extra}   |   {text}"
        self.status.configure(text=text)

    def _invalidate(self):
        self.comp = None
        self.dirty = True
        self._set_status()
        self._schedule_preview()

    def _schedule_preview(self):
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(250, self.refresh_preview)

    def _schedule_apply(self, fn):
        if self._apply_job:
            self.after_cancel(self._apply_job)
        self._apply_job = self.after(300, fn)

    def _get_comp(self):
        if self.comp is None:
            self.comp = build_composition(self.project, warn=self._warn_once)
        return self.comp

    def _warn_once(self, msg: str):
        """Tampilkan peringatan sekali saja (penyesuaian dialek, gambar
        placeholder, field yang diabaikan) supaya tidak membanjiri panel Log."""
        if msg not in self._seen_warnings:
            self._seen_warnings.add(msg)
            self.log(f"[info] {msg}")

    def _seq(self, index: int | None = None) -> dict:
        return self.project["sequences"][self.sel_scene if index is None else index]

    def _node(self, path: tuple[int, ...]) -> dict:
        node = self._seq()["root"]
        for i in path:
            node = node["children"][i]
        return node

    def _parent_and_index(self, path: tuple[int, ...]):
        if path == ():
            return None, None
        parent = self._node(path[:-1])
        return parent, path[-1]

    # ------------------------------------------------------------- preview
    def refresh_preview(self):
        self._preview_job = None
        try:
            comp = self._get_comp()
        except Exception as e:
            # Catat sekali di panel Log supaya pesannya tidak hilang dari kanvas.
            msg = f"{type(e).__name__}: {e}"
            if msg != self._last_build_err:
                self._last_build_err = msg
                self.log(f"[komponen] gagal dibangun: {msg}")
            self._canvas_msg(f"Gagal build komponen:\n{e}")
            return
        self._last_build_err = None
        total = max(0.1, float(comp.total_duration))
        self.scrub.configure(to=total)
        if self.cur_sec > total:
            self.cur_sec = total
        frame = max(0, int(self.cur_sec * comp.fps))
        img = Image.frombytes("RGB", (comp.width, comp.height), comp.render_frame(frame))
        cw = max(50, self.preview_canvas.winfo_width())
        ch = max(50, self.preview_canvas.winfo_height())
        s = min(cw / comp.width, ch / comp.height)
        nw, nh = max(1, int(comp.width * s)), max(1, int(comp.height * s))
        img = img.resize((nw, nh), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(img)
        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(cw // 2, ch // 2, image=self._photo)
        self.sec_label.configure(text=f"{self.cur_sec:.2f}s")

    def _canvas_msg(self, text: str):
        self.preview_canvas.delete("all")
        cw = max(50, self.preview_canvas.winfo_width())
        ch = max(50, self.preview_canvas.winfo_height())
        self.preview_canvas.create_text(cw // 2, ch // 2, text=text, fill="#ff8080",
                                        width=cw - 20, justify="center")

    def _on_scrub(self, value):
        self.cur_sec = float(value)
        self._schedule_preview()

    def act_refresh(self):
        self.comp = None
        self.refresh_preview()

    # ------------------------------------------------------------- scenes
    def refresh_scenes(self):
        self.scene_list.delete(0, "end")
        for i, s in enumerate(self.project["sequences"]):
            label = (f"{i + 1}. {s.get('start_sec', 0):.1f}–"
                     f"{s.get('start_sec', 0) + s.get('duration_sec', 0):.1f}s"
                     f"  [{s.get('transition', 'cut')}]")
            self.scene_list.insert("end", label)
        n = len(self.project["sequences"])
        if n == 0:
            self.sel_scene = -1
        else:
            self.sel_scene = min(max(self.sel_scene, 0), n - 1)
            self.scene_list.selection_clear(0, "end")
            self.scene_list.selection_set(self.sel_scene)
        self._build_tree()
        self._show_form()

    def _on_scene_select(self, _event=None):
        sel = self.scene_list.curselection()
        if not sel:
            return
        self.sel_scene = sel[0]
        self.sel_path = None
        self._build_tree()
        self._show_form()
        if self.project["sequences"]:
            self.cur_sec = self._seq().get("start_sec", 0.0)
            self._schedule_preview()

    def act_add_scene(self):
        seqs = self.project["sequences"]
        self._push_undo()
        last_end = 0.0
        if seqs:
            last = seqs[-1]
            last_end = last.get("start_sec", 0.0) + last.get("duration_sec", 3.0)
        root = default_component("VStack")
        root["children"] = [default_component("Badge"), default_component("Text")]
        seqs.append({
            "start_sec": round(last_end, 3), "duration_sec": 3.0, "fade_out_sec": 0.35,
            "transition": "cut", "transition_sec": 0.0, "cues": [], "root": root,
        })
        self.sel_scene = len(seqs) - 1
        self.sel_path = None
        self.refresh_scenes()
        self._invalidate()

    def act_dup_scene(self):
        if self.sel_scene < 0:
            return
        import copy
        self._push_undo()
        seqs = self.project["sequences"]
        clone = copy.deepcopy(seqs[self.sel_scene])
        clone["start_sec"] = round(
            clone.get("start_sec", 0.0) + clone.get("duration_sec", 3.0), 3)
        seqs.insert(self.sel_scene + 1, clone)
        self.sel_scene += 1
        self.refresh_scenes()
        self._invalidate()

    def act_del_scene(self):
        if self.sel_scene < 0:
            return
        if not messagebox.askyesno("Hapus scene", "Hapus scene ini?"):
            return
        self._push_undo()
        self.project["sequences"].pop(self.sel_scene)
        self.sel_scene = min(self.sel_scene, len(self.project["sequences"]) - 1)
        self.sel_path = None
        self.refresh_scenes()
        self._invalidate()

    def act_move_scene(self, delta: int):
        i = self.sel_scene
        self._push_undo()
        j = i + delta
        seqs = self.project["sequences"]
        if i < 0 or j < 0 or j >= len(seqs):
            return
        seqs[i], seqs[j] = seqs[j], seqs[i]
        self.sel_scene = j
        self.refresh_scenes()
        self._invalidate()

    # ------------------------------------------------------------- tree/nodes
    def _build_tree(self):
        self.tree.delete(*self.tree.get_children())
        self._tree_map = {}
        if self.sel_scene < 0:
            return

        def add(parent_iid, node, path):
            iid = "root" if path == () else f"{parent_iid}.{path[-1]}"
            suffix = "" if path == () else f"  #{path[-1] + 1}"
            self.tree.insert(parent_iid, "end", iid=iid,
                             text=f"{node.get('type', '?')}{suffix}", open=True)
            self._tree_map[iid] = path
            for i, _child in enumerate(node.get("children", []) or []):
                add(iid, node["children"][i], path + (i,))

        add("", self._seq()["root"], ())
        if self.sel_path is not None and self.sel_path in self._tree_map.values():
            for iid, p in self._tree_map.items():
                if p == self.sel_path:
                    self.tree.selection_set(iid)
                    break

    def _on_tree_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        self.sel_path = self._tree_map.get(sel[0])
        self._show_form()

    def act_add_child(self):
        if self.sel_scene < 0:
            return
        self._push_undo()
        target_path = self.sel_path if self.sel_path is not None else ()
        target = self._node(target_path)
        if target.get("type") not in CONTAINER_TYPES:
            messagebox.showinfo(
                "Bukan container",
                f"'{target.get('type')}' tidak bisa punya anak.\n"
                f"Pilih VStack atau Stack dulu.")
            return
        ctype = self._ask_choice("Tambah komponen", list(ADDABLE_TYPES), "Text")
        if not ctype:
            return
        target.setdefault("children", []).append(default_component(ctype))
        self.sel_path = target_path + (len(target["children"]) - 1,)
        self._build_tree()
        self._show_form()
        self._invalidate()

    def act_dup_node(self):
        if self.sel_path is None or self.sel_path == () or self.sel_scene < 0:
            return
        import copy
        self._push_undo()
        parent, idx = self._parent_and_index(self.sel_path)
        parent["children"].insert(idx + 1, copy.deepcopy(parent["children"][idx]))
        self.sel_path = self.sel_path[:-1] + (idx + 1,)
        self._build_tree()
        self._show_form()
        self._invalidate()

    def act_del_node(self):
        if self.sel_path is None or self.sel_path == () or self.sel_scene < 0:
            messagebox.showinfo("Tidak bisa", "Root scene tidak bisa dihapus.")
            return
        self._push_undo()
        parent, idx = self._parent_and_index(self.sel_path)
        parent["children"].pop(idx)
        self.sel_path = None
        self._build_tree()
        self._show_form()
        self._invalidate()

    def act_move_node(self, delta: int):
        if self.sel_path is None or self.sel_path == () or self.sel_scene < 0:
            return
        self._push_undo()
        parent, idx = self._parent_and_index(self.sel_path)
        j = idx + delta
        if j < 0 or j >= len(parent["children"]):
            return
        parent["children"][idx], parent["children"][j] = parent["children"][j], parent["children"][idx]
        self.sel_path = self.sel_path[:-1] + (j,)
        self._build_tree()
        self._show_form()
        self._invalidate()

    # ------------------------------------------------------------- undo/redo
    def _push_undo(self):
        """Simpan snapshot sebelum perubahan struktural."""
        import copy
        self._undo.append(copy.deepcopy(self.project))
        if len(self._undo) > 60:
            self._undo.pop(0)
        self._redo.clear()

    def act_undo(self, _e=None):
        if not self._undo:
            self.log("[undo] tidak ada langkah untuk dibatalkan")
            return "break"
        import copy
        self._redo.append(copy.deepcopy(self.project))
        self.project = self._undo.pop()
        self._refresh_after_history("undo")
        return "break"

    def act_redo(self, _e=None):
        if not self._redo:
            self.log("[redo] tidak ada langkah untuk diulang")
            return "break"
        import copy
        self._undo.append(copy.deepcopy(self.project))
        self.project = self._redo.pop()
        self._refresh_after_history("redo")
        return "break"

    def _refresh_after_history(self, what: str):
        n = len(self.project.get("sequences", []))
        self.sel_scene = min(max(self.sel_scene, 0), n - 1) if n else -1
        self.sel_path = None
        self.comp = None
        self.refresh_scenes()
        self._invalidate()
        self.log(f"[{what}] langkah {'diterapkan' if what == 'undo' else 'diulang'} "
                 f"— {n} scene")

    # ------------------------------------------------------------- galeri
    def act_gallery(self):
        """Galeri template diagram: pilih -> tambah Shape siap pakai."""
        from .diagrams import DIAGRAMS, build_shape
        from PIL import Image, ImageTk

        if self.sel_scene < 0:
            messagebox.showinfo("Belum ada scene", "Tambahkan scene dulu.")
            return

        dlg = tk.Toplevel(self)
        dlg.title("Galeri Diagram")
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry("900x620")

        ttk.Label(dlg, text="Pilih diagram — bentuknya bisa diedit setelah ditambahkan.",
                  padding=(10, 8)).pack(anchor="w")

        body = ttk.Frame(dlg)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        listbox = tk.Listbox(body, width=30, exportselection=False)
        listbox.pack(side="left", fill="y")
        for dg in DIAGRAMS:
            listbox.insert("end", dg.title)

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        preview = tk.Label(right, bg="#0e1014")
        preview.pack(fill="both", expand=True)
        desc = ttk.Label(right, text="", wraplength=520, foreground="#555")
        desc.pack(anchor="w", pady=6)

        state = {"photo": None, "name": None}

        def show(_e=None):
            sel = listbox.curselection()
            if not sel:
                return
            dg = DIAGRAMS[sel[0]]
            state["name"] = dg.name
            desc.configure(text=dg.hint)
            spec = build_shape(dg.name)
            from engine import Shape
            sh = Shape(items=spec["items"], width=spec["width"],
                       height=spec["height"],
                       background=tuple(spec["background"]), radius=spec["radius"])
            img = sh.draw_tile(0, 30).convert("RGB")
            cw = max(200, preview.winfo_width() or 520)
            ch = max(150, preview.winfo_height() or 380)
            s = min(cw / img.width, ch / img.height, 1.0)
            img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))))
            state["photo"] = ImageTk.PhotoImage(img)
            preview.configure(image=state["photo"], text="")

        listbox.bind("<<ListboxSelect>>", show)
        listbox.selection_set(0)
        dlg.after(80, show)

        def add():
            name = state["name"]
            if not name:
                return
            spec = build_shape(name)
            target_path = self.sel_path if self.sel_path is not None else ()
            target = self._node(target_path)
            if target.get("type") not in CONTAINER_TYPES:
                messagebox.showinfo(
                    "Bukan wadah",
                    "Diagram harus dimasukkan ke VStack/Stack.\n"
                    "Pilih wadahnya di pohon dulu.")
                return
            self._push_undo()
            target.setdefault("children", []).append(spec)
            self.sel_path = target_path + (len(target["children"]) - 1,)
            dlg.destroy()
            self._build_tree()
            self._show_form()
            self._invalidate()
            self.log(f"Diagram ditambahkan: {name}")

        row = ttk.Frame(dlg)
        row.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(row, text="Tambahkan ke scene", command=add).pack(side="right")
        ttk.Button(row, text="Batal", command=dlg.destroy).pack(side="right", padx=6)

    def _ask_choice(self, title, options, default=None):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.grab_set()
        result = {"v": None}
        ttk.Label(dlg, text=title, padding=10).pack()
        var = tk.StringVar(value=default or options[0])
        ttk.Combobox(dlg, textvariable=var, values=options, state="readonly").pack(padx=10)
        row = ttk.Frame(dlg)
        row.pack(pady=10)

        def ok():
            result["v"] = var.get()
            dlg.destroy()
        ttk.Button(row, text="Tambah", command=ok).pack(side="left", padx=4)
        ttk.Button(row, text="Batal", command=dlg.destroy).pack(side="left")
        dlg.wait_window()
        return result["v"]

    # ------------------------------------------------------------- forms
    def _clear_form(self):
        self._cancel_apply()
        for w in self.form_area.inner.winfo_children():
            w.destroy()

    def _cancel_apply(self):
        """Batalkan apply tertunda (mis. saat ganti pilihan/form dibangun ulang)."""
        if self._apply_job:
            self.after_cancel(self._apply_job)
            self._apply_job = None

    def _show_form(self):
        self._clear_form()
        parent = self.form_area.inner
        if self.sel_scene < 0:
            ttk.Label(parent, text="Belum ada scene. Klik '+' untuk menambah.",
                      padding=8).pack(anchor="w")
            return

        # 1) Metadata scene
        ttk.Label(parent, text="Scene", font=("", 11, "bold")).pack(anchor="w", pady=(4, 2))
        scene = self._seq()
        special = {
            "cues": (lambda s: cues_to_text(s.get("cues")),
                     lambda s, v: s.__setitem__("cues", cues_from_text(v))),
            "silence": (lambda s: silence_to_text(s.get("silence")),
                        lambda s, v: s.__setitem__("silence", silence_from_text(v))),
        }
        sf = Form(parent, SCENE_FIELDS, scene, special)

        # 2) Komponen terpilih
        if self.sel_path is not None:
            node = self._node(self.sel_path)
            ttk.Separator(parent).pack(fill="x", pady=6)
            ttk.Label(parent, text=f"Komponen: {node.get('type')}",
                      font=("", 11, "bold")).pack(anchor="w", pady=(0, 2))
            cf = Form(parent, SCHEMA[node["type"]], node)
            if node.get("type") == "Shape":
                ttk.Separator(parent).pack(fill="x", pady=6)
                ttk.Label(parent, text="Bentuk-bentuk di dalamnya",
                          font=("", 11, "bold")).pack(anchor="w")
                ShapeEditor(parent, node.setdefault("items", []),
                            on_change=self._on_shape_change,
                            before_change=self._push_undo)
        else:
            cf = None
            ttk.Label(parent, text="(pilih node di pohon untuk mengedit komponen)",
                      foreground="#888", padding=(0, 8)).pack(anchor="w")

        def apply():
            errs = sf.apply()
            if cf:
                errs += cf.apply()
            if errs:
                self.log("[form] " + "; ".join(errs))
            self.refresh_scenes_labels_only()
            self._invalidate()

        sf.bind_change(lambda: self._schedule_apply(apply))
        if cf:
            cf.bind_change(lambda: self._schedule_apply(apply))

    def _on_shape_change(self):
        """Perubahan dari ShapeEditor: gambar ulang preview + tandai berubah."""
        self._invalidate()

    def refresh_scenes_labels_only(self):
        """Perbarui teks daftar scene tanpa mengubah pilihan/tree."""
        sel = self.sel_scene
        self.scene_list.delete(0, "end")
        for i, s in enumerate(self.project["sequences"]):
            label = (f"{i + 1}. {s.get('start_sec', 0):.1f}–"
                     f"{s.get('start_sec', 0) + s.get('duration_sec', 0):.1f}s"
                     f"  [{s.get('transition', 'cut')}]")
            self.scene_list.insert("end", label)
        if sel >= 0:
            self.scene_list.selection_clear(0, "end")
            self.scene_list.selection_set(sel)

    # ------------------------------------------------------------- file ops
    def act_new(self):
        if not self._confirm_discard():
            return
        self.project = example_project()
        self.path = None
        self.dirty = True
        self._seen_warnings.clear()
        self.sel_scene = 0
        self.sel_path = None
        self.comp = None
        self.refresh_scenes()
        self._set_status()
        self._schedule_preview()

    def act_open(self):
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(
            title="Buka proyek", filetypes=[("Proyek JSON", "*.json"), ("Semua", "*.*")])
        if not path:
            return
        self._seen_warnings.clear()
        self.log(f"Dibuka: {path}")
        try:
            self.project = load_project(path, warn=self._warn_once)
        except Exception as e:
            messagebox.showerror("Gagal membuka", str(e))
            return
        self.path = path
        self.dirty = False
        self.sel_scene = 0 if self.project["sequences"] else -1
        self.sel_path = None
        self.comp = None
        self.refresh_scenes()
        self._set_status()
        self._schedule_preview()

    def act_save(self):
        if not self.path:
            return self.act_save_as()
        try:
            save_project(self.path, self.project)
        except Exception as e:
            messagebox.showerror("Gagal menyimpan", str(e))
            return
        self.dirty = False
        self._set_status()
        self.log(f"Disimpan: {self.path}")

    def act_save_as(self):
        path = filedialog.asksaveasfilename(
            title="Simpan proyek", defaultextension=".json",
            filetypes=[("Proyek JSON", "*.json")])
        if not path:
            return
        self.path = path
        self.act_save()

    def act_import_scene(self):
        path = filedialog.askopenfilename(
            title="Impor scene.py", filetypes=[("Skrip Python", "*.py"), ("Semua", "*.*")])
        if not path:
            return
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("_imported_scene", path)
            mod = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(Path(path).parent))
            spec.loader.exec_module(mod)
            comp = getattr(mod, "comp")
            data = composition_to_dict(comp)
        except Exception as e:
            messagebox.showerror("Gagal impor", f"{type(e).__name__}: {e}")
            return
        self.project["composition"] = data["composition"]
        self.project["sequences"] = data["sequences"]
        self.project["audio"]["voiceover"] = getattr(mod, "AUDIO_FILE", None)
        self._seen_warnings.clear()
        self.sel_scene = 0
        self.sel_path = None
        self.refresh_scenes()
        self._invalidate()
        self.log(f"Diimpor {len(data['sequences'])} scene dari {Path(path).name}")

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        return messagebox.askyesno(
            "Perubahan belum disimpan", "Buang perubahan dan lanjut?")

    # ------------------------------------------------------------- presets
    def act_preset(self, name):
        p = PRESETS[name]

        def walk(node):
            t = node.get("type")
            if t == "Badge":
                node["bg_color"] = list(p["badge_bg"])
                node["text_color"] = list(p["badge_text"])
            elif t == "Text":
                node["color"] = list(p["text"])
            elif t == "CaptionHighlight":
                node["highlight_bg"] = list(p["accent"])
            for c in node.get("children", []) or []:
                walk(c)

        for s in self.project["sequences"]:
            walk(s["root"])
        if "bg" in p:
            self.project["composition"]["bg_color"] = list(p["bg"])
        self._clear_form()
        self._show_form()
        self._invalidate()
        self.log(f"Preset diterapkan: {name}")

    # ------------------------------------------------------------- settings
    def act_settings(self):
        dlg = tk.Toplevel(self)
        dlg.title("Pengaturan Proyek")
        dlg.geometry("560x600")
        dlg.transient(self)
        nb = ttk.Notebook(dlg)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        comp_flat = composition_to_flat(self.project["composition"])
        audio_flat = audio_to_flat(self.project["audio"])
        render_flat = dict(self.project["render"])

        def tab(title, fields, store, commit, special=None):
            frame = ScrollableFrame(nb)
            nb.add(frame, text=title)
            form = Form(frame.inner, fields, store, special)
            apply = lambda: (form.apply(), commit())
            form.bind_change(lambda: self._schedule_apply(apply))
            ttk.Button(frame.inner, text="Terapkan", command=apply).pack(pady=8)
            return form

        def commit_comp():
            self.project["composition"] = composition_from_flat(
                comp_flat, self.project.get("composition"))
            self._invalidate()

        def commit_audio():
            try:
                self.project["audio"] = audio_from_flat(audio_flat)
            except Exception as e:
                self.log(f"[audio] {e}")
            self._invalidate()

        def commit_render():
            self.project["render"] = render_flat
            self._invalidate()

        tab("Komposisi", COMPOSITION_EDIT_FIELDS, comp_flat, commit_comp)
        tab("Audio", AUDIO_FIELDS, audio_flat, commit_audio)
        tab("Render", RENDER_FIELDS, render_flat, commit_render)

        dlg.bind("<Destroy>", lambda e: self._cancel_apply())
        ttk.Button(dlg, text="Tutup", command=dlg.destroy).pack(pady=(0, 8))

    # ------------------------------------------------------------- background
    def _run_bg(self, fn, name="tugas"):
        if self._busy:
            messagebox.showinfo("Sibuk", "Masih ada proses berjalan.")
            return
        self._busy = True
        self.render_btn.configure(state="disabled")
        self.log(f"— mulai: {name} —")

        log_fn = self.log            # jangan pakai self.log di dalam _Tee: `self` di
        real_stdout = sys.stdout     # sana adalah objek _Tee, bukan aplikasinya.

        def worker():
            import contextlib

            class _Tee:
                encoding = getattr(real_stdout, "encoding", "utf-8")

                def write(self, s):
                    if s and s.strip():
                        log_fn(str(s).rstrip())
                    return len(s or "")

                def flush(self):
                    pass

                def isatty(self):
                    return False

                def __getattr__(self, name):   # teruskan atribut lain ke stdout asli
                    return getattr(real_stdout, name)

            try:
                with contextlib.redirect_stdout(_Tee()):
                    fn(log_fn)
            except Exception as e:
                log_fn(f"[{name}] ERROR: {type(e).__name__}: {e}")
            finally:
                self._queue.put(("done", name))

        threading.Thread(target=worker, daemon=True).start()

    def act_render(self):
        base = str(Path(self.path).resolve().parent) if self.path else str(Path.cwd())
        proj = self.project

        def job(log):
            from .render import render_project
            out = render_project(proj, base_dir=base, log=log)
            log(f"MP4 siap: {out}")

        self._run_bg(job, "render")

    def act_qc_layout(self):
        proj = self.project

        def job(log):
            from .render import check_layout
            check_layout(proj, samples=9, log=log)

        self._run_bg(job, "QC layout")

    def act_readcheck(self):
        """Cek keterbacaan teks di seluruh proyek."""
        proj = self.project

        def job(log):
            from engine.readcheck import readcheck
            res = readcheck(build_composition(proj, warn=log), verbose=False)
            if res["ok"]:
                log(f"Keterbacaan: semua {len(res['items'])} teks cukup waktu baca.")
                return None
            for it in res["failed"]:
                why = ("tidak pernah tampil penuh" if it["status"] == "never_full"
                       else f"kurang {it['need_sec'] - it['have_sec']:.2f}s")
                log(f"[baca] scene {it['scene']} {it['kind']}: butuh "
                    f"{it['need_sec']}s, ada {it['have_sec']}s — {why}")
                log(f'        "{it["text"]}"')
            log(f"Keterbacaan: {len(res['failed'])} teks bermasalah "
                f"dari {len(res['items'])}.")
            return res

        self._run_bg(job, "cek keterbacaan")

    def act_poster(self):
        """Simpan poster (frame terbaik)."""
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            title="Simpan poster", defaultextension=".jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")])
        if not path:
            return
        proj = self.project

        def job(log):
            from engine.poster import save_poster
            p = save_poster(build_composition(proj, warn=log), path)
            log(f"Poster tersimpan: {p}")
            return p

        self._run_bg(job, "poster")

    def act_apply_style(self):
        """Terapkan STYLE.md ke proyek."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Pilih STYLE.md",
            filetypes=[("Markdown", "*.md"), ("Semua", "*.*")],
            initialdir=str(Path(__file__).resolve().parent.parent / "styles"))
        if not path:
            return
        try:
            from engine.style import apply_style, load_style
            style = load_style(path)
        except Exception as e:
            messagebox.showerror("Gaya tidak terbaca", f"{type(e).__name__}: {e}")
            return
        self._push_undo()
        apply_style(self.project, style, force=True)
        self._show_form()
        self._invalidate()
        self.log(f"Style diterapkan: {style.get('name')} — "
                 f"palet {len(style.get('palette', {}))} warna")

    def act_caption(self):
        dlg = tk.Toplevel(self)
        dlg.title("Auto-caption dari naskah")
        dlg.transient(self)
        dlg.grab_set()
        pad = {"padx": 8, "pady": 4}

        ttk.Label(dlg, text="Bikin caption tersinkron: transkripsi audio → align naskah "
                            "→ pecah jadi scene CaptionHighlight.").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 4))

        vars_ = {
            "audio": tk.StringVar(value=self.project["audio"].get("voiceover") or ""),
            "script": tk.StringVar(),
            "model": tk.StringVar(value="base"),
            "lang": tk.StringVar(value="id"),
            "replace": tk.BooleanVar(value=True),
            "max_words": tk.StringVar(value="5"),
            "badge": tk.StringVar(),
            "srt": tk.StringVar(),
        }

        def file_row(r, label, key, kinds):
            ttk.Label(dlg, text=label).grid(row=r, column=0, sticky="w", **pad)
            ttk.Entry(dlg, textvariable=vars_[key], width=42).grid(row=r, column=1, **pad)

            def pick():
                p = filedialog.askopenfilename(filetypes=kinds)
                if p:
                    vars_[key].set(p)
            ttk.Button(dlg, text="…", width=3, command=pick).grid(row=r, column=2, **pad)

        file_row(1, "Audio VO", "audio",
                 [("Audio", "*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.aiff"), ("Semua", "*.*")])
        file_row(2, "Naskah (.txt)", "script",
                 [("Teks", "*.txt *.md"), ("Semua", "*.*")])
        file_row(8, "Simpan SRT (opsional)", "srt", [("SRT", "*.srt"), ("Semua", "*.*")])

        def use_script_from_json():
            """Ambil naskah dari audio.voiceover[i].text di proyek (dialek lain)."""
            from .adapt import clip_script, script_file

            clips = self.project.get("audio", {}).get("voiceover_clips") or []
            text = clip_script(clips)
            if not text:
                messagebox.showinfo(
                    "Naskah tidak ada",
                    "Proyek ini tidak menyimpan naskah per klip.\n"
                    "Pilih file naskah .txt manual.")
                return
            path = script_file(clips)
            vars_["script"].set(path)
            lines = len(text.splitlines())
            self.log(f"[info] naskah diambil dari proyek: {lines} kalimat -> {path}")

        ttk.Button(dlg, text="Pakai naskah dari JSON",
                   command=use_script_from_json).grid(row=2, column=3, padx=4, pady=4)

        ttk.Label(dlg, text="Model").grid(row=3, column=0, sticky="w", **pad)
        mrow = ttk.Frame(dlg)
        mrow.grid(row=3, column=1, sticky="w", **pad)
        ttk.Combobox(mrow, textvariable=vars_["model"],
                     values=("tiny", "base", "small", "medium"),
                     state="readonly", width=10).pack(side="left")
        ttk.Label(mrow, text="  Bahasa").pack(side="left")
        ttk.Combobox(mrow, textvariable=vars_["lang"],
                     values=("id", "en", "ms", "auto"),
                     state="readonly", width=8).pack(side="left")
        ttk.Label(dlg, text="Maks kata/screen").grid(row=4, column=0, sticky="w", **pad)
        ttk.Entry(dlg, textvariable=vars_["max_words"], width=12).grid(row=4, column=1, sticky="w", **pad)
        ttk.Checkbutton(dlg, text="Ganti scene caption lama (jangan menumpuk)",
                        variable=vars_["replace"]).grid(row=7, column=0,
                                                        columnspan=2, sticky="w", **pad)
        ttk.Label(dlg, text="Badge (opsional)").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(dlg, textvariable=vars_["badge"], width=30).grid(row=5, column=1, sticky="w", **pad)

        def go():
            audio = vars_["audio"].get().strip()
            script = vars_["script"].get().strip()
            if not audio or not script:
                messagebox.showwarning("Kurang data", "Isi Audio VO dan file naskah dulu.")
                return
            opts = {}
            for k, var in vars_.items():
                v = var.get()
                opts[k] = v if isinstance(v, bool) else str(v).strip()
            dlg.destroy()
            self._make_caption(opts)

        row = ttk.Frame(dlg)
        row.grid(row=9, column=0, columnspan=3, pady=10)
        ttk.Button(row, text="Buat Caption", command=go).pack(side="left", padx=4)
        ttk.Button(row, text="Batal", command=dlg.destroy).pack(side="left")

    def _make_caption(self, opts: dict):
        from engine.core import get_audio_duration

        proj = self.project
        base = str(Path(self.path).resolve().parent) if self.path else str(Path.cwd())
        self._push_undo()

        audio = opts["audio"]
        if not Path(audio).is_absolute():
            cand = Path(base) / audio
            if cand.exists():
                audio = str(cand)
        script_path = opts["script"]
        script_text = Path(script_path).read_text(encoding="utf-8")

        def job(log):
            from engine.timeline import align_script, caption_chunks, snap_script, to_srt
            from engine.transcribe import extract_word_timestamps

            log(f"Transkripsi ({opts.get('model', 'base')}, "
                f"bahasa {opts.get('lang', 'id')})…")
            words = extract_word_timestamps(audio, model_size=opts.get("model", "base"),
                                            language=opts.get("lang") or None)
            log(f"{len(words)} kata terdeteksi. Menyelaraskan naskah…")
            word_t, bounds = snap_script(align_script(words, script_text), script_text, audio)
            chunks = caption_chunks(word_t, script_text,
                                    max_words_per_chunk=int(float(opts["max_words"])))
            total = get_audio_duration(audio)
            if chunks:
                last = chunks[-1]
                last["duration_sec"] = max(last["duration_sec"],
                                           total - last["start_sec"])
            if opts["srt"]:
                Path(opts["srt"]).write_text(to_srt(chunks), encoding="utf-8")
                log(f"SRT: {opts['srt']}")

            if opts.get("replace"):
                proj["sequences"] = [
                    s for s in proj["sequences"]
                    if not _is_caption_scene(s)
                ]
                log("scene caption lama dibuang, diganti yang baru.")

            for ch in chunks:
                proj["sequences"].append({
                    "start_sec": ch["start_sec"], "duration_sec": ch["duration_sec"],
                    "fade_out_sec": 0.08, "transition": "cut", "transition_sec": 0.0,
                    "cues": [["iris", 0.02]] if opts["badge"] else [],
                    "root": self._caption_root_dict(ch["words"], opts["badge"]),
                })
            proj["audio"]["voiceover"] = audio
            log(f"{len(chunks)} scene caption ditambahkan.")
            self.after(0, self._after_caption)

        self._run_bg(job, "auto-caption")

    @staticmethod
    def _caption_root_dict(words, badge_text):
        children = []
        if badge_text:
            b = default_component("Badge")
            b.update({"label": badge_text, "bg_color": [255, 107, 0]})
            children.append(b)
        cap = default_component("CaptionHighlight")
        cap.update({"words": [{"word": w["word"], "start": float(w["start"]),
                               "end": float(w["end"])} for w in words],
                    "size": 52, "max_width": 860, "highlight_bg": [255, 107, 0]})
        children.append(cap)
        root = default_component("VStack")
        root.update({"gap": 36, "children": children})
        return root

    def _after_caption(self):
        self.comp = None
        self.dirty = True
        self.sel_scene = 0
        self.sel_path = None
        self.refresh_scenes()
        self._set_status()
        self._schedule_preview()


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    app = StudioApp(path)
    app.after(200, app._drain_log)
    app.mainloop()


if __name__ == "__main__":
    main()
