#!/usr/bin/env python3
"""
WarLabs — Gestor de laboratorios (interfaz gráfica)
Requiere: pip install customtkinter

La lógica de labs y Docker vive en warlabs_core.py, compartida con la CLI.
"""

from __future__ import annotations

import argparse
import re
import queue
import sys
import threading
import time
import tkinter as tk
import tkinter.font as _tkfont
import webbrowser
from pathlib import Path

import customtkinter as ctk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from warlabs_core import (  # noqa: E402
    Lab,
    build_image,
    check_flag,
    container_status,
    discover_labs,
    is_solved,
    port_conflicts,
    remove_container,
    reset_progress,
    run_command,
    snapshot,
    snapshot_error,
    start_container,
    stop_container,
    strip_md,
    submit_flag,
)

# ── Constantes ────────────────────────────────────────────────────────────────
STATUS_POLL_INTERVAL = 5     # segundos entre cada actualización de estado
SEARCH_DEBOUNCE_MS = 200     # evita reconstruir la lista en cada tecla
PROJECT_URL = "https://github.com/Sn0wBaall/WarLabs"

# ── Fuente ────────────────────────────────────────────────────────────────────
def _resolve_font():
    """Usa Hack Nerd Font si está disponible, si no Courier New."""
    try:
        root = tk.Tk()
        root.withdraw()
        families = _tkfont.families(root)
        root.destroy()
        for name in ("Hack Nerd Font", "Hack Nerd Font Mono", "Hack"):
            if name in families:
                return name
    except Exception:
        pass
    return "Courier New"


MONO = _resolve_font()

# ── Tema ──────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

COLORS = {
    "bg":        "#0b1016",
    "surface":   "#151c24",
    "surface2":  "#202a35",
    "border":    "#344252",
    "green":     "#3fb950",
    "green_dim": "#173321",
    "cyan":      "#8ac8ff",
    "purple":    "#bc8cff",
    "yellow":    "#f0c35e",
    "red":       "#f85149",
    "red_dim":   "#3b2427",
    "text":      "#f1f5f9",
    "muted":     "#a9b7c6",
}

BADGE = {
    "Fácil":   (COLORS["green"], COLORS["green_dim"]),
    "Medio":   (COLORS["yellow"], "#37301b"),
    "Difícil": (COLORS["red"], COLORS["red_dim"]),
}


# ── Componentes UI ────────────────────────────────────────────────────────────

class StatusDot(ctk.CTkLabel):
    def __init__(self, parent, status="stopped", **kwargs):
        super().__init__(parent, text=self._status_text(status), text_color=self._color(status),
                         font=ctk.CTkFont(size=11, weight="bold"), **kwargs)
        self._status = status

    @staticmethod
    def _status_text(status):
        return {"running": "● Activo", "paused": "● Pausado",
                "exited": "● Finalizado", "unknown": "? Sin datos"}.get(
                    status, "○ Detenido")

    @staticmethod
    def _color(status):
        return {"running": COLORS["green"],
                "paused": COLORS["yellow"],
                "unknown": COLORS["yellow"],
                "exited": COLORS["yellow"]}.get(status, COLORS["muted"])

    def set_status(self, status):
        self._status = status
        self.configure(text=self._status_text(status), text_color=self._color(status))


class NivelBadge(ctk.CTkLabel):
    def __init__(self, parent, nivel, **kwargs):
        fg, bg = BADGE.get(nivel, (COLORS["muted"], COLORS["surface2"]))
        super().__init__(
            parent, text=nivel,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=fg, fg_color=bg, corner_radius=7, padx=10, pady=3,
            **kwargs
        )


