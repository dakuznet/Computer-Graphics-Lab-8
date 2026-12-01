import math
import os
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox, ttk, simpledialog, filedialog

import numpy as np

import matrices3d as m3d
import polyhedra as ph
import projection as prj
import rotations
import obj_io
import revolution
import surface
import camera

PALETTE = [(190, 190, 210), (210, 120, 120), (120, 180, 130),
           (130, 150, 210), (215, 180, 110)]

class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Лаб. 8")
        root.geometry("1150x720")

        self.base_poly = None
        self.poly = None
        self.base_radius = 1.0
        self.proj_mode = tk.StringVar(value=prj.AXONOMETRIC)
        self.persp_distance = 8.0
        self.second_poly = None
        self.extra_objects = []
        self.zbuf_var = tk.BooleanVar(value=False)

        self._build_ui()
        self._load_polyhedron(self.combo.get())

    # ──────────────────────────── UI ────────────────────────────
    def _build_ui(self):
        # Левая панель с прокруткой: кнопки всех пунктов не влезают по высоте
        holder = tk.Frame(self.root, bg="#f4f4f4")
        holder.pack(side=tk.LEFT, fill=tk.Y)
        side = tk.Canvas(holder, width=310, bg="#f4f4f4", highlightthickness=0)
        scroll = tk.Scrollbar(holder, orient="vertical", command=side.yview)
        side.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        side.pack(side=tk.LEFT, fill=tk.Y)

        left = tk.Frame(side, bg="#f4f4f4")
        side.create_window((0, 0), window=left, anchor="nw", width=310)
        left.bind("<Configure>",
                  lambda e: side.configure(scrollregion=side.bbox("all")))

        def _wheel(e):
            if e.num == 4 or e.delta > 0:
                side.yview_scroll(-1, "units")
            elif e.num == 5 or e.delta < 0:
                side.yview_scroll(1, "units")

        def _bind_wheel(_e):
            side.bind_all("<MouseWheel>", _wheel)      # Windows / macOS
            side.bind_all("<Button-4>", _wheel)        # Linux
            side.bind_all("<Button-5>", _wheel)

        def _unbind_wheel(_e):
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                side.unbind_all(ev)

        holder.bind("<Enter>", _bind_wheel)
        holder.bind("<Leave>", _unbind_wheel)

        def section(title):
            tk.Label(left, text=title, font=("Arial", 11, "bold"),
                     bg="#f4f4f4").pack(pady=(12, 2))

        def btn(text, cmd):
            tk.Button(left, text=text, command=cmd, width=32).pack(padx=8, pady=2)

        # ── Пункт 1: выбор многогранника ──
        section("Лаб. 6–7 · Пункт 1 — Модель")
        self.combo = ttk.Combobox(left, values=list(ph.REGISTRY),
                                  state="readonly", width=30)
        self.combo.set("Гексаэдр (куб)")
        self.combo.pack(padx=8, pady=2)
        self.combo.bind("<<ComboboxSelected>>",
                        lambda e: self._load_polyhedron(self.combo.get()))
        btn("Сброс к исходному", self._reset)
        btn("Загрузить OBJ…", self._load_obj)
        btn("Сохранить OBJ…", self._save_obj)

        # ── Пункт 2: аффинные преобразования матрицами ──
        section("Лаб. 6 · Пункт 2 — Преобразования")
        btn("Смещение (dx, dy, dz)", self._tr_translate)
        btn("Поворот вокруг оси (угол)", self._tr_rotate)
        btn("Масштаб (sx, sy, sz)", self._tr_scale)

        # ── Переключение проекций ──
        section("Проекции")
        for m in prj.MODES:
            tk.Radiobutton(left, text=m, variable=self.proj_mode, value=m,
                           bg="#f4f4f4", anchor="w",
                           command=lambda m=m: self._set_projection(m)
                           ).pack(fill=tk.X, padx=14)
            
        section("Лаб. 8 · Пункт 1 — Нелицевые грани")
        self.culling_var = tk.BooleanVar(value=False)  # По умолчанию выключено
        tk.Checkbutton(left, text="Отсекать нелицевые грани", 
                       variable=self.culling_var, bg="#f4f4f4", anchor="w",
                       command=self._render).pack(fill=tk.X, padx=14)

        section("Лаб. 8 · Пункт 2 — Z-буфер")
        tk.Checkbutton(left, text="Использовать Z-буфер", 
                       variable=self.zbuf_var, bg="#f4f4f4", anchor="w",
                       command=self._render).pack(fill=tk.X, padx=14)
        btn("Добавить 2-й куб (перекрытие)", self._add_overlap_cube)
        
        # ── Пункт 3: Отражения ──
        section("Лаб. 6 · Пункт 3 — Отражения")
        btn("Отражение отн. XY (Z -> -Z)",
            lambda: self._apply_matrix(m3d.Matrix4.reflection_xy(),
                                       "п.3: отражение отн. XY"))
        btn("Отражение отн. XZ (Y -> -Y)",
            lambda: self._apply_matrix(m3d.Matrix4.reflection_xz(),
                                       "п.3: отражение отн. XZ"))
        btn("Отражение отн. YZ (X -> -X)",
            lambda: self._apply_matrix(m3d.Matrix4.reflection_yz(),
                                       "п.3: отражение отн. YZ"))

        # ── Пункт 4: Масштабирование относительно центра ──
        section("Лаб. 6 · Пункт 4 — Масштаб отн. центра")
        btn("Масштаб отн. центра (sx, sy, sz)", self._tr_scale_center)

        self.rotation_panel = rotations.RotationPanel(self, left)
        self.revolution_panel = revolution.RevolutionPanel(self, left)
        self.surface_panel = surface.SurfacePanel(self, left)
        self.camera_panel = camera.CameraPanel(self, left)   # Лаб. 8 · Пункт 3

        # ── Журнал ──
        section("Журнал")
        self.log_box = tk.Text(left, height=10, state="disabled",
                               wrap="word", font=("Consolas", 9))
        self.log_box.pack(fill="both", expand=True, padx=8, pady=4)

        # ── Строка статуса (пакуем до холста, иначе холст не растягивается) ──
        self.status = tk.StringVar(value="Готово.")
        tk.Label(self.root, textvariable=self.status, anchor="w",
                 bg="#e0e0e0", font=("Arial", 10)).pack(side=tk.BOTTOM, fill="x")

        # ── Холст ──
        self.canvas = tk.Canvas(self.root, bg="white",
                                highlightthickness=1, highlightbackground="#aaa")
        self.canvas.pack(side=tk.RIGHT, fill="both", expand=True)
        self.canvas.bind("<Configure>", self._render)

    # ──────────────────────────── Журнал ────────────────────────────
    def log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    # ─────────────── ТОЧКА ИНТЕГРАЦИИ ПРЕОБРАЗОВАНИЙ ───────────────
    def _apply_matrix(self, M: np.ndarray, msg: str) -> None:
        """Применить матрицу к модели, залогировать параметры и матрицу, перерисовать."""
        self.poly.transform(M)
        self.log(f"{msg}\n     M =\n     {m3d.fmt(M)}")
        self.status.set(msg)
        self._render()
    
    def _load_obj(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Загрузить модель OBJ",
            filetypes=[("Wavefront OBJ", "*.obj"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            model = obj_io.load_obj(path)
        except (obj_io.ObjError, OSError) as e:
            messagebox.showerror("Ошибка загрузки", str(e))
            return

        self.base_poly = model                 # оригинал для «Сброса»
        self.poly = model.copy()               # рабочая копия
        self.base_radius = max(model.radius(), 1e-6)
        self.combo.set(f"OBJ: {model.name}")

        self.log(f"п.1: загружен '{os.path.basename(path)}': "
                 f"вершин={len(model.vertices)}, граней={len(model.faces)}")
        self.status.set(f"Модель из файла: {model.name}")
        self._render()

    def _save_obj(self):
        if self.poly is None:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Сохранить модель OBJ",
            defaultextension=".obj",
            initialfile=f"{self.poly.name}.obj",
            filetypes=[("Wavefront OBJ", "*.obj")])
        if not path:
            return
        try:
            obj_io.save_obj(path, self.poly)   # сохраняем ТЕКУЩЕЕ состояние
        except OSError as e:
            messagebox.showerror("Ошибка сохранения", str(e))
            return
        self.log(f"п.1: сохранено '{os.path.basename(path)}' "
                 f"(v={len(self.poly.vertices)}, f={len(self.poly.faces)})")

    # ──────────────────────────── Пункт 1 ────────────────────────────
    def _load_polyhedron(self, name: str):
        self.base_poly = ph.REGISTRY[name]()
        self.poly = self.base_poly.copy()
        self.base_radius = self.base_poly.radius()
        self.log(f"п.1: загружен '{name}': вершин={len(self.poly.vertices)}, "
                 f"граней={len(self.poly.faces)}")
        self._render()

    def _reset(self):
        if self.base_poly is None:
            return
        self.poly = self.base_poly.copy()
        self.log("Модель сброшена к исходной.")
        self._render()

    def _add_overlap_cube(self):
        """Добавляет еще один трансформированный куб для демонстрации перекрытий"""
        from polyhedra import hexahedron
        import random
        
        poly = hexahedron()
        
        # Используем СЛУЧАЙНЫЕ значения, которые ты объявил, но забыл применить
        dx = random.uniform(-1.5, 1.5)
        dy = random.uniform(-1.0, 1.0)
        dz = random.uniform(-1.0, 1.0)
        angle = random.uniform(0, 360)
        
        M_shift = m3d.Matrix4.translation(dx, dy, dz)
        M_rot = m3d.Matrix4.rotation_y(math.radians(angle))
        M_final = M_shift @ M_rot
        
        new_poly = poly.copy()
        new_poly.transform(M_final)
        new_poly.name = f"Overlap Cube #{len(self.extra_objects) + 1}"
        
        self.extra_objects.append(new_poly)
        self.log(f"Добавлен куб #{len(self.extra_objects)} (pos: {dx:.1f}, {dy:.1f}, {dz:.1f})")
        self._render()

    def _rasterize_triangle_zbuf(self, v1, v2, v3, color, z_buffer, color_buffer, w, h):
        min_x = max(0, min(v1[0], v2[0], v3[0]))
        max_x = min(w - 1, max(v1[0], v2[0], v3[0]))
        min_y = max(0, min(v1[1], v2[1], v3[1]))
        max_y = min(h - 1, max(v1[1], v2[1], v3[1]))
        
        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                w1, w2, w3 = self._barycentric_coords(x, y, v1, v2, v3)
                if w1 >= 0 and w2 >= 0 and w3 >= 0:
                    z = w1*v1[2] + w2*v2[2] + w3*v3[2]
                    if z < z_buffer[y, x]:
                        z_buffer[y, x] = z
                        color_buffer[y, x] = color

    def _barycentric_coords(self, x, y, v1, v2, v3):
        denom = (v2[1]-v3[1])*(v1[0]-v3[0]) + (v3[0]-v2[0])*(v1[1]-v3[1])
        if abs(denom) < 1e-6: return -1, -1, -1
        w1 = ((v2[1]-v3[1])*(x-v3[0]) + (v3[0]-v2[0])*(y-v3[1])) / denom
        w2 = ((v3[1]-v1[1])*(x-v3[0]) + (v1[0]-v3[0])*(y-v3[1])) / denom
        return w1, w2, 1.0 - w1 - w2

    # ──────────────────────────── Пункт 2 ────────────────────────────
    def _tr_translate(self):
        vals = []
        for name in ("dx", "dy", "dz"):
            v = simpledialog.askfloat("Смещение", f"{name}:",
                                      parent=self.root, initialvalue=0.0)
            if v is None:
                return
            vals.append(v)
        M = m3d.Matrix4.translation(*vals)
        self._apply_matrix(M, f"п.2: смещение ({vals[0]}, {vals[1]}, {vals[2]})")

    def _tr_rotate(self):
        axis = simpledialog.askstring("Поворот", "Ось (X, Y или Z):",
                                      parent=self.root, initialvalue="Y")
        if axis is None:
            return
        axis = axis.strip().lower()
        if axis not in ("x", "y", "z"):
            messagebox.showerror("Ошибка", "Ось должна быть X, Y или Z.")
            return
        deg = simpledialog.askfloat("Поворот", "Угол (градусы):",
                                    parent=self.root, initialvalue=30.0)
        if deg is None:
            return
        rot = {"x": m3d.Matrix4.rotation_x,
               "y": m3d.Matrix4.rotation_y,
               "z": m3d.Matrix4.rotation_z}[axis]
        M = rot(math.radians(deg))
        self._apply_matrix(M, f"п.2: поворот вокруг O{axis.upper()} на {deg}°")

    def _tr_scale(self):
        vals = []
        for name in ("sx", "sy", "sz"):
            v = simpledialog.askfloat("Масштаб", f"{name}:",
                                      parent=self.root, initialvalue=1.5)
            if v is None:
                return
            vals.append(v)
        M = m3d.Matrix4.scaling(*vals)
        self._apply_matrix(M, f"п.2: масштаб ({vals[0]}, {vals[1]}, {vals[2]})")

    def _tr_scale_center(self):
        vals = []
        for name in ("sx", "sy", "sz"):
            v = simpledialog.askfloat("Масштаб отн. центра", f"{name}:",
                                      parent=self.root, initialvalue=1.5)
            if v is None:
                return
            vals.append(v)
        
        # 1. Создаем базовую матрицу масштаба
        M_scale = m3d.Matrix4.scaling(*vals)
        
        # 2. Получаем центр текущего многогранника
        center = self.poly.center()
        
        # 3. Используем хелпер around_center: T(c) * M * T(-c)
        M_final = m3d.Matrix4.around_center(M_scale, center)
        
        self._apply_matrix(M_final, f"п.4: масштаб отн. центра ({vals[0]}, {vals[1]}, {vals[2]})")
        
    # ──────────────────────────── Проекции ────────────────────────────
    def _set_projection(self, mode: str):
        self.proj_mode.set(mode)
        self.log(f"Проекция переключена: {mode}")
        self._render()

    # ──────────────────────────── Рендер ────────────────────────────
    def _render(self, _event=None):
        self.canvas.delete("all")
        if self.poly is None: return

        cw = max(self.canvas.winfo_width(), 100)
        ch = max(self.canvas.winfo_height(), 100)
        cx, cy = cw / 2, ch / 2
        
        # 1. Формируем список объектов ДО расчета масштаба
        objects = [self.poly] + self.extra_objects
        if hasattr(self, 'second_poly') and self.second_poly:
            objects.append(self.second_poly)

        # Лаб. 8 · Пункт 3: вид с камеры рисует свой модуль
        if self.camera_panel.active():
            self.camera_panel.render(objects)
            return

        # 2. Адаптивный расчет масштаба (чтобы октаэдр не вылезал)
        mode = self.proj_mode.get()
        all_proj = []
        for poly in objects:
            for p in poly.vertices:
                proj = prj.project(p, mode, self.persp_distance)
                all_proj.append((proj[0], proj[1]))
        
        if all_proj:
            xs = [p[0] for p in all_proj]
            ys = [p[1] for p in all_proj]
            width = max(xs) - min(xs)
            height = max(ys) - min(ys)
            max_dim = max(width, height, 1e-6)
            scale = min(cw, ch) / (1.8 * max_dim)
        else:
            scale = min(cw, ch) / (3.2 * max(self.base_radius, 1e-6))

        vm = prj.view_matrix()
        view_dir = np.array([-vm[2][0], -vm[2][1], -vm[2][2]]) 

        # === РЕЖИМ Z-БУФЕРА (Лаб. 8 Пункт 2) ===
        if self.zbuf_var.get():
            from PIL import Image, ImageTk
            
            z_buffer = np.full((ch, cw), np.inf, dtype=np.float32)   # ближе побеждает
            color_buffer = np.full((ch, cw, 3), 255, dtype=np.uint8)

            light = np.array([0.35, 0.35, 0.87])
            light = light / np.linalg.norm(light)

            for oi, poly in enumerate(objects):
                base = np.array(PALETTE[oi % len(PALETTE)], dtype=np.float32)
                for face in poly.faces:
                    if self.culling_var.get():
                        if poly.is_back_face(face, view_dir):
                            continue

                    # затенение: яркость по нормали грани
                    n = poly.outward_normal(face)
                    lam = abs(float(n @ light))
                    color = np.clip(base * (0.45 + 0.55 * lam), 0, 255).astype(np.uint8)

                    pts = face.points(poly.vertices)
                    screen_pts = []
                    for p in pts:
                        proj = prj.project(p, mode, self.persp_distance)
                        screen_pts.append((int(round(cx + proj[0] * scale)),
                                           int(round(cy + proj[1] * scale)),
                                           proj[2]))

                    for i in range(1, len(screen_pts) - 1):
                        self._rasterize_triangle_zbuf(
                            screen_pts[0], screen_pts[i], screen_pts[i + 1],
                            color, z_buffer, color_buffer, cw, ch)

            img = Image.fromarray(color_buffer, 'RGB')
            photo = ImageTk.PhotoImage(img)
            self.canvas.create_image(0, 0, anchor="nw", image=photo)
            self.canvas.image = photo
            return

        # === СТАРЫЙ РЕЖИМ (Алгоритм художника) ===
        faces = []
        for poly in objects:
            for face in poly.faces:
                if self.culling_var.get():
                    if poly.is_back_face(face, view_dir): continue
                
                pts = face.points(poly.vertices)
                proj = [prj.project(p, mode, self.persp_distance) for p in pts]
                depth = sum(q[2] for q in proj) / len(proj)
                screen = [(cx + q[0] * scale, cy + q[1] * scale) for q in proj]
                faces.append((depth, screen))

        faces.sort(key=lambda f: -f[0])
        depths = [f[0] for f in faces]
        dmin, dmax = min(depths), max(depths)
        span = (dmax - dmin) or 1.0
        
        for depth, screen in faces:
            t = (depth - dmin) / span
            coords = [c for pt in screen for c in pt]
            self.canvas.create_polygon(coords, fill=self._shade(t),
                                       outline="#222", width=1.5)

    @staticmethod
    def _shade(t: float) -> str:
        """Тонирование по глубине: ближние грани светлее."""
        near = np.array([210, 235, 255])
        far = np.array([70, 110, 170])
        c = (near * (1 - t) + far * t).astype(int)
        return "#%02x%02x%02x" % (c[0], c[1], c[2])


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()