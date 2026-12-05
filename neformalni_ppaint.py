import tkinter as tk
from tkinter import ttk, colorchooser, filedialog, messagebox, simpledialog
from PIL import Image, ImageDraw, ImageTk, ImageOps


class Layer:
    def __init__(self, name, width, height, bg=(0, 0, 0, 0)):
        self.name = name
        self.visible = True
        self.image = Image.new("RGBA", (width, height), bg)


class NeformalniPpaint:
    def __init__(self, root):
        self.root = root
        self.root.title("Neformalni Ppaint v1.0")
        self.root.geometry("1220x780")
        self.root.configure(bg="#141419")

        self.bg_dark = "#141419"
        self.bg_panel = "#1e1e26"
        self.bg_btn = "#2a2a36"
        self.bg_active = "#6c5ce7"
        self.fg_text = "#f1f2f6"
        self.fg_muted = "#a4b0be"

        self.canvas_w = 640
        self.canvas_h = 480
        self.zoom = 1.0
        self.grid_enabled = tk.BooleanVar(value=False)
        self.pixel_mode = tk.BooleanVar(value=False)
        self.mirror_x = tk.BooleanVar(value=False)
        self.mirror_y = tk.BooleanVar(value=False)

        self.current_tool = "brush"
        self.primary_color = "#ff4757"
        self.secondary_color = "#ffffff"
        self.brush_size = tk.IntVar(value=6)

        self.layers = []
        self.active_layer_idx = 0
        self.history = []
        self.redo_stack = []
        self.max_history = 25

        self.last_x = None
        self.last_y = None
        self.start_x = None
        self.start_y = None
        self.preview_image = None
        self.tk_canvas_img = None

        self._setup_styles()
        self._build_ui()
        self._init_new_project(640, 480, fill_white=True)
        self._bind_shortcuts()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=self.bg_panel)
        style.configure("TLabel", background=self.bg_panel, foreground=self.fg_text, font=("Segoe UI", 9))
        style.configure("Header.TLabel", background=self.bg_panel, foreground="#a29bfe", font=("Segoe UI", 10, "bold"))
        style.configure("TCheckbutton", background=self.bg_panel, foreground=self.fg_text, font=("Segoe UI", 9))
        style.map("TCheckbutton", background=[("active", self.bg_panel)])

    def _build_ui(self):
        menubar = tk.Menu(self.root, bg=self.bg_panel, fg=self.fg_text, activebackground=self.bg_active)

        file_menu = tk.Menu(menubar, tearoff=0, bg=self.bg_panel, fg=self.fg_text)
        file_menu.add_command(label="Новый холст...", command=self.dialog_new_canvas)
        file_menu.add_command(label="Новый Pixel Art (32x32)", command=lambda: self._init_new_project(32, 32, False, zoom=16.0, pixel=True))
        file_menu.add_command(label="Новый Pixel Art (64x64)", command=lambda: self._init_new_project(64, 64, False, zoom=9.0, pixel=True))
        file_menu.add_separator()
        file_menu.add_command(label="Открыть изображение...", command=self.open_image)
        file_menu.add_command(label="Сохранить как PNG / JPG / ICO...", command=self.save_image)
        file_menu.add_command(label="Экспорт слоёв в анимацию GIF...", command=self.export_gif)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.quit)
        menubar.add_cascade(label="Файл", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0, bg=self.bg_panel, fg=self.fg_text)
        edit_menu.add_command(label="Отменить (Ctrl+Z)", command=self.undo)
        edit_menu.add_command(label="Повторить (Ctrl+Y)", command=self.redo)
        edit_menu.add_separator()
        edit_menu.add_command(label="Очистить текущий слой", command=self.clear_active_layer)
        edit_menu.add_command(label="Отразить слой по горизонтали", command=self.flip_horizontal)
        edit_menu.add_command(label="Повернуть слой на 90°", command=self.rotate_90)
        menubar.add_cascade(label="Правка", menu=edit_menu)

        self.root.config(menu=menubar)

        main_frame = tk.Frame(self.root, bg=self.bg_dark)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Левая панель
        left_panel = tk.Frame(main_frame, bg=self.bg_panel, width=185, padx=8, pady=8)
        left_panel.pack(side=tk.LEFT, fill=tk.Y)
        left_panel.pack_propagate(False)

        ttk.Label(left_panel, text="ИНСТРУМЕНТЫ", style="Header.TLabel").pack(anchor="w", pady=(0, 6))

        tools = [
            ("🖌 Кисть", "brush"),
            ("🧽 Ластик", "eraser"),
            ("🪣 Заливка", "fill"),
            ("💉 Пипетка", "picker"),
            ("📏 Линия", "line"),
            ("⬜ Прямоугольник", "rect"),
            ("⭕ Круг / Овал", "oval"),
            ("🔤 Текст", "text"),
        ]

        self.tool_buttons = {}
        for label, tool_id in tools:
            btn = tk.Button(
                left_panel,
                text=label,
                anchor="w",
                padx=10,
                pady=5,
                bg=self.bg_btn,
                fg=self.fg_text,
                relief=tk.FLAT,
                font=("Segoe UI", 9, "bold"),
                activebackground=self.bg_active,
                activeforeground="#ffffff",
                command=lambda t=tool_id: self.select_tool(t),
            )
            btn.pack(fill=tk.X, pady=2)
            self.tool_buttons[tool_id] = btn

        ttk.Separator(left_panel, orient="horizontal").pack(fill=tk.X, pady=10)
        ttk.Label(left_panel, text="РАЗМЕР КИСТИ", style="Header.TLabel").pack(anchor="w")

        size_scale = tk.Scale(
            left_panel,
            from_=1,
            to=60,
            orient=tk.HORIZONTAL,
            variable=self.brush_size,
            bg=self.bg_panel,
            fg=self.fg_text,
            highlightthickness=0,
            troughcolor=self.bg_btn,
            activebackground=self.bg_active,
        )
        size_scale.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(left_panel, text="РЕЖИМЫ И СЕТКА", style="Header.TLabel").pack(anchor="w", pady=(4, 4))
        ttk.Checkbutton(left_panel, text="Pixel Art (1px без сглаж.)", variable=self.pixel_mode, command=self._on_pixel_toggle).pack(anchor="w", pady=2)
        ttk.Checkbutton(left_panel, text="Показать сетку", variable=self.grid_enabled, command=self.render_canvas).pack(anchor="w", pady=2)
        ttk.Checkbutton(left_panel, text="Симметрия по X (↔)", variable=self.mirror_x).pack(anchor="w", pady=2)
        ttk.Checkbutton(left_panel, text="Симметрия по Y (↕)", variable=self.mirror_y).pack(anchor="w", pady=2)

        ttk.Separator(left_panel, orient="horizontal").pack(fill=tk.X, pady=10)
        ttk.Label(left_panel, text="ЦВЕТ", style="Header.TLabel").pack(anchor="w", pady=(0, 4))

        color_row = tk.Frame(left_panel, bg=self.bg_panel)
        color_row.pack(fill=tk.X, pady=2)

        self.btn_color_main = tk.Button(
            color_row, bg=self.primary_color, width=6, height=2, relief=tk.GROOVE, command=self.choose_primary_color
        )
        self.btn_color_main.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            color_row,
            text="Палитра...",
            bg=self.bg_btn,
            fg=self.fg_text,
            relief=tk.FLAT,
            command=self.choose_primary_color,
        ).pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        palette_frame = tk.Frame(left_panel, bg=self.bg_panel)
        palette_frame.pack(fill=tk.X, pady=6)
        quick_colors = [
            "#000000", "#ffffff", "#ff4757", "#ff6b81",
            "#ffa502", "#eccc68", "#2ed573", "#1e90ff",
            "#3742fa", "#a55eea", "#747d8c", "#2f3542",
        ]
        for i, col in enumerate(quick_colors):
            b = tk.Button(
                palette_frame,
                bg=col,
                width=2,
                height=1,
                relief=tk.FLAT,
                command=lambda c=col: self.set_color(c),
            )
            b.grid(row=i // 4, column=i % 4, padx=2, pady=2, sticky="nsew")
        for c in range(4):
            palette_frame.columnconfigure(c, weight=1)

        # Правая панель
        right_panel = tk.Frame(main_frame, bg=self.bg_panel, width=220, padx=8, pady=8)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y)
        right_panel.pack_propagate(False)

        ttk.Label(right_panel, text="МАСШТАБ (ЗУМ)", style="Header.TLabel").pack(anchor="w", pady=(0, 4))
        zoom_row = tk.Frame(right_panel, bg=self.bg_panel)
        zoom_row.pack(fill=tk.X, pady=(0, 10))

        tk.Button(zoom_row, text="➖", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, width=4, command=lambda: self.change_zoom(0.8)).pack(side=tk.LEFT)
        self.lbl_zoom = ttk.Label(zoom_row, text="100%", anchor="center")
        self.lbl_zoom.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(zoom_row, text="➕", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, width=4, command=lambda: self.change_zoom(1.25)).pack(side=tk.RIGHT)

        ttk.Separator(right_panel, orient="horizontal").pack(fill=tk.X, pady=6)
        ttk.Label(right_panel, text="СЛОИ (LAYERS)", style="Header.TLabel").pack(anchor="w", pady=(4, 4))

        self.layers_listbox = tk.Listbox(
            right_panel,
            bg="#141419",
            fg=self.fg_text,
            selectbackground=self.bg_active,
            selectforeground="#ffffff",
            relief=tk.FLAT,
            height=12,
            font=("Segoe UI", 9),
        )
        self.layers_listbox.pack(fill=tk.X, pady=4)
        self.layers_listbox.bind("<<ListboxSelect>>", self._on_layer_select)

        layer_btns = tk.Frame(right_panel, bg=self.bg_panel)
        layer_btns.pack(fill=tk.X, pady=2)

        tk.Button(layer_btns, text="+ Слой", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, command=self.add_layer).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(layer_btns, text="Удалить", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, command=self.delete_layer).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        layer_btns2 = tk.Frame(right_panel, bg=self.bg_panel)
        layer_btns2.pack(fill=tk.X, pady=2)
        tk.Button(layer_btns2, text="👁 Скрыть/Показать", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, command=self.toggle_layer_visibility).pack(fill=tk.X)

        layer_btns3 = tk.Frame(right_panel, bg=self.bg_panel)
        layer_btns3.pack(fill=tk.X, pady=2)
        tk.Button(layer_btns3, text="▲ Вверх", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, command=lambda: self.move_layer(-1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(layer_btns3, text="▼ Вниз", bg=self.bg_btn, fg=self.fg_text, relief=tk.FLAT, command=lambda: self.move_layer(1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        ttk.Separator(right_panel, orient="horizontal").pack(fill=tk.X, pady=10)
        ttk.Label(right_panel, text="ГОРЯЧИЕ КЛАВИШИ", style="Header.TLabel").pack(anchor="w")
        hints = (
            "• Ctrl + Z — Отменить\n"
            "• Ctrl + Y — Повторить\n"
            "• Ctrl + S — Сохранить\n"
            "• Колёсико мыши — Зум\n"
            "• ПКМ на холсте — Пипетка\n"
            "• В GIF каждый слой = кадр!"
        )
        tk.Label(right_panel, text=hints, bg=self.bg_panel, fg=self.fg_muted, justify=tk.LEFT, font=("Segoe UI", 8)).pack(anchor="w", pady=4)

        # Холст
        center_frame = tk.Frame(main_frame, bg=self.bg_dark)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(center_frame, bg="#0e0e12", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<ButtonPress-3>", self.on_right_click)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Configure>", lambda e: self.render_canvas())

        self.status_bar = tk.Label(
            self.root,
            text="Neformalni Ppaint готов к работе",
            bg="#101015",
            fg=self.fg_muted,
            anchor="w",
            padx=10,
            pady=3,
            font=("Segoe UI", 8),
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.select_tool("brush")

    def _bind_shortcuts(self):
        self.root.bind("<Control-z>", lambda e: self.undo())
        self.root.bind("<Control-Z>", lambda e: self.undo())
        self.root.bind("<Control-y>", lambda e: self.redo())
        self.root.bind("<Control-Y>", lambda e: self.redo())
        self.root.bind("<Control-s>", lambda e: self.save_image())
        self.root.bind("<Control-S>", lambda e: self.save_image())

    def select_tool(self, tool_id):
        self.current_tool = tool_id
        for tid, btn in self.tool_buttons.items():
            btn.configure(bg=self.bg_active if tid == tool_id else self.bg_btn)
        self.status_bar.config(text=f"Инструмент: {tool_id.upper()} | Холст: {self.canvas_w}x{self.canvas_h}px")

    def _on_pixel_toggle(self):
        if self.pixel_mode.get():
            self.brush_size.set(1)
            self.grid_enabled.set(True)
        self.render_canvas()

    def choose_primary_color(self):
        color = colorchooser.askcolor(color=self.primary_color, title="Выбор цвета")
        if color and color[1]:
            self.set_color(color[1])

    def set_color(self, hex_color):
        self.primary_color = hex_color
        self.btn_color_main.configure(bg=hex_color)

    def _init_new_project(self, w, h, fill_white=True, zoom=1.0, pixel=False):
        self.canvas_w = w
        self.canvas_h = h
        self.zoom = zoom
        self.pixel_mode.set(pixel)
        self.grid_enabled.set(pixel)
        if pixel:
            self.brush_size.set(1)

        bg = (255, 255, 255, 255) if fill_white else (0, 0, 0, 0)
        self.layers = [Layer("Фон", w, h, bg)]
        self.active_layer_idx = 0
        self.history.clear()
        self.redo_stack.clear()
        self._update_layers_ui()
        self._update_zoom_label()
        self.render_canvas()

    def dialog_new_canvas(self):
        w = simpledialog.askinteger("Новый холст", "Ширина (px):", initialvalue=800, minvalue=8, maxvalue=4096)
        if not w:
            return
        h = simpledialog.askinteger("Новый холст", "Высота (px):", initialvalue=600, minvalue=8, maxvalue=4096)
        if not h:
            return
        fill = messagebox.askyesno("Фон", "Залить фон белым цветом? (Нет = прозрачный)")
        self._init_new_project(w, h, fill_white=fill, zoom=1.0, pixel=False)

    def _update_layers_ui(self):
        self.layers_listbox.delete(0, tk.END)
        for layer in self.layers:
            vis = "👁 " if layer.visible else "🚫 "
            self.layers_listbox.insert(tk.END, f"{vis}{layer.name}")
        if self.layers:
            self.layers_listbox.selection_clear(0, tk.END)
            self.layers_listbox.selection_set(self.active_layer_idx)

    def _on_layer_select(self, event):
        sel = self.layers_listbox.curselection()
        if sel:
            self.active_layer_idx = sel[0]

    def add_layer(self):
        self._save_history()
        new_layer = Layer(f"Слой {len(self.layers) + 1}", self.canvas_w, self.canvas_h, (0, 0, 0, 0))
        self.layers.insert(0, new_layer)
        self.active_layer_idx = 0
        self._update_layers_ui()
        self.render_canvas()

    def delete_layer(self):
        if len(self.layers) <= 1:
            messagebox.showwarning("Слои", "Нельзя удалить единственный слой!")
            return
        self._save_history()
        self.layers.pop(self.active_layer_idx)
        self.active_layer_idx = max(0, min(self.active_layer_idx, len(self.layers) - 1))
        self._update_layers_ui()
        self.render_canvas()

    def toggle_layer_visibility(self):
        layer = self.layers[self.active_layer_idx]
        layer.visible = not layer.visible
        self._update_layers_ui()
        self.render_canvas()

    def move_layer(self, direction):
        idx = self.active_layer_idx
        new_idx = idx + direction
        if 0 <= new_idx < len(self.layers):
            self._save_history()
            self.layers[idx], self.layers[new_idx] = self.layers[new_idx], self.layers[idx]
            self.active_layer_idx = new_idx
            self._update_layers_ui()
            self.render_canvas()

    def clear_active_layer(self):
        self._save_history()
        self.layers[self.active_layer_idx].image = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        self.render_canvas()

    def flip_horizontal(self):
        self._save_history()
        layer = self.layers[self.active_layer_idx]
        layer.image = ImageOps.mirror(layer.image)
        self.render_canvas()

    def rotate_90(self):
        self._save_history()
        layer = self.layers[self.active_layer_idx]
        layer.image = layer.image.rotate(-90, expand=False)
        self.render_canvas()

    def _save_history(self):
        snapshot = (
            self.active_layer_idx,
            [(l.name, l.visible, l.image.copy()) for l in self.layers],
        )
        self.history.append(snapshot)
        if len(self.history) > self.max_history:
            self.history.pop(0)
        self.redo_stack.clear()

    def undo(self):
        if not self.history:
            return
        current_snap = (
            self.active_layer_idx,
            [(l.name, l.visible, l.image.copy()) for l in self.layers],
        )
        self.redo_stack.append(current_snap)

        idx, layers_data = self.history.pop()
        self.layers = []
        for name, vis, img in layers_data:
            l = Layer(name, self.canvas_w, self.canvas_h)
            l.visible = vis
            l.image = img
            self.layers.append(l)
        self.active_layer_idx = idx
        self._update_layers_ui()
        self.render_canvas()

    def redo(self):
        if not self.redo_stack:
            return
        current_snap = (
            self.active_layer_idx,
            [(l.name, l.visible, l.image.copy()) for l in self.layers],
        )
        self.history.append(current_snap)

        idx, layers_data = self.redo_stack.pop()
        self.layers = []
        for name, vis, img in layers_data:
            l = Layer(name, self.canvas_w, self.canvas_h)
            l.visible = vis
            l.image = img
            self.layers.append(l)
        self.active_layer_idx = idx
        self._update_layers_ui()
        self.render_canvas()

    def _canvas_offset(self):
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        disp_w = int(self.canvas_w * self.zoom)
        disp_h = int(self.canvas_h * self.zoom)
        ox = max(20, (cw - disp_w) // 2)
        oy = max(20, (ch - disp_h) // 2)
        return ox, oy

    def _screen_to_image(self, sx, sy):
        ox, oy = self._canvas_offset()
        ix = int((sx - ox) / self.zoom)
        iy = int((sy - oy) / self.zoom)
        return ix, iy

    def _hex_to_rgba(self, hex_col, alpha=255):
        hex_col = hex_col.lstrip("#")
        return tuple(int(hex_col[i : i + 2], 16) for i in (0, 2, 4)) + (alpha,)

    def _draw_mirrored_stroke(self, draw, x0, y0, x1, y1, color, size, is_pixel):
        points = [(x0, y0, x1, y1)]
        if self.mirror_x.get():
            points.append((self.canvas_w - 1 - x0, y0, self.canvas_w - 1 - x1, y1))
        if self.mirror_y.get():
            points.append((x0, self.canvas_h - 1 - y0, x1, self.canvas_h - 1 - y1))
        if self.mirror_x.get() and self.mirror_y.get():
            points.append((self.canvas_w - 1 - x0, self.canvas_h - 1 - y0, self.canvas_w - 1 - x1, self.canvas_h - 1 - y1))

        for ax0, ay0, ax1, ay1 in points:
            if is_pixel and size == 1:
                draw.line([(ax0, ay0), (ax1, ay1)], fill=color, width=1)
            else:
                draw.line([(ax0, ay0), (ax1, ay1)], fill=color, width=size)
                r = size // 2
                if r > 0:
                    draw.ellipse([ax1 - r, ay1 - r, ax1 + r, ay1 + r], fill=color)

    def on_mouse_down(self, event):
        ix, iy = self._screen_to_image(event.x, event.y)
        if not (0 <= ix < self.canvas_w and 0 <= iy < self.canvas_h):
            return

        layer = self.layers[self.active_layer_idx]
        if not layer.visible:
            messagebox.showinfo("Слой скрыт", "Включите видимость активного слоя перед рисованием.")
            return

        if self.current_tool == "picker":
            self._pick_color_at(ix, iy)
            return

        self._save_history()
        self.start_x, self.start_y = ix, iy
        self.last_x, self.last_y = ix, iy

        if self.current_tool == "fill":
            target_color = self._hex_to_rgba(self.primary_color, 255)
            ImageDraw.floodfill(layer.image, (ix, iy), target_color, thresh=10)
            self.render_canvas()
        elif self.current_tool == "text":
            txt = simpledialog.askstring("Текст", "Введите текст для нанесения на холст:")
            if txt:
                draw = ImageDraw.Draw(layer.image)
                draw.text((ix, iy), txt, fill=self._hex_to_rgba(self.primary_color))
                self.render_canvas()
        elif self.current_tool in ("brush", "eraser"):
            draw = ImageDraw.Draw(layer.image)
            col = (0, 0, 0, 0) if self.current_tool == "eraser" else self._hex_to_rgba(self.primary_color)
            size = self.brush_size.get()
            self._draw_mirrored_stroke(draw, ix, iy, ix, iy, col, size, self.pixel_mode.get())
            self.render_canvas()
        elif self.current_tool in ("line", "rect", "oval"):
            self.preview_image = layer.image.copy()

    def on_mouse_drag(self, event):
        if self.last_x is None:
            return
        ix, iy = self._screen_to_image(event.x, event.y)
        layer = self.layers[self.active_layer_idx]

        if self.current_tool in ("brush", "eraser"):
            draw = ImageDraw.Draw(layer.image)
            col = (0, 0, 0, 0) if self.current_tool == "eraser" else self._hex_to_rgba(self.primary_color)
            size = self.brush_size.get()
            self._draw_mirrored_stroke(draw, self.last_x, self.last_y, ix, iy, col, size, self.pixel_mode.get())
            self.last_x, self.last_y = ix, iy
            self.render_canvas()
        elif self.current_tool in ("line", "rect", "oval") and self.preview_image is not None:
            layer.image = self.preview_image.copy()
            draw = ImageDraw.Draw(layer.image)
            col = self._hex_to_rgba(self.primary_color)
            size = self.brush_size.get()
            x0, y0 = min(self.start_x, ix), min(self.start_y, iy)
            x1, y1 = max(self.start_x, ix), max(self.start_y, iy)

            if self.current_tool == "line":
                draw.line([(self.start_x, self.start_y), (ix, iy)], fill=col, width=size)
            elif self.current_tool == "rect":
                draw.rectangle([x0, y0, x1, y1], outline=col, width=size)
            elif self.current_tool == "oval":
                draw.ellipse([x0, y0, x1, y1], outline=col, width=size)
            self.render_canvas()

    def on_mouse_up(self, event):
        self.last_x = None
        self.last_y = None
        self.preview_image = None

    def on_right_click(self, event):
        ix, iy = self._screen_to_image(event.x, event.y)
        if 0 <= ix < self.canvas_w and 0 <= iy < self.canvas_h:
            self._pick_color_at(ix, iy)

    def _pick_color_at(self, ix, iy):
        comp = self._compose_image()
        r, g, b, a = comp.getpixel((ix, iy))
        if a > 0:
            hex_col = f"#{r:02x}{g:02x}{b:02x}"
            self.set_color(hex_col)
            self.status_bar.config(text=f"Пипетка: взят цвет {hex_col.upper()}")

    def change_zoom(self, factor):
        self.zoom = max(0.25, min(32.0, round(self.zoom * factor, 2)))
        self._update_zoom_label()
        self.render_canvas()

    def on_mouse_wheel(self, event):
        if event.delta > 0:
            self.change_zoom(1.2)
        else:
            self.change_zoom(0.85)

    def _update_zoom_label(self):
        self.lbl_zoom.config(text=f"{int(self.zoom * 100)}%")

    def _create_checkerboard(self, w, h, tile=10):
        img = Image.new("RGBA", (w, h), (40, 40, 48, 255))
        draw = ImageDraw.Draw(img)
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                if ((x // tile) + (y // tile)) % 2 == 0:
                    draw.rectangle([x, y, x + tile - 1, y + tile - 1], fill=(55, 55, 65, 255))
        return img

    def _compose_image(self):
        result = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        for layer in reversed(self.layers):
            if layer.visible:
                result = Image.alpha_composite(result, layer.image)
        return result

    def render_canvas(self):
        self.canvas.delete("all")
        ox, oy = self._canvas_offset()
        disp_w = max(1, int(self.canvas_w * self.zoom))
        disp_h = max(1, int(self.canvas_h * self.zoom))

        checker = self._create_checkerboard(disp_w, disp_h, tile=max(6, int(8 * min(self.zoom, 2))))
        composed = self._compose_image()
        resized = composed.resize((disp_w, disp_h), Image.Resampling.NEAREST)
        final_view = Image.alpha_composite(checker, resized)

        self.tk_canvas_img = ImageTk.PhotoImage(final_view)
        self.canvas.create_image(ox, oy, anchor="nw", image=self.tk_canvas_img)

        if self.grid_enabled.get() and self.zoom >= 4.0:
            step = self.zoom
            for x in range(self.canvas_w + 1):
                px = ox + int(x * step)
                self.canvas.create_line(px, oy, px, oy + disp_h, fill="#3c3c4a")
            for y in range(self.canvas_h + 1):
                py = oy + int(y * step)
                self.canvas.create_line(ox, py, ox + disp_w, py, fill="#3c3c4a")

        self.canvas.create_rectangle(ox - 1, oy - 1, ox + disp_w + 1, oy + disp_h + 1, outline="#6c5ce7")

    def open_image(self):
        path = filedialog.askopenfilename(
            filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp *.webp *.ico")]
        )
        if not path:
            return
        img = Image.open(path).convert("RGBA")
        self.canvas_w, self.canvas_h = img.size
        self.zoom = 1.0
        layer = Layer("Изображение", self.canvas_w, self.canvas_h)
        layer.image = img
        self.layers = [layer]
        self.active_layer_idx = 0
        self.history.clear()
        self.redo_stack.clear()
        self._update_layers_ui()
        self._update_zoom_label()
        self.render_canvas()

    def save_image(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[
                ("PNG (с прозрачностью)", "*.png"),
                ("JPEG", "*.jpg"),
                ("Иконка Windows ICO", "*.ico"),
            ],
        )
        if not path:
            return
        comp = self._compose_image()
        if path.lower().endswith((".jpg", ".jpeg")):
            bg = Image.new("RGB", comp.size, (255, 255, 255))
            bg.paste(comp, mask=comp.split()[3])
            bg.save(path, quality=95)
        elif path.lower().endswith(".ico"):
            comp.save(path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        else:
            comp.save(path, format="PNG")
        messagebox.showinfo("Сохранено", f"Файл успешно сохранён:\n{path}")

    def export_gif(self):
        visible_layers = [l.image for l in reversed(self.layers) if l.visible]
        if len(visible_layers) < 2:
            messagebox.showwarning("GIF-анимация", "Для экспорта GIF нужно минимум 2 видимых слоя (каждый слой = 1 кадр анимации)!")
            return
        fps = simpledialog.askinteger("Скорость GIF", "Кадров в секунду (FPS):", initialvalue=6, minvalue=1, maxvalue=60)
        if not fps:
            return
        path = filedialog.asksaveasfilename(defaultextension=".gif", filetypes=[("GIF Анимация", "*.gif")])
        if not path:
            return
        duration = int(1000 / fps)
        visible_layers[0].save(
            path,
            save_all=True,
            append_images=visible_layers[1:],
            duration=duration,
            loop=0,
            disposal=2,
        )
        messagebox.showinfo("GIF готов", f"Анимация успешно сохранена:\n{path}")


if __name__ == "__main__":
    root = tk.Tk()
    app = NeformalniPpaint(root)
    root.mainloop()