class ConfirmDialog(ctk.CTkToplevel):
    """Diálogo de confirmación con estética consistente con WarLabs."""

    def __init__(self, parent, title: str, message: str, on_confirm,
                 confirm_text="■  Detener"):
        super().__init__(parent)
        self.on_confirm = on_confirm

        self.title("")
        self.resizable(False, False)
        self.configure(fg_color=COLORS["bg"])
        self.overrideredirect(True)

        outer = ctk.CTkFrame(
            self, fg_color=COLORS["surface"], border_color=COLORS["red"],
            border_width=1, corner_radius=12,
        )
        outer.pack(padx=0, pady=0)

        title_bar = ctk.CTkFrame(outer, fg_color=COLORS["surface2"], corner_radius=0, height=36)
        title_bar.pack(fill="x", padx=0, pady=0)
        title_bar.pack_propagate(False)

        ctk.CTkLabel(
            title_bar, text=f"  ⚠  {title}",
            font=ctk.CTkFont(family=MONO, size=12, weight="bold"),
            text_color=COLORS["red"], anchor="w",
        ).pack(side="left", padx=12, pady=8)

        body = ctk.CTkFrame(outer, fg_color="transparent")
        body.pack(padx=24, pady=(16, 8))

        ctk.CTkLabel(
            body, text=message,
            font=ctk.CTkFont(family=MONO, size=12),
            text_color=COLORS["text"], justify="center", wraplength=320,
        ).pack(pady=(0, 20))

        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack()

        cancel_button = ctk.CTkButton(
            btn_row, text="Cancelar", font=ctk.CTkFont(size=12),
            fg_color=COLORS["surface2"], hover_color=COLORS["border"],
            text_color=COLORS["muted"], border_color=COLORS["border"],
            border_width=1, corner_radius=8, width=110, height=36, command=self._cancel,
        )
        cancel_button.pack(side="left", padx=(0, 10))

        confirm_button = ctk.CTkButton(
            btn_row, text=confirm_text, font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLORS["red_dim"], hover_color="#5a2020",
            text_color=COLORS["red"], border_color=COLORS["red"],
            border_width=1, corner_radius=8, width=150, height=36, command=self._confirm,
        )
        confirm_button.pack(side="left")
        parent._keyboard_button(cancel_button)
        parent._keyboard_button(confirm_button)

        self.bind("<Escape>", lambda e: self._cancel())

        self.update_idletasks()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        dw, dh = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{px + (pw - dw)//2}+{py + (ph - dh)//2}")

        self.lift()
        self.grab_set()
        cancel_button._canvas.focus_set()

    def _confirm(self):
        self.grab_release()
        self.destroy()
        self.on_confirm()

    def _cancel(self):
        self.grab_release()
        self.destroy()
        self.master.focus_set()


class FlagDialog(ctk.CTkToplevel):
    def __init__(self, parent, lab: Lab, on_result):
        super().__init__(parent, fg_color=COLORS["surface"])
        self.lab = lab
        self.on_result = on_result
        self.title(f"Entregar flag · {lab.name}")
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda e: self._close())

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=22)
        ctk.CTkLabel(
            body, text="ENTREGA DE FLAG", font=ctk.CTkFont(family=MONO, size=11, weight="bold"),
            text_color=COLORS["green"], anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            body, text=f"Entregar flag de {lab.name}",
            font=ctk.CTkFont(size=20, weight="bold"), text_color=COLORS["text"],
            anchor="w",
        ).pack(fill="x", pady=(6, 2))
        ctk.CTkLabel(
            body, text="Pega la flag que encontraste en el laboratorio.",
            font=ctk.CTkFont(size=12), text_color=COLORS["muted"], anchor="w",
        ).pack(fill="x", pady=(0, 20))
        ctk.CTkLabel(
            body, text="Flag", font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLORS["text"], anchor="w",
        ).pack(fill="x", pady=(0, 6))
        self.entry = ctk.CTkEntry(
            body, placeholder_text="FLAG{...}", width=380, height=40,
            font=ctk.CTkFont(family=MONO, size=14),
            fg_color=COLORS["surface2"], text_color=COLORS["text"],
            border_color=COLORS["border"], corner_radius=9,
        )
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", lambda e: self._submit())
        self.feedback = ctk.CTkLabel(
            body, text="", font=ctk.CTkFont(size=12), text_color=COLORS["red"],
            anchor="w", justify="left", wraplength=380,
        )
        self.feedback.pack(fill="x", pady=(8, 12))

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(anchor="e")
        cancel = ctk.CTkButton(
            buttons, text="Cancelar", command=self._close, width=100, height=36,
            fg_color=COLORS["surface2"], hover_color=COLORS["border"],
            text_color=COLORS["text"], border_color=COLORS["border"],
            border_width=1, corner_radius=9,
        )
        cancel.pack(side="left", padx=(0, 8))
        submit = ctk.CTkButton(
            buttons, text="Entregar flag", command=self._submit, width=140, height=36,
            fg_color=COLORS["green_dim"], hover_color="#255c30",
            text_color=COLORS["green"], border_color=COLORS["green"],
            border_width=1, corner_radius=9,
        )
        submit.pack(side="left")
        parent._keyboard_button(cancel)
        parent._keyboard_button(submit)

        self.update_idletasks()
        self.geometry(f"+{parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2}"
                      f"+{parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2}")
        self.grab_set()
        self.entry.focus_set()

    def _submit(self):
        result = submit_flag(self.lab, self.entry.get())
        self.on_result(result)
        if result.accepted and result.saved:
            self._close()
            return
        message = {
            "empty": "Introduce una flag antes de entregarla.",
            "wrong": "La flag no coincide. Comprueba lo que copiaste y vuelve a intentarlo.",
        }.get(result.state, result.detail if not result.accepted else
              "Flag correcta, pero no se guardó el progreso. Revisa los permisos y vuelve a intentarlo.")
        self.feedback.configure(text=message)
        self.entry.configure(border_color=COLORS["red"])
        self.entry.focus_set()

    def _close(self):
        self.grab_release()
        self.destroy()
        self.master.focus_set()


class LabCard(ctk.CTkFrame):
    def __init__(self, parent, lab: Lab, on_select, **kwargs):
        super().__init__(
            parent, fg_color=COLORS["surface2"], border_color=COLORS["border"],
            border_width=1, corner_radius=12, **kwargs
        )
        self.lab = lab
        self.on_select = on_select
        self._build()
        self.bind("<Button-1>", self._click)
        for w in self.winfo_children():
            w.bind("<Button-1>", self._click)

    def _build(self):
        self.columnconfigure(0, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        top.columnconfigure(0, weight=1)

        name_box = ctk.CTkFrame(top, fg_color="transparent")
        name_box.grid(row=0, column=0, sticky="w")
        name_box.columnconfigure(0, weight=0)

        ctk.CTkLabel(
            name_box, text=self.lab.name,
            font=ctk.CTkFont(family=MONO, size=15, weight="bold"),
            text_color=COLORS["text"], anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if self.lab.flag:
            flag = ctk.CTkLabel(
                name_box, text="⚑", font=ctk.CTkFont(size=12),
                text_color=COLORS["yellow"], anchor="w",
            )
            flag.grid(row=0, column=1, padx=(6, 0))
            flag.bind("<Button-1>", self._click)

        # ✓ de superado: lo que se entrega con `warlabs solve`, guardado en disco.
        if is_solved(self.lab.name):
            done = ctk.CTkLabel(
                name_box, text="✓", font=ctk.CTkFont(family=MONO, size=13, weight="bold"),
                text_color=COLORS["green"], anchor="w",
            )
            done.grid(row=0, column=2, padx=(6, 0))
            done.bind("<Button-1>", self._click)

        self.dot = StatusDot(top, status="stopped")
        self.dot.grid(row=1, column=0, sticky="w", pady=(8, 0))
        NivelBadge(top, self.lab.level).grid(row=1, column=1, sticky="e", pady=(8, 0))

        desc = ctk.CTkLabel(
            self, text=strip_md(self.lab.desc),
            font=ctk.CTkFont(size=12), text_color=COLORS["muted"],
            justify="left", anchor="w", wraplength=240,
        )
        desc.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 4))
        desc.bind("<Button-1>", self._click)

        # Un botón nativo permite seleccionar la tarjeta también con Tab y Enter.
        details = tk.Button(
            self, text="Ver detalles  →", command=self._click,
            bg=COLORS["surface2"], fg=COLORS["cyan"],
            activebackground=COLORS["surface2"], activeforeground=COLORS["text"],
            font=(MONO, 10, "bold"), bd=0, relief="flat", cursor="hand2",
            highlightthickness=2, highlightcolor=COLORS["cyan"],
            highlightbackground=COLORS["surface2"], anchor="w",
        )
        details.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 12))

    def _click(self, event=None):
        self.on_select(self)

    def set_selected(self, val: bool):
        self.configure(
            border_color=COLORS["cyan"] if val else COLORS["border"],
            border_width=2 if val else 1,
        )

    def set_status(self, status: str) -> None:
        """Aplica un estado ya conocido (sin llamar a docker)."""
        # `?` cuando no se pudo preguntar a Docker: un punto apagado diría
        # "parado", que es una conclusión, no un dato.
        self.dot.set_status(status)


