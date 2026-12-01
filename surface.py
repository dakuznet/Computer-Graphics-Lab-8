# surface.py
import math
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from geom3d import Point3D, Face, Polyhedron


def _safe_eval(expr: str, x: float, y: float) -> float:
    safe_dict = {
        "x": x, "y": y,
        "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "sqrt": math.sqrt, "exp": math.exp, "log": math.log,
        "pi": math.pi, "e": math.e,
        "abs": abs, "pow": pow
    }
    try:
        return float(eval(expr, {"__builtins__": {}}, safe_dict))
    except Exception as e:
        raise ValueError(f"Ошибка вычисления f({x:.2f}, {y:.2f}): {e}")


def build_surface(func_str: str, x0: float, x1: float, 
                  y0: float, y1: float, n: int) -> Polyhedron:
    if n < 2:
        raise ValueError("Количество разбиений должно быть >= 2")
    
    vertices = []
    faces = []
    
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        for j in range(n + 1):
            y = y0 + (y1 - y0) * j / n
            try:
                z = _safe_eval(func_str, x, y)
            except ValueError as e:
                raise ValueError(f"Не удалось построить поверхность: {e}")
            vertices.append(Point3D(x, y, z))
    
    for i in range(n):
        for j in range(n):
            idx_tl = i * (n + 1) + j          
            idx_tr = i * (n + 1) + (j + 1)    
            idx_bl = (i + 1) * (n + 1) + j   
            idx_br = (i + 1) * (n + 1) + (j + 1) 
            
            faces.append(Face([idx_tl, idx_tr, idx_br]))
            faces.append(Face([idx_tl, idx_br, idx_bl]))
    
    name = f"Поверхность: z={func_str}"
    return Polyhedron(name, vertices, faces)


class SurfacePanel:
    
    PRESETS = {
        "Параболоид": "x**2 + y**2",
        "Гиперболический параболоид": "x**2 - y**2",
        "Волна": "sin(x) * cos(y)",
        "Седло": "x * y",
        "Конус": "sqrt(x**2 + y**2)",
    }
    
    def __init__(self, app, parent):
        self.app = app
        
        tk.Label(parent, text="Лаб. 7 · Пункт 3 — График z=f(x,y)",
                 font=("Arial", 11, "bold"), bg="#f4f4f4").pack(pady=(12, 2))
        
        func_frame = tk.Frame(parent, bg="#f4f4f4")
        func_frame.pack(fill=tk.X, padx=8, pady=2)
        tk.Label(func_frame, text="f(x,y)=", bg="#f4f4f4").pack(side=tk.LEFT)
        self.func_entry = tk.Entry(func_frame, width=24)
        self.func_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.func_entry.insert(0, "sin(x)*cos(y)")
        
        preset_frame = tk.Frame(parent, bg="#f4f4f4")
        preset_frame.pack(pady=2)
        for name in self.PRESETS:
            tk.Button(preset_frame, text=name, width=10,
                      command=lambda n=name: self._set_preset(n)
                      ).pack(side=tk.LEFT, padx=1, pady=1)
        
        range_frame = tk.Frame(parent, bg="#f4f4f4")
        range_frame.pack(pady=4)
        
        tk.Label(range_frame, text="X:[", bg="#f4f4f4").pack(side=tk.LEFT)
        self.x0_ent = tk.Entry(range_frame, width=5); self.x0_ent.insert(0, "-3"); self.x0_ent.pack(side=tk.LEFT)
        tk.Label(range_frame, text=",", bg="#f4f4f4").pack(side=tk.LEFT)
        self.x1_ent = tk.Entry(range_frame, width=5); self.x1_ent.insert(0, "3"); self.x1_ent.pack(side=tk.LEFT)
        tk.Label(range_frame, text="] Y:[", bg="#f4f4f4").pack(side=tk.LEFT)
        self.y0_ent = tk.Entry(range_frame, width=5); self.y0_ent.insert(0, "-3"); self.y0_ent.pack(side=tk.LEFT)
        tk.Label(range_frame, text=",", bg="#f4f4f4").pack(side=tk.LEFT)
        self.y1_ent = tk.Entry(range_frame, width=5); self.y1_ent.insert(0, "3"); self.y1_ent.pack(side=tk.LEFT)
        tk.Label(range_frame, text="] N=", bg="#f4f4f4").pack(side=tk.LEFT)
        self.n_ent = tk.Entry(range_frame, width=4); self.n_ent.insert(0, "20"); self.n_ent.pack(side=tk.LEFT)
        
        tk.Button(parent, text="Построить поверхность", width=32,
                  command=self._build).pack(padx=8, pady=4)
    
    def _set_preset(self, name: str):
        self.func_entry.delete(0, tk.END)
        self.func_entry.insert(0, self.PRESETS[name])
    
    def _build(self):
        try:
            func_str = self.func_entry.get().strip()
            x0, x1 = float(self.x0_ent.get()), float(self.x1_ent.get())
            y0, y1 = float(self.y0_ent.get()), float(self.y1_ent.get())
            n = int(self.n_ent.get())
            
            if x0 >= x1 or y0 >= y1:
                messagebox.showerror("Ошибка", "Начало диапазона должно быть меньше конца.")
                return
            if n < 2 or n > 100:
                messagebox.showerror("Ошибка", "N должно быть от 2 до 100.")
                return
                
            model = build_surface(func_str, x0, x1, y0, y1, n)
            
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        
        app = self.app
        app.base_poly = model
        app.poly = model.copy()
        app.base_radius = max(model.radius(), 1e-6)
        app.combo.set(model.name)
        app.log(f"Лаб.7 п.3: построена поверхность z={func_str} "
                f"на [{x0},{x1}]x[{y0},{y1}], N={n}: "
                f"вершин={len(model.vertices)}, граней={len(model.faces)}")
        app._render()