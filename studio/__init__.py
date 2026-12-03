"""Mini-Remotion Studio: lapisan aplikasi (spec JSON + GUI) di atas engine.

Isi:
    schema.py   deskripsi field tiap komponen (dipakai form GUI)
    spec.py     codec dua arah komponen <-> dict
    build.py    rakit Composition dari project dict
    render.py   render project (audio mix + export) + QC
    project.py  simpan/muat file proyek JSON
    widgets.py  widget Tk siap pakai
    app.py      aplikasi desktop Tkinter
"""
