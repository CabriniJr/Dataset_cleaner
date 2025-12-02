import os
import json
import shutil
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.font as tkfont

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None


@dataclass
class DatasetItem:
    base_name: str
    plate: str
    suffix: str
    paths: Dict[str, str]
    new_plate: Optional[str] = field(default=None)
    is_inelegivel: bool = field(default=False)
    json_data: Optional[dict] = field(default=None)
    location: str = field(default="raw")
    processed: bool = field(default=False)
    json_plate: Optional[str] = field(default=None)
    warned_divergence: bool = field(default=False)

    def __post_init__(self):
        if self.new_plate is None:
            self.new_plate = self.plate


class DatasetCleanerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Limpeza de Dataset - Placas")
        self.geometry("1200x800")

        # UI config
        self.base_font_size = tk.IntVar(value=10)
        self.theme = tk.StringVar(value="dark")  # "light" or "dark"

        # Shared fonts
        base = self.base_font_size.get()
        self.font_header = tkfont.Font(family="Segoe UI", size=base + 4, weight="bold")
        self.font_status = tkfont.Font(family="Segoe UI", size=base, weight="bold")
        self.font_regular = tkfont.Font(family="Segoe UI", size=base)
        self.font_regular_bold = tkfont.Font(family="Segoe UI", size=base, weight="bold")
        self.font_mono = tkfont.Font(family="Consolas", size=base)
        self.font_mono_big = tkfont.Font(family="Consolas", size=base + 2, weight="bold")

        # Dataset state
        self.root_dir: Optional[str] = None
        self.json_dirname = tk.StringVar(value="json")
        self.jpg_dirname = tk.StringVar(value="jpg")
        self.txt_dirname = tk.StringVar(value="txt")
        self.output_dirname = tk.StringVar(value="tratado")

        self.items: List[DatasetItem] = []
        self.current_index: int = 0

        # Output dirs
        self.tratado_json_dir: Optional[str] = None
        self.tratado_img_dir: Optional[str] = None
        self.tratado_txt_dir: Optional[str] = None
        self.inelegivel_json_dir: Optional[str] = None
        self.inelegivel_img_dir: Optional[str] = None
        self.inelegivel_txt_dir: Optional[str] = None

        # Image/zoom/pan
        self.current_pil_image_orig = None
        self.current_image = None
        self.zoom_factor = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self._pan_start_x = 0
        self._pan_start_y = 0
        self._pan_orig_offset_x = 0
        self._pan_orig_offset_y = 0

        # Comparison with previous
        self.last_effective_plate: Optional[str] = None

        # Widget refs
        self.status_label_json: Optional[tk.Label] = None
        self.status_label_img: Optional[tk.Label] = None
        self.status_label_txt: Optional[tk.Label] = None
        self.text_txt: Optional[tk.Text] = None
        self.header_label: Optional[ttk.Label] = None
        self.label_status: Optional[ttk.Label] = None
        self.label_index: Optional[ttk.Label] = None
        self.text_json: Optional[tk.Text] = None
        self.canvas_image: Optional[tk.Canvas] = None
        self.entry_plate: Optional[tk.Entry] = None

        # Key bindings
        self.key_save_tratado = "<Up>"
        self.key_save_inelegivel = "<Down>"
        self.key_undo = "<Left>"

        # Styles
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self._setup_styles()
        self._build_ui()
        self._setup_keybindings()
        self.apply_fonts()
        self.apply_theme()

    # ---------------- Styles / theme / fonts ----------------
    def _setup_styles(self):
        # Label styles
        self.style.configure("Header.TLabel", font=self.font_header)
        self.style.configure("Status.TLabel", font=self.font_status)
        self.style.configure("Index.TLabel", font=self.font_regular_bold)
        self.style.configure("Regular.TLabel", font=self.font_regular)

        # Button styles - colors set in apply_theme
        self.style.configure("Primary.TButton", padding=6)
        self.style.configure("Danger.TButton", padding=6)
        self.style.configure("Success.TButton", padding=6)
        self.style.configure("Neutral.TButton", padding=6)

    def apply_fonts(self):
        base = self.base_font_size.get()
        if base < 8:
            base = 8
        if base > 20:
            base = 20
        self.base_font_size.set(base)

        self.font_header.configure(size=base + 4)
        self.font_status.configure(size=base)
        self.font_regular.configure(size=base)
        self.font_regular_bold.configure(size=base)
        self.font_mono.configure(size=base)
        self.font_mono_big.configure(size=base + 2)

        # Update styles that depend on fonts
        self.style.configure("Header.TLabel", font=self.font_header)
        self.style.configure("Status.TLabel", font=self.font_status)
        self.style.configure("Index.TLabel", font=self.font_regular_bold)
        self.style.configure("Regular.TLabel", font=self.font_regular)

        self.style.configure("Primary.TButton", font=self.font_regular_bold)
        self.style.configure("Danger.TButton", font=self.font_regular_bold)
        self.style.configure("Success.TButton", font=self.font_regular_bold)
        self.style.configure("Neutral.TButton", font=self.font_regular)

    def apply_theme(self):
        theme = self.theme.get()
        if theme == "light":
            bg = "#f0f0f0"
            fg = "#000000"
            panel_bg = "#ffffff"
            text_bg = "#ffffff"
            text_fg = "#000000"
            canvas_bg = "#d0d0d0"
            primary = "#007acc"
            primary_hover = "#005a9e"
            success = "#2e7d32"
            success_hover = "#205723"
            danger = "#d32f2f"
            danger_hover = "#9a0007"
            neutral = "#9e9e9e"
            neutral_hover = "#7e7e7e"
        else:  # dark
            bg = "#1e1e1e"
            fg = "#f0f0f0"
            panel_bg = "#252526"
            text_bg = "#1e1e1e"
            text_fg = "#f0f0f0"
            canvas_bg = "#111111"
            primary = "#0e639c"
            primary_hover = "#1177bb"
            success = "#2d882d"
            success_hover = "#3fa93f"
            danger = "#d16969"
            danger_hover = "#e57373"
            neutral = "#3c3c3c"
            neutral_hover = "#4f4f4f"

        # Root background
        self.configure(bg=bg)

        # Base styles
        self.style.configure("TFrame", background=bg)
        self.style.configure("Main.TFrame", background=bg)
        self.style.configure("TLabelframe", background=bg)
        self.style.configure("TLabelframe.Label", background=bg, foreground=fg)
        self.style.configure("TNotebook", background=bg)
        self.style.configure("TNotebook.Tab", background=panel_bg, foreground=fg)
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", panel_bg), ("!selected", bg)],
        )
        self.style.configure("TLabel", background=bg, foreground=fg)
        self.style.configure("Header.TLabel", background=bg, foreground=fg)
        self.style.configure("Status.TLabel", background=bg, foreground=fg)
        self.style.configure("Index.TLabel", background=bg, foreground=fg)
        self.style.configure("Regular.TLabel", background=bg, foreground=fg)

        # Buttons
        self.style.configure(
            "Primary.TButton",
            background=primary,
            foreground="#ffffff",
            borderwidth=1,
        )
        self.style.map(
            "Primary.TButton",
            background=[("active", primary_hover)],
        )

        self.style.configure(
            "Danger.TButton",
            background=danger,
            foreground="#ffffff",
            borderwidth=1,
        )
        self.style.map(
            "Danger.TButton",
            background=[("active", danger_hover)],
        )

        self.style.configure(
            "Success.TButton",
            background=success,
            foreground="#ffffff",
            borderwidth=1,
        )
        self.style.map(
            "Success.TButton",
            background=[("active", success_hover)],
        )

        self.style.configure(
            "Neutral.TButton",
            background=neutral,
            foreground=fg,
            borderwidth=1,
        )
        self.style.map(
            "Neutral.TButton",
            background=[("active", neutral_hover)],
        )

        # tk widgets
        if self.text_json is not None:
            self.text_json.configure(bg=text_bg, fg=text_fg, insertbackground=text_fg)
        if self.text_txt is not None:
            self.text_txt.configure(bg=text_bg, fg=text_fg, insertbackground=text_fg)
        if self.canvas_image is not None:
            self.canvas_image.configure(bg=canvas_bg)
        if self.entry_plate is not None:
            self.entry_plate.configure(bg=text_bg, fg=text_fg, insertbackground=text_fg)

        # bottom status labels: only change text color; bg é usado para status
        if self.status_label_json is not None:
            self.status_label_json.configure(fg=fg)
        if self.status_label_img is not None:
            self.status_label_img.configure(fg=fg)
        if self.status_label_txt is not None:
            self.status_label_txt.configure(fg=fg)

    def on_theme_change(self):
        self.apply_theme()

    def on_font_size_change(self):
        self.apply_fonts()
        self.apply_theme()

    # ---------------- Key bindings ----------------
    def _setup_keybindings(self):
        self.bind_all(self.key_save_tratado, self.on_key_save_tratado)
        self.bind_all(self.key_save_inelegivel, self.on_key_save_inelegivel)
        self.bind_all(self.key_undo, self.on_key_undo)

    def on_key_save_tratado(self, event):
        self.next_save()

    def on_key_save_inelegivel(self, event):
        self.mark_inelegivel_and_next()

    def on_key_undo(self, event):
        self.go_back()

    # ---------------- UI building ----------------
    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True)

        self.main_frame = ttk.Frame(notebook, style="Main.TFrame")
        notebook.add(self.main_frame, text="Limpeza")

        self.config_frame = ttk.Frame(notebook, style="Main.TFrame")
        notebook.add(self.config_frame, text="Configurações")

        # Top header
        top_frame = ttk.Frame(self.main_frame)
        top_frame.pack(fill=tk.X, padx=10, pady=5)

        self.header_label = ttk.Label(
            top_frame,
            text="Ferramenta de Limpeza de Dataset de Placas",
            style="Header.TLabel",
        )
        self.header_label.pack(side=tk.LEFT, padx=(0, 15))

        right_top = ttk.Frame(top_frame)
        right_top.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        self.label_status = ttk.Label(
            right_top,
            text="Nenhum dataset carregado",
            style="Status.TLabel",
        )
        self.label_status.pack(anchor="e")

        # Path + index
        path_frame = ttk.Frame(self.main_frame)
        path_frame.pack(fill=tk.X, padx=10, pady=(0, 5))

        ttk.Label(path_frame, text="Diretório base:", style="Regular.TLabel").pack(side=tk.LEFT)
        self.entry_root = ttk.Entry(path_frame, width=60, font=self.font_mono)
        self.entry_root.pack(side=tk.LEFT, padx=5)
        ttk.Button(
            path_frame,
            text="Selecionar...",
            command=self.select_root_dir,
            style="Neutral.TButton",
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.label_index = ttk.Label(path_frame, text="Item 0 / 0", style="Index.TLabel")
        self.label_index.pack(side=tk.RIGHT)

        # Main content: vertical paned
        content_pane = ttk.PanedWindow(self.main_frame, orient=tk.VERTICAL)
        content_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Top (image + json)
        top_paned = ttk.PanedWindow(content_pane, orient=tk.HORIZONTAL)
        content_pane.add(top_paned, weight=3)

        image_frame = ttk.Labelframe(top_paned, text="Imagem (.jpg)")
        top_paned.add(image_frame, weight=1)

        self.canvas_image = tk.Canvas(image_frame, bg="#111111", highlightthickness=0)
        self.canvas_image.pack(fill=tk.BOTH, expand=True)

        self.canvas_image.bind("<Configure>", self.on_canvas_resize)
        self.canvas_image.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas_image.bind("<Button-4>", self.on_mouse_wheel)
        self.canvas_image.bind("<Button-5>", self.on_mouse_wheel)
        self.canvas_image.bind("<ButtonPress-1>", self.on_pan_start)
        self.canvas_image.bind("<B1-Motion>", self.on_pan_move)

        json_frame = ttk.Labelframe(top_paned, text="JSON (conteúdo completo)")
        top_paned.add(json_frame, weight=1)

        self.text_json = tk.Text(json_frame, wrap=tk.NONE, height=15, font=self.font_mono)
        scroll_y_json = ttk.Scrollbar(json_frame, orient=tk.VERTICAL, command=self.text_json.yview)
        scroll_x_json = ttk.Scrollbar(json_frame, orient=tk.HORIZONTAL, command=self.text_json.xview)
        self.text_json.configure(yscrollcommand=scroll_y_json.set, xscrollcommand=scroll_x_json.set)
        self.text_json.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        scroll_y_json.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x_json.pack(side=tk.BOTTOM, fill=tk.X)

        # Bottom (tabs)
        bottom_frame = ttk.Frame(content_pane)
        content_pane.add(bottom_frame, weight=1)

        self.bottom_notebook = ttk.Notebook(bottom_frame)
        self.bottom_notebook.pack(fill=tk.BOTH, expand=True)

        tab_json = ttk.Frame(self.bottom_notebook)
        self.bottom_notebook.add(tab_json, text="JSON vs Nome")

        self.status_label_json = tk.Label(
            tab_json,
            text="JSON: -",
            anchor="w",
            padx=12,
            pady=10,
            font=self.font_mono_big,
            justify="left",
            wraplength=1000,
        )
        self.status_label_json.pack(fill=tk.X, pady=(5, 5))

        tab_img = ttk.Frame(self.bottom_notebook)
        self.bottom_notebook.add(tab_img, text="IMG vs JSON")

        self.status_label_img = tk.Label(
            tab_img,
            text="IMG: -",
            anchor="w",
            padx=12,
            pady=10,
            font=self.font_mono_big,
            justify="left",
            wraplength=1000,
        )
        self.status_label_img.pack(fill=tk.X, pady=(5, 5))

        tab_txt = ttk.Frame(self.bottom_notebook)
        self.bottom_notebook.add(tab_txt, text="TXT + Placa")

        self.status_label_txt = tk.Label(
            tab_txt,
            text="TXT: -",
            anchor="w",
            padx=12,
            pady=10,
            font=self.font_mono_big,
            justify="left",
            wraplength=1000,
        )
        self.status_label_txt.pack(fill=tk.X, pady=(5, 5))

        self.text_txt = tk.Text(tab_txt, wrap=tk.WORD, height=6, font=self.font_mono)
        scroll_y_txt = ttk.Scrollbar(tab_txt, orient=tk.VERTICAL, command=self.text_txt.yview)
        self.text_txt.configure(yscrollcommand=scroll_y_txt.set)
        self.text_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0), pady=5)
        scroll_y_txt.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 5), pady=5)

        # Controls
        control_frame = ttk.Frame(self.main_frame)
        control_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(
            control_frame,
            text="Placa (antes do _):",
            style="Regular.TLabel",
        ).pack(side=tk.LEFT, padx=(0, 5))
        self.entry_plate = tk.Entry(control_frame, width=20, font=self.font_mono)
        self.entry_plate.pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(
            control_frame,
            text="Atalhos: ↑ tratar | ↓ inelegível | ← voltar",
            style="Regular.TLabel",
        ).pack(side=tk.LEFT)

        self.btn_back = ttk.Button(
            control_frame,
            text="⟵ Voltar",
            command=self.go_back,
            style="Neutral.TButton",
        )
        self.btn_back.pack(side=tk.RIGHT, padx=5)

        self.btn_next_keep = ttk.Button(
            control_frame,
            text="Passar (não tratar) ⟶",
            command=self.next_keep,
            style="Neutral.TButton",
        )
        self.btn_next_keep.pack(side=tk.RIGHT, padx=5)

        self.btn_mark_inelegivel = ttk.Button(
            control_frame,
            text="Marcar como Inelegível ⟶",
            command=self.mark_inelegivel_and_next,
            style="Danger.TButton",
        )
        self.btn_mark_inelegivel.pack(side=tk.RIGHT, padx=5)

        self.btn_next_save = ttk.Button(
            control_frame,
            text="Salvar / Tratar e Próximo ⟶",
            command=self.next_save,
            style="Primary.TButton",
        )
        self.btn_next_save.pack(side=tk.RIGHT, padx=5)

        bottom_buttons = ttk.Frame(self.main_frame)
        bottom_buttons.pack(fill=tk.X, padx=10, pady=(0, 10))

        ttk.Button(
            bottom_buttons,
            text="Exportação (info)",
            command=self.export_dataset,
            style="Neutral.TButton",
        ).pack(side=tk.RIGHT)

        # Config tab
        cfg = self.config_frame
        pad = dict(padx=10, pady=5, sticky="w")

        ttk.Label(cfg, text="Pasta de JSON (entrada):", style="Regular.TLabel").grid(row=0, column=0, **pad)
        ttk.Entry(cfg, textvariable=self.json_dirname, width=20, font=self.font_mono).grid(row=0, column=1, **pad)

        ttk.Label(cfg, text="Pasta de JPG (entrada):", style="Regular.TLabel").grid(row=1, column=0, **pad)
        ttk.Entry(cfg, textvariable=self.jpg_dirname, width=20, font=self.font_mono).grid(row=1, column=1, **pad)

        ttk.Label(cfg, text="Pasta de TXT (entrada):", style="Regular.TLabel").grid(row=2, column=0, **pad)
        ttk.Entry(cfg, textvariable=self.txt_dirname, width=20, font=self.font_mono).grid(row=2, column=1, **pad)

        ttk.Label(cfg, text="Nome base saída (informativo):", style="Regular.TLabel").grid(row=3, column=0, **pad)
        ttk.Entry(cfg, textvariable=self.output_dirname, width=20, font=self.font_mono).grid(row=3, column=1, **pad)

        theme_frame = ttk.Frame(cfg)
        theme_frame.grid(row=4, column=0, columnspan=2, padx=10, pady=5, sticky="w")

        ttk.Label(theme_frame, text="Tema:", style="Regular.TLabel").pack(side=tk.LEFT)
        ttk.Radiobutton(
            theme_frame,
            text="Claro",
            variable=self.theme,
            value="light",
            command=self.on_theme_change,
        ).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(
            theme_frame,
            text="Escuro",
            variable=self.theme,
            value="dark",
            command=self.on_theme_change,
        ).pack(side=tk.LEFT, padx=5)

        font_frame = ttk.Frame(cfg)
        font_frame.grid(row=5, column=0, columnspan=2, padx=10, pady=5, sticky="w")

        ttk.Label(font_frame, text="Tamanho base da fonte:", style="Regular.TLabel").pack(side=tk.LEFT)
        self.spin_font = tk.Spinbox(
            font_frame,
            from_=8,
            to=20,
            width=5,
            textvariable=self.base_font_size,
        )
        self.spin_font.pack(side=tk.LEFT, padx=5)
        ttk.Button(font_frame, text="Aplicar", command=self.on_font_size_change, style="Neutral.TButton").pack(
            side=tk.LEFT, padx=5
        )

        ttk.Label(
            cfg,
            text=(
                "Pastas de saída criadas automaticamente no diretório base:\n"
                "  • tratado_json, tratado_img, tratado_txt\n"
                "  • inelegivel_json, inelegivel_img, inelegivel_txt"
            ),
            style="Regular.TLabel",
        ).grid(row=6, column=0, columnspan=2, **pad)

    # ---------------- Dir / output ----------------
    def select_root_dir(self):
        init_dir = self.entry_root.get() or "/mnt"
        directory = filedialog.askdirectory(
            title="Selecione o diretório base do dataset",
            initialdir=init_dir,
        )
        if not directory:
            return
        self.root_dir = directory
        self.entry_root.delete(0, tk.END)
        self.entry_root.insert(0, directory)
        self.ensure_output_dirs()
        self.load_dataset()

    def ensure_output_dirs(self):
        if not self.root_dir:
            return

        self.tratado_json_dir = os.path.join(self.root_dir, "tratado_json")
        self.tratado_img_dir = os.path.join(self.root_dir, "tratado_img")
        self.tratado_txt_dir = os.path.join(self.root_dir, "tratado_txt")

        self.inelegivel_json_dir = os.path.join(self.root_dir, "inelegivel_json")
        self.inelegivel_img_dir = os.path.join(self.root_dir, "inelegivel_img")
        self.inelegivel_txt_dir = os.path.join(self.root_dir, "inelegivel_txt")

        for d in (
            self.tratado_json_dir,
            self.tratado_img_dir,
            self.tratado_txt_dir,
            self.inelegivel_json_dir,
            self.inelegivel_img_dir,
            self.inelegivel_txt_dir,
        ):
            os.makedirs(d, exist_ok=True)

    # ---------------- Load dataset ----------------
    def load_dataset(self):
        if not self.root_dir:
            return

        json_dir = os.path.join(self.root_dir, self.json_dirname.get())
        jpg_dir = os.path.join(self.root_dir, self.jpg_dirname.get())
        txt_dir = os.path.join(self.root_dir, self.txt_dirname.get())

        for path in (json_dir, jpg_dir, txt_dir):
            if not os.path.isdir(path):
                messagebox.showerror("Erro", f"Pasta de entrada não encontrada: {path}")
                self.items = []
                self.current_index = 0
                self.update_ui_empty()
                return

        json_files = {
            os.path.splitext(f)[0]: os.path.join(json_dir, f)
            for f in os.listdir(json_dir)
            if f.lower().endswith(".json")
        }
        jpg_files = {
            os.path.splitext(f)[0]: os.path.join(jpg_dir, f)
            for f in os.listdir(jpg_dir)
            if f.lower().endswith((".jpg", ".jpeg", ".png"))
        }
        txt_files = {
            os.path.splitext(f)[0]: os.path.join(txt_dir, f)
            for f in os.listdir(txt_dir)
            if f.lower().endswith(".txt")
        }

        common_bases = sorted(set(json_files) & set(jpg_files) & set(txt_files))
        if not common_bases:
            messagebox.showwarning(
                "Aviso",
                "Nenhum conjunto .json/.jpg/.txt com o mesmo nome foi encontrado nas pastas de entrada.",
            )
            self.items = []
            self.current_index = 0
            self.update_ui_empty()
            return

        self.items = []
        for base in common_bases:
            parts = base.split("_", 1)
            plate = parts[0]
            suffix = parts[1] if len(parts) > 1 else ""
            paths = {
                "json": json_files[base],
                "jpg": jpg_files[base],
                "txt": txt_files[base],
            }
            self.items.append(DatasetItem(base_name=base, plate=plate, suffix=suffix, paths=paths))

        self.current_index = 0
        self.last_effective_plate = None
        self.update_status()
        self.show_current_item()

    def update_status(self):
        total = len(self.items)
        if total == 0:
            self.label_status.config(text="Nenhum dataset carregado")
            self.label_index.config(text="Item 0 / 0")
        else:
            self.label_status.config(text=f"{total} itens carregados")
            self.label_index.config(text=f"Item {self.current_index + 1} / {total}")

        # Reset status label color based on theme
        fg_normal = "#000000" if self.theme.get() == "light" else "#f0f0f0"
        self.style.configure("Status.TLabel", foreground=fg_normal)

    def update_ui_empty(self):
        if self.canvas_image is not None:
            self.canvas_image.delete("all")
        if self.text_json is not None:
            self.text_json.delete("1.0", tk.END)
        if self.text_txt is not None:
            self.text_txt.delete("1.0", tk.END)
        if self.status_label_json is not None:
            self.status_label_json.config(text="JSON: -", bg=self.cget("bg"))
        if self.status_label_img is not None:
            self.status_label_img.config(text="IMG: -", bg=self.cget("bg"))
        if self.status_label_txt is not None:
            self.status_label_txt.config(text="TXT: -", bg=self.cget("bg"))
        if self.entry_plate is not None:
            self.entry_plate.delete(0, tk.END)
        self.update_status()

    # ---------------- Show current item ----------------
    def show_current_item(self):
        if not self.items:
            self.update_ui_empty()
            return

        item = self.items[self.current_index]
        self.update_status()

        self.display_image(item.paths["jpg"])
        self.display_json(item)
        self.display_txt(item.paths["txt"])

        self.entry_plate.delete(0, tk.END)
        self.entry_plate.insert(0, item.new_plate)

        self.update_comparison_status(item)

    # ---------------- Image / zoom / pan ----------------
    def display_image(self, path: str):
        self.canvas_image.delete("all")
        self.current_pil_image_orig = None
        self.current_image = None
        self.zoom_factor = 1.0
        self.offset_x = 0
        self.offset_y = 0

        if Image is None or ImageTk is None:
            self.canvas_image.create_text(
                10,
                10,
                anchor="nw",
                text="Pillow (PIL) não está instalado.\nInstale com: pip install pillow",
                fill="white",
                font=self.font_regular_bold,
            )
            return
        try:
            img = Image.open(path)
            self.current_pil_image_orig = img
            self.render_image_to_canvas()
        except Exception as e:
            self.canvas_image.create_text(
                10,
                10,
                anchor="nw",
                text=f"Erro ao carregar imagem:\n{e}",
                fill="white",
                font=self.font_regular_bold,
            )

    def render_image_to_canvas(self):
        if self.current_pil_image_orig is None or ImageTk is None:
            return

        canvas_width = self.canvas_image.winfo_width()
        canvas_height = self.canvas_image.winfo_height()
        if canvas_width < 10 or canvas_height < 10:
            return

        img = self.current_pil_image_orig
        orig_w, orig_h = img.size

        scale_base = min(canvas_width / orig_w, canvas_height / orig_h)
        if scale_base <= 0:
            scale_base = 1.0

        scale = scale_base * self.zoom_factor
        new_w = int(orig_w * scale)
        new_h = int(orig_h * scale)
        if new_w <= 0 or new_h <= 0:
            return

        img_resized = img.resize((new_w, new_h), Image.LANCZOS)
        self.current_image = ImageTk.PhotoImage(img_resized)

        self.canvas_image.delete("all")
        x = (canvas_width - new_w) // 2 + int(self.offset_x)
        y = (canvas_height - new_h) // 2 + int(self.offset_y)
        self.canvas_image.create_image(x, y, image=self.current_image, anchor="nw")

    def on_canvas_resize(self, event):
        self.render_image_to_canvas()

    def on_mouse_wheel(self, event):
        if self.current_pil_image_orig is None or ImageTk is None:
            return

        canvas_width = self.canvas_image.winfo_width()
        canvas_height = self.canvas_image.winfo_height()
        if canvas_width < 10 or canvas_height < 10:
            return

        img = self.current_pil_image_orig
        orig_w, orig_h = img.size

        scale_base = min(canvas_width / orig_w, canvas_height / orig_h)
        if scale_base <= 0:
            scale_base = 1.0

        old_zoom = self.zoom_factor
        old_scale = scale_base * old_zoom
        old_w = orig_w * old_scale
        old_h = orig_h * old_scale

        x1 = (canvas_width - old_w) / 2 + self.offset_x
        y1 = (canvas_height - old_h) / 2 + self.offset_y

        px = event.x
        py = event.y

        if old_w != 0 and old_h != 0:
            r_x = (px - x1) / old_w
            r_y = (py - y1) / old_h
        else:
            r_x = 0.5
            r_y = 0.5

        delta = getattr(event, "delta", 0)
        num = getattr(event, "num", None)
        if delta > 0 or num == 4:
            factor = 1.1
        elif delta < 0 or num == 5:
            factor = 1 / 1.1
        else:
            factor = 1.0

        self.zoom_factor *= factor
        self.zoom_factor = max(0.2, min(self.zoom_factor, 5.0))

        new_zoom = self.zoom_factor
        new_scale = scale_base * new_zoom
        new_w = orig_w * new_scale
        new_h = orig_h * new_scale

        x2_center = (canvas_width - new_w) / 2
        y2_center = (canvas_height - new_h) / 2

        self.offset_x = px - x2_center - r_x * new_w
        self.offset_y = py - y2_center - r_y * new_h

        self.render_image_to_canvas()

    def on_pan_start(self, event):
        self._pan_start_x = event.x
        self._pan_start_y = event.y
        self._pan_orig_offset_x = self.offset_x
        self._pan_orig_offset_y = self.offset_y

    def on_pan_move(self, event):
        dx = event.x - self._pan_start_x
        dy = event.y - self._pan_start_y
        self.offset_x = self._pan_orig_offset_x + dx
        self.offset_y = self._pan_orig_offset_y + dy
        self.render_image_to_canvas()

    # ---------------- JSON / TXT ----------------
    def display_json(self, item: DatasetItem):
        self.text_json.delete("1.0", tk.END)
        if item.json_data is not None:
            try:
                content = json.dumps(item.json_data, indent=2, ensure_ascii=False)
            except TypeError:
                content = str(item.json_data)
            self.text_json.insert(tk.END, content)
            item.json_plate = self.get_first_plate_from_json(item.json_data)
            return

        path = item.paths["json"]
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
            try:
                data = json.loads(raw)
                item.json_data = data
                item.json_plate = self.get_first_plate_from_json(data)
                content = json.dumps(data, indent=2, ensure_ascii=False)
            except json.JSONDecodeError:
                content = raw
                item.json_data = None
                item.json_plate = None
            self.text_json.insert(tk.END, content)
        except Exception as e:
            self.text_json.insert(tk.END, f"Erro ao ler JSON: {e}")
            item.json_data = None
            item.json_plate = None

    def refresh_json_view(self):
        if not self.items:
            return
        item = self.items[self.current_index]
        self.display_json(item)

    def display_txt(self, path: str):
        if self.text_txt is None:
            return
        self.text_txt.delete("1.0", tk.END)
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.text_txt.insert(tk.END, content)
        except Exception as e:
            self.text_txt.insert(tk.END, f"Erro ao ler TXT: {e}")

    # ---------------- Plate helpers ----------------
    def get_plate_from_filename(self, filepath: str) -> str:
        base = os.path.splitext(os.path.basename(filepath))[0]
        return base.split("_", 1)[0]

    def get_first_plate_from_json(self, data) -> Optional[str]:
        if isinstance(data, dict):
            for k, v in data.items():
                if k == "plate" and isinstance(v, str):
                    return v
                result = self.get_first_plate_from_json(v)
                if result is not None:
                    return result
        elif isinstance(data, list):
            for item in data:
                result = self.get_first_plate_from_json(item)
                if result is not None:
                    return result
        return None

    def update_plate_in_json(self, data, new_plate: str):
        if isinstance(data, dict):
            for k, v in data.items():
                if k == "plate" and isinstance(v, str):
                    data[k] = new_plate
                else:
                    self.update_plate_in_json(v, new_plate)
        elif isinstance(data, list):
            for item in data:
                self.update_plate_in_json(item, new_plate)

    # ---------------- Comparison / colors ----------------
    def update_comparison_status(self, item: DatasetItem):
        if self.status_label_json is None:
            return

        plate_file = self.get_plate_from_filename(item.paths["jpg"])
        plate_json = item.json_plate
        effective_plate = (item.new_plate or plate_file).strip()
        prev_plate = self.last_effective_plate

        divergence = False
        if plate_json is not None:
            divergence = plate_json.strip().upper() != plate_file.strip().upper()

        if divergence:
            color = "#ff6666"
        else:
            if prev_plate is not None and prev_plate.strip().upper() != effective_plate.strip().upper():
                color = "#ffd966"
            else:
                color = "#b6d7a8"

        base_name_json = os.path.basename(item.paths["json"])
        base_name_img = os.path.basename(item.paths["jpg"])
        base_name_txt = os.path.basename(item.paths["txt"])
        prev_str = prev_plate or "-"

        txt_json = (
            f"JSON:\n"
            f"  arquivo       : {base_name_json}\n"
            f"  placa (nome)  : {plate_file}\n"
            f"  plate(JSON)   : {plate_json or '-'}\n"
            f"  placa anterior: {prev_str}"
        )
        txt_img = (
            f"IMG:\n"
            f"  arquivo       : {base_name_img}\n"
            f"  placa (nome)  : {plate_file}\n"
            f"  plate(JSON)   : {plate_json or '-'}\n"
            f"  placa anterior: {prev_str}"
        )
        txt_txt = (
            f"TXT:\n"
            f"  arquivo       : {base_name_txt}\n"
            f"  placa (nome)  : {plate_file}\n"
            f"  plate(JSON)   : {plate_json or '-'}\n"
            f"  placa anterior: {prev_str}"
        )

        self.status_label_json.config(text=txt_json, bg=color)
        self.status_label_img.config(text=txt_img, bg=color)
        self.status_label_txt.config(text=txt_txt, bg=color)

        if divergence and not item.warned_divergence:
            messagebox.showwarning(
                "Divergência de placa",
                f"O arquivo {base_name_json} possui plate(JSON)='{plate_json}' "
                f"mas o nome do arquivo indica placa '{plate_file}'.",
            )
            item.warned_divergence = True

        if divergence:
            self.label_status.config(text=f"{len(self.items)} itens carregados – divergência neste item!")
            self.style.configure("Status.TLabel", foreground="red")
        else:
            self.label_status.config(text=f"{len(self.items)} itens carregados")
            fg_normal = "#000000" if self.theme.get() == "light" else "#f0f0f0"
            self.style.configure("Status.TLabel", foreground=fg_normal)

        self.last_effective_plate = effective_plate or None

    # ---------------- Navigation / save ----------------
    def save_current_plate(self):
        if not self.items:
            return

        item = self.items[self.current_index]
        text = self.entry_plate.get().strip()

        if text:
            item.new_plate = text
        else:
            item.new_plate = item.plate

        if item.json_data is None:
            path = item.paths["json"]
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read()
                item.json_data = json.loads(raw)
            except Exception:
                item.json_data = None
                item.json_plate = None

        if item.json_data is not None:
            self.update_plate_in_json(item.json_data, item.new_plate)
            item.json_plate = self.get_first_plate_from_json(item.json_data)
            self.refresh_json_view()
            self.update_comparison_status(item)

    def go_back(self):
        if not self.items:
            return
        if self.current_index > 0:
            self.current_index -= 1
            self.show_current_item()
        else:
            messagebox.showinfo("Aviso", "Você já está no primeiro item.")

    def next_save(self):
        if not self.items:
            return
        item = self.items[self.current_index]
        self.save_current_plate()
        self.persist_item(item, classification="tratado")
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_current_item()
        else:
            messagebox.showinfo("Fim", "Você já está no último item.")

    def next_keep(self):
        if not self.items:
            return
        self.save_current_plate()
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_current_item()
        else:
            messagebox.showinfo("Fim", "Você já está no último item.")

    def mark_inelegivel_and_next(self):
        if not self.items:
            return
        item = self.items[self.current_index]
        item.is_inelegivel = True
        self.save_current_plate()
        self.persist_item(item, classification="inelegivel")
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_current_item()
        else:
            messagebox.showinfo("Fim", "Você já está no último item.")

    # ---------------- Persist ----------------
    def persist_item(self, item: DatasetItem, classification: str):
        if not self.root_dir:
            return
        if classification not in ("tratado", "inelegivel"):
            return

        self.ensure_output_dirs()

        if classification == "tratado":
            json_out = self.tratado_json_dir
            img_out = self.tratado_img_dir
            txt_out = self.tratado_txt_dir
        else:
            json_out = self.inelegivel_json_dir
            img_out = self.inelegivel_img_dir
            txt_out = self.inelegivel_txt_dir

        new_plate = (item.new_plate or item.plate).strip()
        if item.suffix:
            new_base = f"{new_plate}_{item.suffix}"
        else:
            new_base = new_plate

        dest_json = os.path.join(json_out, new_base + ".json")
        img_ext = os.path.splitext(item.paths["jpg"])[1]
        dest_jpg = os.path.join(img_out, new_base + img_ext)
        dest_txt = os.path.join(txt_out, new_base + ".txt")

        os.makedirs(json_out, exist_ok=True)
        os.makedirs(img_out, exist_ok=True)
        os.makedirs(txt_out, exist_ok=True)

        try:
            if item.json_data is not None:
                with open(dest_json, "w", encoding="utf-8") as f:
                    json.dump(item.json_data, f, indent=2, ensure_ascii=False)
            else:
                shutil.copy2(item.paths["json"], dest_json)
        except Exception as e:
            messagebox.showwarning("Aviso", f"Falha ao salvar JSON tratado: {e}")

        try:
            src_jpg = item.paths["jpg"]
            if os.path.abspath(src_jpg) != os.path.abspath(dest_jpg):
                if os.path.exists(dest_jpg):
                    os.remove(dest_jpg)
                shutil.move(src_jpg, dest_jpg)
        except Exception as e:
            messagebox.showwarning("Aviso", f"Falha ao mover imagem: {e}")

        try:
            src_txt = item.paths["txt"]
            if os.path.abspath(src_txt) != os.path.abspath(dest_txt):
                if os.path.exists(dest_txt):
                    os.remove(dest_txt)
                shutil.move(src_txt, dest_txt)
        except Exception as e:
            messagebox.showwarning("Aviso", f"Falha ao mover TXT: {e}")

        item.paths["json"] = dest_json
        item.paths["jpg"] = dest_jpg
        item.paths["txt"] = dest_txt
        item.location = classification
        item.processed = True

    # ---------------- Export info ----------------
    def export_dataset(self):
        messagebox.showinfo(
            "Informação",
            "As alterações são aplicadas em TEMPO REAL.\n\n"
            "Atalhos:\n"
            "  ↑  → salvar / tratar e ir para o próximo\n"
            "  ↓  → salvar como inelegível e ir para o próximo\n"
            "  ←  → voltar para o item anterior\n\n"
            "Cores na parte de baixo:\n"
            "  Vermelho → divergência entre nome do arquivo e plate do JSON\n"
            "  Amarelo  → sem divergência, mas placa diferente da foto anterior\n"
            "  Verde    → consistente com JSON e igual à placa anterior\n",
        )


if __name__ == "__main__":
    app = DatasetCleanerApp()
    app.mainloop()
