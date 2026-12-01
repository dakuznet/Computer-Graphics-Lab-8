# Лаб. 8, пункт 3 — Камера
# Камера задаётся положением, направлением обзора и матрицей проекции.
# Камера летает по кругу вокруг объекта, сам объект не двигается.

import math
import tkinter as tk

import numpy as np


class Camera:
    def __init__(self):
        self.target = np.array([0.0, 0.0, 0.0])  # куда смотрим (центр объекта)
        self.angle = 30.0       # угол поворота камеры вокруг оси Y (градусы)
        self.height = 2.0       # высота камеры
        self.distance = 5.0     # расстояние до объекта
        self.fov = 60.0         # угол обзора
        self.near = 0.1
        self.far = 100.0

    def position(self):
        a = math.radians(self.angle)
        x = self.target[0] + self.distance * math.sin(a)
        y = self.target[1] + self.height
        z = self.target[2] + self.distance * math.cos(a)
        return np.array([x, y, z])

    def direction(self):
        d = self.target - self.position()
        return d / np.linalg.norm(d)

    def view_matrix(self):
        # переводим мировые координаты в систему координат камеры
        eye = self.position()
        f = self.direction()                      # вперёд
        r = np.cross(f, [0, 1, 0])                # вправо
        r = r / np.linalg.norm(r)
        u = np.cross(r, f)                        # вверх
        return np.array([
            [r[0], r[1], r[2], -np.dot(r, eye)],
            [u[0], u[1], u[2], -np.dot(u, eye)],
            [-f[0], -f[1], -f[2], np.dot(f, eye)],
            [0, 0, 0, 1],
        ])

    def projection_matrix(self, aspect):
        # перспективная проекция
        t = 1 / math.tan(math.radians(self.fov) / 2)
        n, f = self.near, self.far
        return np.array([
            [t / aspect, 0, 0, 0],
            [0, t, 0, 0],
            [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)],
            [0, 0, -1, 0],
        ])


def draw_from_camera(canvas, objects, cam):
    canvas.delete("all")
    w = canvas.winfo_width()
    h = canvas.winfo_height()

    M = cam.projection_matrix(w / h) @ cam.view_matrix()

    faces = []
    for poly in objects:
        for face in poly.faces:
            screen = []
            depth = 0
            ok = True
            for p in face.points(poly.vertices):
                v = M @ p.as_vector()
                if v[3] <= cam.near:      # точка за камерой — грань не рисуем
                    ok = False
                    break
                x = v[0] / v[3]
                y = v[1] / v[3]
                # из [-1, 1] в координаты холста
                screen.append(((x + 1) * w / 2, (1 - y) * h / 2))
                depth += v[3]
            if ok:
                faces.append((depth / len(screen), screen))

    # алгоритм художника: сначала рисуем дальние грани
    faces.sort(key=lambda f: -f[0])
    for depth, screen in faces:
        coords = [c for pt in screen for c in pt]
        canvas.create_polygon(coords, fill="#a8c8f0", outline="black")


class CameraPanel:
    def __init__(self, app, parent):
        self.app = app
        self.cam = Camera()
        self.anim = None

        tk.Label(parent, text="Лаб. 8 · Пункт 3 — Камера",
                 font=("Arial", 11, "bold"), bg="#f4f4f4").pack(pady=(12, 2))

        self.enabled = tk.BooleanVar(value=False)
        tk.Checkbutton(parent, text="Вид с камеры", variable=self.enabled,
                       bg="#f4f4f4", command=self.toggle).pack(anchor="w", padx=14)

        row = tk.Frame(parent, bg="#f4f4f4")
        row.pack(pady=2)
        tk.Button(row, text="◀", width=3, command=lambda: self.move(-10, 0)).pack(side=tk.LEFT)
        tk.Button(row, text="▶", width=3, command=lambda: self.move(10, 0)).pack(side=tk.LEFT)
        tk.Button(row, text="▲", width=3, command=lambda: self.move(0, 0.5)).pack(side=tk.LEFT)
        tk.Button(row, text="▼", width=3, command=lambda: self.move(0, -0.5)).pack(side=tk.LEFT)
        tk.Button(row, text="+", width=3, command=lambda: self.zoom(-0.5)).pack(side=tk.LEFT)
        tk.Button(row, text="-", width=3, command=lambda: self.zoom(0.5)).pack(side=tk.LEFT)

        self.anim_btn = tk.Button(parent, text="Вращать камеру", width=32,
                                  command=self.toggle_anim)
        self.anim_btn.pack(padx=8, pady=2)

    def active(self):
        return self.enabled.get()

    def render(self, objects):
        # камера смотрит на центр основного объекта, но рисует всю сцену
        c = self.app.poly.center()
        self.cam.target = np.array([c.x, c.y, c.z])
        draw_from_camera(self.app.canvas, objects, self.cam)
        p = self.cam.position()
        self.app.status.set(f"Камера: ({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f}), "
                            f"угол {self.cam.angle:.0f}°")

    def toggle(self):
        if self.enabled.get():
            self.cam.distance = 3 * self.app.poly.radius()
            self.app.log("Лаб.8 п.3: вид с камеры включён")
        else:
            self.stop_anim()
            self.app.status.set("Готово.")
        self.app._render()

    def move(self, d_angle, d_height):
        self.cam.angle += d_angle
        self.cam.height += d_height
        self.app._render()

    def zoom(self, d):
        if self.cam.distance + d > 0.5:
            self.cam.distance += d
        self.app._render()

    def toggle_anim(self):
        if self.anim is None:
            if not self.enabled.get():
                self.enabled.set(True)
                self.toggle()
            self.anim_btn.config(text="Остановить")
            self.step()
        else:
            self.stop_anim()

    def step(self):
        self.cam.angle += 2
        self.app._render()
        self.anim = self.app.root.after(30, self.step)

    def stop_anim(self):
        if self.anim is not None:
            self.app.root.after_cancel(self.anim)
            self.anim = None
        self.anim_btn.config(text="Вращать камеру")