# ── Ventana principal ─────────────────────────────────────────────────────────

class WarLabsApp(ctk.CTk):
    def __init__(self, debug: bool = False):
        super().__init__()
        self.debug = debug
        self.title("WarLabs")
        self.geometry("1180x780")
        self.minsize(820, 600)
        self.configure(fg_color=COLORS["bg"])

        self.labs = discover_labs()
        self.cards: list[LabCard] = []
        self.selected_card: LabCard | None = None
        self._busy: set[str] = set()        # labs con una acción en curso
        self._search_job = None
        self._closing = False
        self._log_lock = threading.Lock()
        self._log_pending: list[tuple[str, str, str | None]] = []
        self._log_scheduled = False
        self._ui_queue = queue.Queue()
        self._snap = {}
        self._status_ready = False

        self._build_layout()
        self._populate_labs()
        self._start_status_loop()
        self.after(40, self._drain_ui_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_layout(self):
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=1)

        self._build_header()
        self._build_sidebar()
        self._build_main()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=COLORS["surface"], corner_radius=0,
                            border_width=0, height=68)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")
        hdr.columnconfigure(1, weight=1)
        hdr.grid_propagate(False)

        ctk.CTkLabel(
            hdr, text="⬡  WarLabs",
            font=ctk.CTkFont(family=MONO, size=21, weight="bold"),
            text_color=COLORS["green"],
        ).grid(row=0, column=0, padx=24, pady=18, sticky="w")

        right = ctk.CTkFrame(hdr, fg_color="transparent")
        right.grid(row=0, column=2, padx=24, sticky="e")

        # El icono oficial se guarda localmente: el botón funciona sin conexión.
        self.github_icon = tk.PhotoImage(file=Path(__file__).resolve().parent / "assets/github-mark.png")
        github_frame = ctk.CTkFrame(
            right, fg_color=COLORS["surface2"], corner_radius=9,
            border_color=COLORS["border"], border_width=1,
        )
        github_frame.pack(side="right", padx=(10, 0))
        github = tk.Button(
            github_frame, text=" GitHub", image=self.github_icon, compound="left",
            font=ctk.CTkFont(size=12), bg=COLORS["surface2"], fg=COLORS["text"],
            activebackground=COLORS["border"], activeforeground=COLORS["text"],
            highlightthickness=0, relief="flat", bd=0, cursor="hand2",
            padx=10, pady=3,
            command=lambda: webbrowser.open(PROJECT_URL),
        )
        github.pack(padx=2, pady=2)
        github.bind("<Enter>", lambda e: github.configure(bg=COLORS["border"]))
        github.bind("<Leave>", lambda e: github.configure(bg=COLORS["surface2"]))
        github.bind("<FocusIn>",
                    lambda e: github_frame.configure(border_color=COLORS["cyan"]))
        github.bind("<FocusOut>",
                    lambda e: github_frame.configure(border_color=COLORS["border"]))
        github.bind("<Return>", lambda e: github.invoke())

        # Limpiar el progreso guardado: los ✓ se releen de ~/.warlabs_solved.json,
        # así que hay que repintar las tarjetas después de borrarlo.
        self.btn_clear_progress = ctk.CTkButton(
            right, text="↺  Limpiar progreso", font=ctk.CTkFont(size=12),
            fg_color=COLORS["surface2"], hover_color=COLORS["border"],
            text_color=COLORS["muted"], border_color=COLORS["border"], border_width=1,
            corner_radius=9, width=160, height=36, command=self._confirm_clear_progress,
        )
        self.btn_clear_progress.pack(side="right", padx=(10, 0))
        self._keyboard_button(self.btn_clear_progress)

        self.btn_stop_all = ctk.CTkButton(
            right, text="■  Detener todos", font=ctk.CTkFont(size=12),
            fg_color=COLORS["red_dim"], hover_color="#5a2020",
            text_color=COLORS["red"], border_color=COLORS["red"], border_width=1,
            corner_radius=9, width=140, height=36, command=self._confirm_stop_all,
        )
        self.btn_stop_all.pack(side="right", padx=(10, 0))
        self._keyboard_button(self.btn_stop_all)

        self.global_status = ctk.CTkLabel(
            right, text="", font=ctk.CTkFont(size=12), text_color=COLORS["muted"],
        )
        self.global_status.pack(side="right")

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, fg_color=COLORS["surface"], corner_radius=0,
                                    border_width=0, width=310)
        self.sidebar.grid(row=1, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.columnconfigure(0, weight=1)
        self.sidebar.rowconfigure(2, weight=1)

        heading = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        heading.grid(row=0, column=0, sticky="ew", padx=20, pady=(22, 12))
        ctk.CTkLabel(
            heading, text="Laboratorios",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=COLORS["text"], anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            heading, text="Explora y practica en tu entorno",
            font=ctk.CTkFont(size=12), text_color=COLORS["muted"], anchor="w",
        ).pack(fill="x", pady=(2, 0))

        top_bar = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        top_bar.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 12))
        top_bar.columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar, text="Buscar", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["muted"], anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 5))
        ctk.CTkLabel(
            top_bar, text="Nivel", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["muted"], anchor="w",
        ).grid(row=0, column=1, sticky="w", pady=(0, 5))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", self._on_search_change)
        entry = ctk.CTkEntry(
            top_bar, placeholder_text="Buscar laboratorio…",
            textvariable=self.search_var, fg_color=COLORS["surface2"],
            border_color=COLORS["border"], text_color=COLORS["text"],
            placeholder_text_color=COLORS["muted"], corner_radius=8,
            font=ctk.CTkFont(size=13), height=36,
        )
        entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        entry.bind("<Escape>", lambda e: self.search_var.set(""))

        filter_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        filter_frame.grid(row=1, column=1, sticky="e")

        self.nivel_var = ctk.StringVar(value="Todos")
        # un único disparador para buscador y filtro: así no se puebla dos veces
        self.nivel_var.trace_add("write", self._on_search_change)
        self._build_nivel_dropdown(filter_frame)

        self.lab_scroll = ctk.CTkScrollableFrame(
            self.sidebar, fg_color="transparent",
            scrollbar_button_color=COLORS["border"],
            label_text="", label_fg_color="transparent",
        )
        self.lab_scroll.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.lab_scroll.columnconfigure(0, weight=1)

        try:
            self.lab_scroll._label.grid_remove()
        except Exception:
            pass

    def _build_nivel_dropdown(self, parent):
        outline = ctk.CTkFrame(
            parent, fg_color=COLORS["surface2"], border_color=COLORS["border"],
            border_width=1, corner_radius=10,
        )
        outline.pack()
        filter_box = ctk.CTkOptionMenu(
            outline, variable=self.nivel_var, values=["Todos", "Fácil", "Medio", "Difícil"],
            width=98, height=34, corner_radius=8,
            fg_color=COLORS["surface2"], button_color=COLORS["surface2"],
            button_hover_color=COLORS["border"], text_color=COLORS["text"],
            dropdown_fg_color=COLORS["surface2"],
            dropdown_hover_color=COLORS["border"],
            dropdown_text_color=COLORS["text"],
            font=ctk.CTkFont(size=12), dropdown_font=ctk.CTkFont(size=12),
            command=lambda _: self.after_idle(self.focus_set),
        )
        filter_box.pack(padx=1, pady=1)
        filter_box._canvas.configure(takefocus=1)
        filter_box._canvas.bind("<FocusIn>",
                                lambda e: outline.configure(border_color=COLORS["cyan"]))
        filter_box._canvas.bind("<FocusOut>",
                                lambda e: outline.configure(border_color=COLORS["border"]))
        filter_box._canvas.bind("<Return>", lambda e: filter_box._clicked())
        filter_box._canvas.bind("<space>", lambda e: filter_box._clicked())

    def _build_main(self):
        self.main = ctk.CTkScrollableFrame(
            self, fg_color=COLORS["bg"], corner_radius=0,
            scrollbar_button_color=COLORS["border"],
        )
        self.main.grid(row=1, column=1, sticky="nsew")
        self.main.columnconfigure(0, weight=1)

        self.info_panel = ctk.CTkFrame(
            self.main, fg_color=COLORS["surface"], border_color=COLORS["border"],
            border_width=1, corner_radius=14,
        )
        self.info_panel.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 12))
        self.info_panel.columnconfigure(1, weight=1)
        self._build_placeholder_info()

        self.tabs = ctk.CTkTabview(
            self.main, fg_color=COLORS["surface"],
            segmented_button_fg_color=COLORS["surface2"],
            segmented_button_selected_color=COLORS["border"],
            segmented_button_selected_hover_color=COLORS["border"],
            segmented_button_unselected_color=COLORS["surface2"],
            segmented_button_unselected_hover_color=COLORS["border"],
            text_color=COLORS["text"], border_color=COLORS["border"],
            border_width=1, corner_radius=14, height=420,
        )
        self.tabs.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))
        self.tabs.add("  Terminal  ")
        self.tabs.add("  README  ")
        for button in self.tabs._segmented_button._buttons_dict.values():
            self._keyboard_button(button)

        self.log_box = ctk.CTkTextbox(
            self.tabs.tab("  Terminal  "), fg_color=COLORS["bg"],
            text_color=COLORS["green"], font=ctk.CTkFont(family=MONO, size=13),
            border_width=0, corner_radius=8, wrap="word", state="disabled",
        )
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)
        self.log_box.tag_config("error", foreground=COLORS["red"])
        self.log_box.tag_config("dim", foreground=COLORS["muted"])
        self.log_box.tag_config("ok", foreground=COLORS["green"])

        self.tabs.tab("  README  ").configure(fg_color=COLORS["bg"])

        self.readme_box = tk.Text(
            self.tabs.tab("  README  "), bg=COLORS["bg"], fg=COLORS["text"],
            font=(MONO, 13), bd=0, relief="flat", highlightthickness=0,
            wrap="word", state="disabled", padx=16, pady=12, cursor="arrow",
            insertbackground=COLORS["bg"], selectbackground=COLORS["surface2"],
            selectforeground=COLORS["text"],
        )
        self.readme_box.pack(fill="both", expand=True, padx=0, pady=0)

        self._bind_zoom(self.readme_box, self._zoom_readme)
        self._bind_zoom(self.log_box, self._zoom_log)

        self._readme_font_size = 13
        self._log_font_size = 13
        self._apply_readme_tags()
        self._log("WarLabs iniciado. Selecciona un laboratorio.")

    def _bind_zoom(self, widget, handler):
        """Ctrl+± / Ctrl+rueda para el zoom de un widget de texto."""
        for seq, delta in [
            ("<Control-Shift-equal>", +1), ("<Control-Shift-plus>", +1),
            ("<Control-plus>", +1), ("<Control-KP_Add>", +1),
            ("<Control-minus>", -1), ("<Control-KP_Subtract>", -1),
        ]:
            widget.bind(seq, lambda e, d=delta: (handler(d), "break")[1])
        widget.bind("<Control-0>", lambda e: (handler(0), "break")[1])

        def _wheel(e):
            handler(+1 if (e.num == 4 or e.delta > 0) else -1)
            return "break"

        widget.bind("<Control-MouseWheel>", _wheel)
        widget.bind("<Control-Button-4>", _wheel)
        widget.bind("<Control-Button-5>", _wheel)

    # ── Panel de información ──────────────────────────────────────────────────

    def _build_placeholder_info(self):
        for w in self.info_panel.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.info_panel, text="TU ESPACIO DE PRÁCTICA",
            font=ctk.CTkFont(family=MONO, size=11, weight="bold"),
            text_color=COLORS["green"],
        ).pack(pady=(26, 6))
        ctk.CTkLabel(
            self.info_panel, text="Elige un laboratorio para empezar",
            font=ctk.CTkFont(size=19, weight="bold"), text_color=COLORS["text"],
        ).pack(pady=(0, 6))
        ctk.CTkLabel(
            self.info_panel, text="Consulta el objetivo, ejecuta el entorno y sigue tu progreso.",
            font=ctk.CTkFont(size=12), text_color=COLORS["muted"],
            wraplength=420,
        ).pack(pady=(0, 26))

    def _build_lab_info(self, lab: Lab):
        for w in self.info_panel.winfo_children():
            w.destroy()

        self.info_panel.columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self.info_panel, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 10))
        header.columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header, text=lab.name,
            font=ctk.CTkFont(family=MONO, size=21, weight="bold"),
            text_color=COLORS["text"], anchor="w",
        ).grid(row=0, column=0, sticky="w")
        NivelBadge(header, lab.level).grid(row=0, column=1, padx=(10, 0))

        ctk.CTkLabel(
            header, text=lab.image, font=ctk.CTkFont(family=MONO, size=11),
            text_color=COLORS["muted"], anchor="w",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        if lab.objective:
            ctk.CTkLabel(
                self.info_panel, text=f"Objetivo: {strip_md(lab.objective)}",
                font=ctk.CTkFont(size=13, weight="bold"), text_color=COLORS["purple"],
                anchor="w", justify="left", wraplength=400,
            ).grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 8))

        ctk.CTkLabel(
            self.info_panel, text=strip_md(lab.desc),
            font=ctk.CTkFont(size=12), text_color=COLORS["muted"],
            anchor="w", justify="left", wraplength=400,
        ).grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 12))

        # ── Avisos del run.sh ────────────────────────────────────────────────
        warnings = lab.warnings()
        if warnings:
            warn = ctk.CTkLabel(
                self.info_panel, text="⚠ " + " ".join(warnings),
                font=ctk.CTkFont(size=11), text_color=COLORS["yellow"],
                anchor="w", justify="left", wraplength=400,
            )
            warn.grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 10))

        # ── Botones ───────────────────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(self.info_panel, fg_color="transparent")
        btn_frame.grid(row=5, column=0, sticky="w", padx=22, pady=(0, 10))

        self.btn_launch = self._action_button(
            btn_frame, "▶  Lanzar", COLORS["green"], COLORS["green_dim"], "#255c30",
            lambda: self._launch_lab(lab), width=110)
        self.btn_stop = self._action_button(
            btn_frame, "■  Detener", COLORS["red"], COLORS["red_dim"], "#5a2020",
            lambda: self._confirm_stop(lab), width=110)
        self.btn_restart = self._action_button(
            btn_frame, "⟳  Reiniciar", COLORS["cyan"], COLORS["surface2"],
            COLORS["border"], lambda: self._restart_lab(lab), width=120)
        self.btn_check = None
        if self.debug:
            self.btn_check = self._action_button(
                btn_frame, "⚑  Verificar flag", COLORS["yellow"], COLORS["surface2"],
                COLORS["border"], lambda: self._check_flag(lab), width=140)
        self.btn_submit = self._action_button(
            btn_frame, "✓  Entregar flag", COLORS["green"], COLORS["surface2"],
            COLORS["border"], lambda: self._submit_flag(lab), width=140)

        for col, btn in enumerate((self.btn_launch, self.btn_stop, self.btn_restart)):
            btn.grid(row=0, column=col, padx=(0, 8), pady=(0, 8))
        self.btn_submit.grid(row=1, column=0, columnspan=2, sticky="w", padx=(0, 8))
        if self.btn_check is not None:
            self.btn_check.grid(row=1, column=2, sticky="w")

        self.flag_result = ctk.CTkLabel(
            self.info_panel, text="", font=ctk.CTkFont(size=12),
            text_color=COLORS["muted"], anchor="w", justify="left", wraplength=400,
        )
        self.flag_result.grid(row=6, column=0, sticky="ew", padx=22, pady=(0, 14))

        self._update_buttons(lab, container_status(lab, self._snap)
                             if self._status_ready else "unknown")

    def _action_button(self, parent, text, fg, bg, hover, command, width=110):
        button = ctk.CTkButton(
            parent, text=text, font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=bg, hover_color=hover, text_color=fg, border_color=fg,
            border_width=1, corner_radius=9, width=width, height=36, command=command,
        )
        self._keyboard_button(button)
        return button

    @staticmethod
    def _keyboard_button(button):
        """Los botones CTk no entran en el orden de Tab ni responden a Enter."""
        button._canvas.configure(takefocus=1)
        border = button.cget("border_color")
        button._canvas.bind("<FocusIn>",
                            lambda e: button.configure(border_color=COLORS["cyan"]))
        button._canvas.bind("<FocusOut>",
                            lambda e: button.configure(border_color=border))
        button._canvas.bind("<Return>", lambda e: button.invoke())
        button._canvas.bind("<space>", lambda e: button.invoke())

    def _update_buttons(self, lab: Lab, status: str):
        """Los botones reflejan el estado real del lab."""
        if not hasattr(self, "btn_launch"):
            return
        running = status == "running"
        busy = lab.name in self._busy
        self.btn_launch.configure(state="disabled" if (running or busy) else "normal")
        self.btn_stop.configure(state="disabled" if (not running or busy) else "normal")
        self.btn_restart.configure(state="disabled" if busy else "normal")
        if self.btn_check is not None:
            self.btn_check.configure(state="disabled" if (busy or not lab.flag) else "normal")
        self.btn_submit.configure(state="disabled" if (busy or not lab.flag) else "normal")

    # ── Poblar / filtrar labs ────────────────────────────────────────────────

    def _populate_labs(self):
        selected_name = self.selected_card.lab.name if self.selected_card else None
        for w in self.lab_scroll.winfo_children():
            w.destroy()
        self.cards.clear()
        self.selected_card = None

        query = self.search_var.get().strip().lower()
        nivel = self.nivel_var.get()

        filtered = [
            l for l in self.labs
            if (not query or query in l.name.lower() or query in strip_md(l.desc).lower()
                or query in strip_md(l.objective).lower())
            and (nivel == "Todos" or l.level == nivel)
        ]

        if not filtered:
            ctk.CTkLabel(
                self.lab_scroll, text="No hay laboratorios con estos filtros.\n"
                                      "Prueba otra búsqueda o elige «Todos».",
                text_color=COLORS["muted"], font=ctk.CTkFont(size=12),
                wraplength=240,
            ).pack(pady=20)
            self._update_global_status(self._snap)
            return

        for lab in filtered:
            card = LabCard(self.lab_scroll, lab, on_select=self._select_card)
            card.pack(fill="x", padx=4, pady=4)
            self.cards.append(card)
            if lab.name == selected_name:
                self.selected_card = card
                card.set_selected(True)

        for card in self.cards:
            card.set_status(container_status(card.lab, self._snap)
                            if self._status_ready else "unknown")

        self._update_global_status(self._snap)

    def _update_global_status(self, snap):
        """Cabecera y botón "Detener todos".

        El recuento de activos va sobre TODOS los labs, no solo los visibles:
        si filtras a un nivel, "Detener todos" debe seguir viendo lo que haya en
        marcha, no solo lo que aparece en la lista.
        """
        running = ([l for l in self.labs if container_status(l, snap) == "running"]
                   if self._status_ready else [])
        activo = "activo" if len(running) == 1 else "activos"

        error = snapshot_error()
        if not self._status_ready:
            self.global_status.configure(text="Comprobando Docker…",
                                         text_color=COLORS["muted"])
        elif error:
            # Un contador a cero cuando no hemos podido preguntar es una
            # conclusión falsa: se dice lo que pasa y por qué.
            self.global_status.configure(text="Docker no disponible")
            self.global_status.configure(text_color=COLORS["yellow"])
        else:
            self.global_status.configure(
                text=f"{len(self.cards)} labs  •  {len(running)} {activo}",
                text_color=COLORS["muted"])
        self.btn_stop_all.configure(state="normal" if running else "disabled")

    def _on_search_change(self, *_):
        """Debounce: una búsqueda por Escritura, no una por tecla."""
        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(SEARCH_DEBOUNCE_MS, self._populate_labs)

    def _select_card(self, card: LabCard):
        if self.selected_card:
            try:
                self.selected_card.set_selected(False)
            except Exception:
                pass
        self.selected_card = card
        card.set_selected(True)
        self._build_lab_info(card.lab)
        self._clear_log()
        self._load_readme(card.lab)

    # ── Acciones Docker ───────────────────────────────────────────────────────

    def _start_worker(self, action, lab):
        def run():
            try:
                action(lab)
            except Exception as exc:
                self._log(f"[!] Error en {lab.name}: {exc}", error=True)
                self._ui_queue.put(lambda: self._recover_action(lab))
        threading.Thread(target=run, daemon=True).start()

    def _recover_action(self, lab):
        self._busy.discard(lab.name)
        if self.selected_card and self.selected_card.lab.name == lab.name:
            self._update_buttons(lab, "unknown")

    def _launch_lab(self, lab: Lab):
        if lab.name in self._busy:
            return
        self._busy.add(lab.name)
        self._update_buttons(lab, container_status(lab))
        self._log(f"\n[+] Lanzando {lab.name}...")
        self._start_worker(self._run_launch, lab)

    def _run_launch(self, lab: Lab):
        for warning in lab.warnings():
            self._log(f"[~] {warning}", error=False)

        conflicts = port_conflicts(lab.ports, ignore=lab.name)
        if conflicts:
            for _, owner in conflicts:
                self._log(f"[!] Un puerto necesario ya lo usa el contenedor '{owner}'.",
                          error=True)
            self._log("[!] Detén el otro lab y vuelve a intentarlo.", error=True)
            self._finish_action(lab)
            return

        # Build con salida en directo: en un Pi esto puede tardar minutos y
        # antes la GUI se quedaba congelada sin decir nada.
        def on_line(line: str):
            self._log(line, tag="dim", prefix="    ")

        result = build_image(lab, on_line)
        if not result.ok:
            self._log(f"[!] Error al construir la imagen {lab.image}", error=True)
            for line in result.output.splitlines()[-10:]:
                self._log(line, tag="dim", prefix="    ")
            self._finish_action(lab)
            return

        self._log(f"[+] Imagen {lab.image} construida.", tag="ok")

        ok, error = start_container(lab)
        if not ok:
            self._log(f"[!] Error al iniciar el contenedor:\n{error}", error=True)
            if "sysctl" in error.lower() or "is not allowed" in error:
                self._log("[!] Docker ha rechazado un --sysctl del run.sh.", error=True)
        else:
            self._log(f"[+] Laboratorio {lab.name} en ejecución.", tag="ok")
            self._ui_queue.put(lambda: self.tabs.set("  Terminal  "))

        self._finish_action(lab)

    def _restart_lab(self, lab: Lab):
        if lab.name in self._busy:
            return
        self._busy.add(lab.name)
        self._update_buttons(lab, container_status(lab))
        self._log(f"\n[~] Reiniciando {lab.name}...")
        self._start_worker(self._run_restart, lab)

    def _run_restart(self, lab: Lab):
        if container_status(lab) == "running":
            ok, error = stop_container(lab)
            if not ok:
                self._log(f"[!] {error}", error=True)
                self._finish_action(lab)
                return
            self._log("[+] Contenedor anterior detenido.")
        self._run_launch(lab)

    def _confirm_stop(self, lab: Lab):
        ConfirmDialog(
            parent=self,
            title="Detener laboratorio",
            message=f"¿Seguro que quieres detener\ny eliminar '{lab.name}'?\n\n"
                    f"Esta acción no se puede deshacer.",
            on_confirm=lambda: self._stop_lab(lab, confirm=False),
        )

    def _confirm_stop_all(self):
        snap = snapshot(force=True)
        running = [l for l in self.labs if container_status(l, snap) == "running"]
        if not running:
            self._log("[~] No hay laboratorios en ejecución.")
            return
        ConfirmDialog(
            parent=self,
            title="Detener todo",
            message=f"¿Detener y eliminar {len(running)} laboratorios?\n\n"
                    + "\n".join(f"· {lab.name}" for lab in running),
            on_confirm=self._stop_all,
            confirm_text="■  Detener todo",
        )

    def _confirm_clear_progress(self):
        """Diálogo para borrar el progreso de labs superados."""
        superados = [lab.name for lab in self.labs if is_solved(lab.name)]
        if not superados:
            self._log("[~] No hay ningún lab superado que limpiar.")
            return
        ConfirmDialog(
            parent=self,
            title="Limpiar progreso",
            message=f"¿Olvidar {len(superados)} lab(s) superados?\n\n"
                    + "\n".join(f"· {name}" for name in superados)
                    + "\n\nNo toca los contenedores, solo el registro.",
            on_confirm=self._clear_progress,
            confirm_text="↺  Limpiar",
        )

    def _clear_progress(self):
        cleared = reset_progress()
        if cleared:
            self._log(f"[+] Progreso olvidado: {', '.join(sorted(cleared))}.", tag="ok")
        else:
            self._log("[~] No había nada que limpiar.")
        # Los ✓ de las tarjetas salen del fichero borrado: hay que releerlo.
        self._populate_labs()

    def _stop_all(self):
        snap = snapshot(force=True)
        running = [l for l in self.labs if container_status(l, snap) == "running"]
        for lab in running:
            self._stop_lab(lab, confirm=False)

    def _stop_lab(self, lab: Lab, confirm: bool = True):
        if lab.name in self._busy:
            return
        if confirm:
            self._confirm_stop(lab)
            return
        self._busy.add(lab.name)
        self._update_buttons(lab, "running")
        self._log(f"\n[~] Deteniendo {lab.name}...")
        self._start_worker(self._run_stop, lab)

    def _run_stop(self, lab: Lab):
        ok, error = stop_container(lab)
        if ok:
            self._log(f"[+] Laboratorio {lab.name} detenido y eliminado.", tag="ok")
        else:
            self._log(f"[!] {error}", error=True)
        self._finish_action(lab)

    def _check_flag(self, lab: Lab):
        if lab.name in self._busy:
            return
        self._busy.add(lab.name)
        self._update_buttons(lab, container_status(lab))
        self._start_worker(self._run_check, lab)

    def _submit_flag(self, lab: Lab):
        FlagDialog(self, lab, lambda result: self._show_submit_result(lab, result))

    def _show_submit_result(self, lab: Lab, result):
        if result.accepted and result.saved:
            message = "¡Flag correcta! Progreso guardado."
            self._log(f"[✓] {lab.name}: {message}", tag="ok")
            self._populate_labs()
        elif result.accepted:
            message = "Flag correcta, pero no se pudo guardar el progreso."
            self._log(f"[!] {message}", error=True)
        else:
            message = result.detail
            self._log(f"[!] {message}", error=True)
        if self.selected_card and self.selected_card.lab.name == lab.name:
            self.flag_result.configure(text=message,
                text_color=COLORS["green"] if result.accepted and result.saved else COLORS["yellow"])

    def _run_check(self, lab: Lab):
        result = check_flag(lab)
        if result.solved:
            self._log(f"[✓] ¡Lab superado! Flag: {result.detail}", tag="ok")
        else:
            self._log(f"[~] {result.detail}")
        self._finish_action(lab)
        # el resumen va también junto a los botones
        self._ui_queue.put(lambda: self._show_flag_result(result)
                           if self.selected_card and self.selected_card.lab.name == lab.name
                           else None)

    def _show_flag_result(self, result):
        if not hasattr(self, "flag_result"):
            return
        self.flag_result.configure(
            text=f"✓ {result.detail}" if result.solved else result.detail,
            text_color=COLORS["green"] if result.solved else COLORS["muted"],
        )

    def _finish_action(self, lab: Lab):
        """Sale del estado 'ocupado', refresca estado y rehabilita botones."""
        snap = snapshot(force=True)
        def apply():
            self._busy.discard(lab.name)
            self._apply_statuses(snap)
        self._ui_queue.put(apply)

    # ── README ────────────────────────────────────────────────────────────────

    def _apply_readme_tags(self):
        s = self._readme_font_size
        self.readme_box.tag_configure("h1", font=(MONO, s + 8, "bold"),
                                      foreground=COLORS["cyan"], spacing1=12, spacing3=6)
        self.readme_box.tag_configure("h2", font=(MONO, s + 4, "bold"),
                                      foreground=COLORS["purple"], spacing1=10, spacing3=4)
        self.readme_box.tag_configure("h3", font=(MONO, s + 1, "bold"),
                                      foreground=COLORS["yellow"], spacing1=8, spacing3=2)
        self.readme_box.tag_configure("bold", font=(MONO, s, "bold"),
                                      foreground=COLORS["text"])
        self.readme_box.tag_configure("code", font=(MONO, s - 1), foreground=COLORS["green"],
                                      background=COLORS["surface2"])
        self.readme_box.tag_configure("codeblock", font=(MONO, s - 1),
                                      foreground=COLORS["green"],
                                      background=COLORS["surface2"],
                                      lmargin1=16, lmargin2=16, spacing1=2, spacing3=2)
        self.readme_box.tag_configure("bullet", font=(MONO, s), foreground=COLORS["cyan"],
                                      lmargin1=16, lmargin2=28)
        self.readme_box.tag_configure("muted", font=(MONO, s), foreground=COLORS["muted"])
        self.readme_box.tag_configure("hr", font=(MONO, s), foreground=COLORS["border"],
                                      spacing1=4, spacing3=4)
        self.readme_box.configure(font=(MONO, s))

    def _zoom_readme(self, delta):
        if delta == 0:
            self._readme_font_size = 13
        else:
            self._readme_font_size = max(8, min(28, self._readme_font_size + delta))
        self._apply_readme_tags()

    def _zoom_log(self, delta):
        if delta == 0:
            self._log_font_size = 13
        else:
            self._log_font_size = max(8, min(28, self._log_font_size + delta))
        self.log_box.configure(font=ctk.CTkFont(family=MONO, size=self._log_font_size))

    def _load_readme(self, lab: Lab):
        rb = self.readme_box
        rb.configure(state="normal")
        rb.delete("1.0", "end")

        if not (lab.readme and lab.readme.exists()):
            rb.insert("end", "Sin README disponible para este laboratorio.", "muted")
            rb.configure(state="disabled")
            return

        lines = lab.readme.read_text(encoding="utf-8", errors="replace").splitlines()
        in_code = False
        code_buf: list[str] = []

        for line in lines:
            if line.strip().startswith("```"):
                if not in_code:
                    in_code = True
                    code_buf = []
                else:
                    in_code = False
                    rb.insert("end", "\n".join(code_buf) + "\n", "codeblock")
                    rb.insert("end", "\n")
                continue
            if in_code:
                code_buf.append(line)
                continue

            if line.startswith("### "):
                rb.insert("end", line[4:] + "\n", "h3")
            elif line.startswith("## "):
                rb.insert("end", line[3:] + "\n", "h2")
            elif line.startswith("# "):
                rb.insert("end", line[2:] + "\n", "h1")
            elif re.match(r"^[-_*]{3,}$", line.strip()):
                rb.insert("end", "─" * 55 + "\n", "hr")
            elif re.match(r"^[-*+] ", line):
                rb.insert("end", "  • ", "bullet")
                self._insert_inline(rb, line[2:])
                rb.insert("end", "\n")
            elif line.strip() == "":
                rb.insert("end", "\n")
            else:
                self._insert_inline(rb, line)
                rb.insert("end", "\n")

        rb.configure(state="disabled")

    def _insert_inline(self, rb, text):
        """Procesa bold (**) e inline code (`) dentro de una línea."""
        for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*)", text):
            if part.startswith("`") and part.endswith("`"):
                rb.insert("end", part[1:-1], "code")
            elif part.startswith("**") and part.endswith("**"):
                rb.insert("end", part[2:-2], "bold")
            else:
                rb.insert("end", part)

    # ── Terminal log ──────────────────────────────────────────────────────────

    def _log(self, msg, error=False, tag=None, prefix="  "):
        """Escribe en el terminal siempre desde el hilo principal.

        El build puede soltar cientos de líneas seguidas; agruparlas evita generar
        un `after()` por línea desde el hilo que habla con Docker.
        """
        if self._closing:
            return
        tag = tag or ("error" if error else None)

        with self._log_lock:
            self._log_pending.append((prefix, str(msg), tag))
            if self._log_scheduled:
                return
            self._log_scheduled = True

        self._ui_queue.put(self._flush_log)

    def _drain_ui_queue(self):
        if self._closing:
            return
        while True:
            try:
                callback = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            callback()
        self.after(40, self._drain_ui_queue)

    def _flush_log(self):
        with self._log_lock:
            pending, self._log_pending = self._log_pending, []
            self._log_scheduled = False
        if not pending or self._closing:
            return
        self.log_box.configure(state="normal")
        for prefix, msg, tag in pending:
            for line in msg.splitlines() or [""]:
                self.log_box.insert("end", prefix + line + "\n", tag)
        self.log_box.configure(state="disabled")
        self.log_box.see("end")

    def _clear_log(self):
        def _do_clear():
            with self._log_lock:
                self._log_pending.clear()
            self.log_box.configure(state="normal")
            self.log_box.delete("1.0", "end")
            self.log_box.configure(state="disabled")
        self.after(0, _do_clear)

    # ── Status loop ───────────────────────────────────────────────────────────

    def _refresh_all_statuses(self):
        if self._closing:
            return
        # El worker solo habla con Docker; el toque de Tk ocurre una vez, aquí.
        snap = snapshot(force=True)
        if not self._status_ready and snapshot_error():
            self._log(f"[!] Docker no disponible: {snapshot_error()}. "
                      "Comprueba que Docker esté instalado y en ejecución.", error=True)
        self._ui_queue.put(lambda: self._apply_statuses(snap))

    def _apply_statuses(self, snap):
        if self._closing:
            return
        self._snap = snap
        self._status_ready = True
        for card in self.cards:
            card.set_status(container_status(card.lab, snap))
        self._update_global_status(snap)
        if self.selected_card and hasattr(self, "btn_launch"):
            self._update_buttons(
                self.selected_card.lab,
                container_status(self.selected_card.lab, snap),
            )

    def _start_status_loop(self):
        def loop():
            while not self._closing:
                self._refresh_all_statuses()
                time.sleep(STATUS_POLL_INTERVAL)

        threading.Thread(target=loop, daemon=True).start()

    # ── Cierre ────────────────────────────────────────────────────────────────

    def _on_close(self):
        snap = snapshot(force=True)
        running = [l for l in self.labs if container_status(l, snap) == "running"]
        if running:
            names = "\n".join(f"· {lab.name}" for lab in running)
            ConfirmDialog(
                parent=self,
                title="Salir con labs activos",
                message=f"Hay {len(running)} contenedores en marcha:\n\n{names}\n\n"
                        f"¿Detenerlos y salir? Cancela para volver.",
                on_confirm=lambda: self._quit_and_stop(running),
                confirm_text="■  Detener y salir",
            )
            return
        self._closing = True
        self.destroy()

    def _quit_and_stop(self, labs):
        # El proceso debe permanecer vivo hasta que Docker termine de detenerlos.
        threading.Thread(target=lambda: [stop_container(l) for l in labs],
                         daemon=False).start()
        self._closing = True
        self.destroy()

    def report_callback_exception(self, exc, val, tb):
        """Silencia los eventos obsoletos de widgets ya destruidos.

        Al cambiar de lab se destruyen y recrean los widgets del panel; queda
        algún `<Configure>` en cola para un botón que ya no existe y customtkinter
        lo reporta como TclError. Los errores de verdad siguen mostrándose.
        """
        if isinstance(val, tk.TclError) and "invalid command name" in str(val):
            return
        super().report_callback_exception(exc, val, tb)


# ── Entry point ───────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WarLabs — Gestor de laboratorios")
    parser.add_argument("--debug", action="store_true",
                        help="Muestra las herramientas de diagnóstico")
    args = parser.parse_args(argv)
    app = WarLabsApp(debug=args.debug)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
