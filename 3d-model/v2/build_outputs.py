"""Builds every v2 output from enclosure.py: STL per part, a print-ready 3MF and viewer.html.

    python build_outputs.py

Needs: build123d, trimesh, manifold3d, numpy.
"""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from build123d import export_stl

import enclosure as E

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V1_STL = ROOT / "v1" / "koreader-button.stl"
LOGO = HERE / "assets" / "kindle-logo.stl"

COLORS = {"body": "#0D6284", "lid": "#0D6284", "logo": "#F99963", "cap": "#F5C518",
          "slider": "#0D6284", "flag": "#F99963"}


def to_mesh(shape) -> trimesh.Trimesh:
    buf = HERE / ".tmp.stl"
    export_stl(shape, str(buf), tolerance=0.01, angular_tolerance=0.15)
    m = trimesh.load(buf)
    buf.unlink()
    return m


def boolean(a, b, op):
    import manifold3d as mf

    def to_mf(m):
        return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))

    r = getattr(to_mf(a), op)(to_mf(b)).to_mesh()
    return trimesh.Trimesh(r.vert_properties[:, :3], r.tri_verts)


def rot(deg, axis):
    return trimesh.transformations.rotation_matrix(np.radians(deg), axis)


def tr(x, y, z):
    return trimesh.transformations.translation_matrix([x, y, z])


# ------------------------------------------------------------------ parts (assembled frame)
def build_parts():
    logo = trimesh.load(LOGO)
    logo.apply_translation([E.BTN_X, 0, E.H])          # asset is stored relative to the button centre
    lid = boolean(to_mesh(E.make_lid()), logo, "__sub__")
    return {
        "body": to_mesh(E.make_body()),
        "lid": lid,
        "logo": logo,
        "cap": to_mesh(E.make_cap()),
        "slider": to_mesh(E.make_slider()),
        "flag": to_mesh(E.make_flag()),
    }


# how each part sits on the bed (assembled -> print frame, before plate placement)
PRINT_POSE = {
    "body": np.eye(4),
    "lid": tr(0, 0, E.H) @ rot(180, [1, 0, 0]),          # top face down: logo inlay on the bed
    "logo": tr(0, 0, E.H) @ rot(180, [1, 0, 0]),
    "cap": rot(180, [1, 0, 0]),                          # flat top on the bed
    "slider": rot(-90, [1, 0, 0]),                       # flange (socket side) on the bed
}
PRINT_POSE["flag"] = PRINT_POSE["slider"]
INLAY_OF = {"lid": "logo", "slider": "flag"}   # second-colour part that moves with it
PLATE_XY = {"body": (128, 100), "lid": (128, 142), "cap": (108, 178), "slider": (140, 178)}


