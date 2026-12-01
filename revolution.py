import math
import tkinter as tk
from tkinter import ttk, messagebox

import matrices3d as m3d
from geom3d import Point3D, Face, Polyhedron


def build_revolution(profile, axis, n):
    rotate = {"X": m3d.Matrix4.rotation_x,
              "Y": m3d.Matrix4.rotation_y,
              "Z": m3d.Matrix4.rotation_z}[axis]
    m = len(profile)

    vertices = []
    for j in range(n):
        M = rotate(2 * math.pi * j / n)
        for p in profile:
            vertices.append(p.transformed(M))

    faces = []
    for j in range(n):
        k = (j + 1) % n             
        for i in range(m - 1):
            faces.append(Face([j * m + i, j * m + i + 1,
                               k * m + i + 1, k * m + i]))

    return Polyhedron(f"Фигура вращения (O{axis}, n={n})", vertices, faces)


PRESETS = {
    "Ваза": [(0, -1.5), (0.7, -1.5), (1, -1), (0.9, -0.3),
             (0.5, 0.4), (0.45, 0.9), (0.8, 1.5)],
    "Конус": [(0, -1), (1, -1), (0, 1)],
    "Сфера": [(math.sin(math.pi * i / 12), -math.cos(math.pi * i / 12))
              for i in range(13)],
    "Тор": [(1.2 + 0.5 * math.cos(math.pi * i / 6), 0.5 * math.sin(math.pi * i / 6))
            for i in range(13)],
}


class RevolutionPanel:
    def __init__(self, app, parent):
        self.app = app
        tk.Label(parent, text="Лаб. 7 · Пункт 2 — Фигура вращения",
                 font=("Arial", 11, "bold"), bg="#f4f4f4").pack(pady=(12, 2))
        tk.Button(parent, text="Построить фигуру вращения…",
                  command=self.open_dialog, width=32).pack(padx=8, pady=2)

    def open_dialog(self):
        w = tk.Toplevel(self.app.root)
        w.title("Фигура вращения")

        tk.Label(w, text="Образующая: по точке на строку «x y» или «x y z»").pack(padx=8, pady=4)
        self.text = tk.Text(w, width=30, height=12)
        self.text.pack(padx=8)
        self.set_preset("Ваза")

        row = tk.Frame(w)
        row.pack(pady=4)
        for name in PRESETS:
            tk.Button(row, text=name, command=lambda n=name: self.set_preset(n)
                      ).pack(side=tk.LEFT, padx=2)

        row = tk.Frame(w)
        row.pack(pady=4)
        tk.Label(row, text="Ось:").pack(side=tk.LEFT)
        self.axis = ttk.Combobox(row, values=["X", "Y", "Z"], state="readonly", width=4)
        self.axis.set("Y")
        self.axis.pack(side=tk.LEFT, padx=4)
        tk.Label(row, text="Разбиений:").pack(side=tk.LEFT)
        self.n = tk.Entry(row, width=6)
        self.n.insert(0, "24")
        self.n.pack(side=tk.LEFT, padx=4)

        tk.Button(w, text="Построить", width=20, command=self.build).pack(pady=8)

    def set_preset(self, name):
        self.text.delete("1.0", "end")
        for x, y in PRESETS[name]:
            self.text.insert("end", f"{x:.3f} {y:.3f}\n")

    def build(self):
        try:
            profile = []
            for line in self.text.get("1.0", "end").splitlines():
                nums = [float(t) for t in line.replace(",", " ").split()]
                if nums:
                    if len(nums) == 2:
                        nums.append(0.0)       # z = 0
                    profile.append(Point3D(*nums[:3]))
            n = int(self.n.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Нужны числа (дробные — через точку).")
            return
        if len(profile) < 2 or n < 3:
            messagebox.showerror("Ошибка", "Нужно минимум 2 точки и 3 разбиения.")
            return

        axis = self.axis.get()
        model = build_revolution(profile, axis, n)
        app = self.app
        app.base_poly = model
        app.poly = model.copy()
        app.base_radius = max(model.radius(), 1e-6)
        app.combo.set(model.name)
        app.log(f"Лаб.7 п.2: фигура вращения вокруг O{axis}, n={n} "
                f"(шаг {360 / n:.1f}°): вершин={len(model.vertices)}, "
                f"граней={len(model.faces)}")
        app._render()