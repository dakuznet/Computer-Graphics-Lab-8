from __future__ import annotations

import os
from typing import List, Optional

from geom3d import Point3D, Face, Polyhedron


class ObjError(Exception):
    """Ошибка чтения OBJ (формат файла нарушен)."""

def _parse_vertex_index(token: str, n_vertices: int, line_no: int) -> int:
    head = token.split('/')[0]
    if not head:
        raise ObjError(f"Строка {line_no}: пустой индекс вершины в грани.")
    try:
        idx = int(head)
    except ValueError:
        raise ObjError(f"Строка {line_no}: '{head}' — не целое число.")

    if idx > 0:
        i = idx - 1
    elif idx < 0:
        i = n_vertices + idx
    else:
        raise ObjError(f"Строка {line_no}: индекс 0 в OBJ недопустим.")

    if not 0 <= i < n_vertices:
        raise ObjError(f"Строка {line_no}: индекс {idx} вне диапазона "
                       f"(вершин объявлено: {n_vertices}).")
    return i


def load_obj(path: str, name: Optional[str] = None) -> Polyhedron:
    """
    Прочитать OBJ → Polyhedron (вершины + грани).
    Бросает ObjError с номером строки при некорректном файле.
    """
    vertices: List[Point3D] = []
    faces: List[Face] = []

    with open(path, "r", encoding="utf-8-sig") as fh:
        for line_no, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            parts = line.split()
            key = parts[0].lower()

            # вершина
            if key == "v":
                if len(parts) < 4:
                    raise ObjError(f"Строка {line_no}: у вершины нужно 3 координаты.")
                try:
                    x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    w = float(parts[4]) if len(parts) > 4 else 1.0
                except ValueError:
                    raise ObjError(f"Строка {line_no}: координаты вершины не числа.")
                # однородная координата: приводим к декартовым
                if abs(w) > 1e-12 and abs(w - 1.0) > 1e-12:
                    x, y, z = x / w, y / w, z / w
                vertices.append(Point3D(x, y, z))

            # грань
            elif key == "f":
                if len(parts) < 4:
                    raise ObjError(f"Строка {line_no}: грань должна содержать ≥3 вершин.")
                idx = [_parse_vertex_index(t, len(vertices), line_no)
                       for t in parts[1:]]

                cleaned: List[int] = []
                for i in idx:
                    if not cleaned or cleaned[-1] != i:
                        cleaned.append(i)
                if len(cleaned) > 1 and cleaned[0] == cleaned[-1]:
                    cleaned.pop()       # запись вида "1 2 3 1"
                if len(cleaned) < 3:
                    raise ObjError(f"Строка {line_no}: после очистки в грани <3 вершин.")

                faces.append(Face(cleaned))

    if not vertices:
        raise ObjError("В файле нет ни одной вершины (строки 'v').")

    model_name = name or os.path.splitext(os.path.basename(path))[0]
    return Polyhedron(model_name, vertices, faces)

def save_obj(path: str, poly: Polyhedron, precision: int = 6) -> None:
    """
    Сохранить Polyhedron в OBJ: строки 'v' (вершины) + 'f' (грани).
    """
    safe_name = poly.name.replace(" ", "_")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# Wavefront OBJ\n")
        fh.write(f"# model: {poly.name}\n")
        fh.write(f"# vertices: {len(poly.vertices)}, faces: {len(poly.faces)}\n")
        fh.write(f"o {safe_name}\n")

        for p in poly.vertices:
            fh.write(f"v {p.x:.{precision}f} {p.y:.{precision}f} {p.z:.{precision}f}\n")

        for face in poly.faces:
            fh.write("f " + " ".join(str(i + 1) for i in face.indices) + "\n")