def print_meshes(parts):
    out = {}
    for name, m in parts.items():
        m = m.copy()
        m.apply_transform(PRINT_POSE[name])
        out[name] = m
    # drop each object to the bed and centre it; logo keeps the lid's offset
    for name in ("body", "lid", "cap", "slider"):
        m = out[name]
        b = m.bounds
        off = np.array([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
        m.apply_translation(off)
        if name in INLAY_OF:
            out[INLAY_OF[name]].apply_translation(off)
    return out


# ------------------------------------------------------------------ 3MF (core spec, opens in Bambu/Orca/Prusa)
def write_3mf(meshes, path):
    def mesh_xml(m):
        v = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in m.vertices)
        t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
        return f"<mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh>"

    names = ["body", "lid", "logo", "cap", "slider", "flag"]
    mats = "".join(f'<base name="{n}" displaycolor="{COLORS[n]}FF"/>' for n in names)
    objs, items = [], []
    oid = {n: i + 2 for i, n in enumerate(names)}
    for n in names:
        objs.append(f'<object id="{oid[n]}" name="{n}" type="model" pid="1" pindex="{names.index(n)}">{mesh_xml(meshes[n])}</object>')
    groups = {"lid": 21, "slider": 22}
    for host, gid in groups.items():
        inlay = INLAY_OF[host]
        objs.append(f'<object id="{gid}" name="{host} (+ {inlay} inlay)" type="model"><components>'
                    f'<component objectid="{oid[host]}"/><component objectid="{oid[inlay]}"/></components></object>')
    for n, ob in (("body", oid["body"]), ("lid", 21), ("cap", oid["cap"]), ("slider", 22)):
        x, y = PLATE_XY[n]
        items.append(f'<item objectid="{ob}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Title">KOReader Button v2</metadata>'
             f'<resources><basematerials id="1">{mats}</basematerials>{"".join(objs)}</resources>'
             f'<build>{"".join(items)}</build></model>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


# ------------------------------------------------------------------ v1 parts for the viewer comparison
def v1_parts():
    st = trimesh.load(V1_STL)
    pieces = st.split(only_watertight=False)
    body = next(p for p in pieces if np.allclose(p.extents, [29, 54, 16], atol=0.1))
    lid = next(p for p in pieces if np.allclose(p.extents, [27, 52, 8], atol=0.1))
    logo = trimesh.util.concatenate([p for p in pieces if p.extents[2] < 0.6])
    body.apply_transform(rot(-90, [0, 0, 1]) @ tr(-152, -128, 0))
    lid_pose = tr(0, 0, 16) @ rot(180, [1, 0, 0]) @ rot(-90, [0, 0, 1]) @ tr(-113, -128, 0)
    lid.apply_transform(lid_pose)
    logo.apply_transform(lid_pose)
    return {"body": body, "lid": lid, "logo": logo}


def stl_bytes(m):
    return m.export(file_type="stl")


def main():
    parts = build_parts()
    printed = print_meshes(parts)

    files = {
        "koreader-button-v2-body.stl": printed["body"],
        "koreader-button-v2-lid.stl": printed["lid"],
        "koreader-button-v2-lid-logo-inlay.stl": printed["logo"],
        "koreader-button-v2-button-cap.stl": printed["cap"],
        "koreader-button-v2-slider.stl": printed["slider"],
        "koreader-button-v2-slider-flag-inlay.stl": printed["flag"],
    }
    for fname, m in files.items():
        (HERE / fname).write_bytes(stl_bytes(m))
    write_3mf(printed, HERE / "koreader-button-v2.3mf")

    # explode vectors (mm) for the viewer, in the assembled frame
    explode = {"body": [0, 0, 0], "lid": [0, 0, 22], "logo": [0, 0, 22], "cap": [0, 0, 12],
               "slider": [0, -12, 0], "flag": [0, -12, 0]}
    # show the slider pushed to ON so the coloured flag is visible in the viewer
    for n in ("slider", "flag"):
        parts[n] = parts[n].copy()
        parts[n].apply_translation([E.ON_TOWARD * E.TRAVEL / 2, 0, 0])
    v2 = [{"name": n, "color": COLORS[n], "explode": explode[n],
           "stl": base64.b64encode(stl_bytes(parts[n])).decode()} for n in ("body", "lid", "logo", "cap", "slider", "flag")]
    v1 = [{"name": n, "color": COLORS[n], "explode": {"body": [0, 0, 0], "lid": [0, 0, 20], "logo": [0, 0, 20]}[n],
           "stl": base64.b64encode(stl_bytes(m)).decode()} for n, m in v1_parts().items()]

    # stand-in electronics so the fit can be checked
    e = E
    xiao_x0 = -e.L / 2 + e.USB_WALL
    electronics = [
        {"name": "XIAO ESP32-C6", "size": [e.XIAO_L, e.XIAO_W, e.XIAO_PCB_T], "pos": [xiao_x0 + e.XIAO_L / 2, 0, e.PCB_BOT + e.XIAO_PCB_T / 2], "color": "#1a1a1a"},
        {"name": "USB-C", "size": [7.4, 8.94, e.USB_RX_H], "pos": [xiao_x0 + 3.7, 0, e.USB_Z], "color": "#b0b0b0"},
        {"name": "802530 LiPo", "size": [30, 25, 8], "pos": [e.BATT_END - 15, 0, e.RAIL_TOP + 4], "color": "#c9c9c9"},
        {"name": "6x6 tact switch", "size": [6, 6, 3.5], "pos": [e.BTN_X, 0, e.TACT_BASE + 1.75], "color": "#333333"},
        {"name": "tact plunger", "cyl": [1.75, e.TACT_H - 3.5], "pos": [e.BTN_X, 0, e.TACT_BASE + 3.5 + (e.TACT_H - 3.5) / 2], "color": "#555555"},
        {"name": "SS12D00G4", "size": [e.SW_L, e.SW_D, e.SW_H], "pos": [e.SW_X, e.SW_FACE_Y + e.SW_D / 2, e.SW_Z], "color": "#222222"},
    ]
    downloads = list(files) + ["koreader-button-v2.3mf"]
    payload = {"v2": v2, "v1": v1, "electronics": electronics, "downloads": downloads,
               "dims": {"v2": [e.L, e.W, e.H], "v1": [54, 29, 16]}}
    for d in downloads:
        payload.setdefault("blobs", {})[d] = base64.b64encode((HERE / d).read_bytes()).decode()
    tpl = (HERE / "viewer.template.html").read_text()
    (ROOT / "viewer.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(payload)))
    print("wrote", ", ".join(downloads), "and ../viewer.html")


if __name__ == "__main__":
    main()
