#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulador profesional de algoritmos de reemplazo de páginas
Mejoras incluidas:
 - Tema moderno con ttkbootstrap
 - Colores y emojis para fallos / aciertos
 - Exportar historial a CSV
 - Animación paso a paso (play / pause / siguiente / anterior)
 - Gráfica comparativa estilizada (matplotlib)
 - Panel de estadísticas y footer con créditos
Autor: Yhonier Guerrero - GO_LAB (versión mejorada)
"""

import sys
import time
import copy
import csv
from collections import deque

# GUI libs: preferimos ttkbootstrap para apariencia moderna; si no está, usamos ttk clásico
try:
    import ttkbootstrap as ttk
    from ttkbootstrap.constants import *
    TB_AVAILABLE = True
except Exception:
    import tkinter as tk
    from tkinter import ttk
    TB_AVAILABLE = False

import tkinter as tk
from tkinter import messagebox, filedialog
from tkinter.scrolledtext import ScrolledText

# Matplotlib para gráficas
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# -----------------------------
# PALETA DE COLORES (Definición local para autocontenido)
# -----------------------------
COLORES = {
    'fondo_general': '#1E1E1E',   # Gris muy oscuro para el fondo general (casi negro)
    'fondo_panel': '#2D2D2D',     # Gris oscuro para marcos y paneles
    'fondo_animacion': '#3C3C3C', # Gris oscuro para el área de visualización
    'texto': '#FFFFFF',            # Blanco para texto principal
    'acento': '#00BFFF',           # Azul brillante para elementos de acción/foco
    'boton': '#007FFF',            # Azul estándar para botones
    'boton_hover': '#009FFF',      # Usado para hover/resaltar en gráficas
    'fallo': '#FF4500',            # Rojo/Naranja intenso (Alert)
    'acierto': '#32CD32',          # Verde lima intenso (Success)
}

# -----------------------------
# ALGORITMOS (devuelven: fallos, historial)
# -----------------------------

def fifo(paginas, marcos):
    # Usamos deque para que pop(0) sea O(1), optimizando el rendimiento
    frames = deque(maxlen=marcos)
    historial = []
    fallos = 0
    for i, p in enumerate(paginas, start=1):
        if p in frames:
            # Acierto
            historial.append((i, p, list(frames), False))
        else:
            # Fallo
            fallos += 1
            # Si el deque está lleno, append() saca el elemento más viejo (FIFO)
            frames.append(p)
            historial.append((i, p, list(frames), True))
    return fallos, historial

def lru(paginas, marcos):
    frames = []
    # last_use_time: almacena el índice del paso actual (i) como tiempo de último uso
    last_use_time = {}
    historial = []
    fallos = 0
    
    for i, p in enumerate(paginas, start=1):
        if p in frames:
            # Acierto: Actualizar su tiempo de último uso
            last_use_time[p] = i
            historial.append((i, p, list(frames), False))
        else:
            # Fallo
            fallos += 1
            if len(frames) < marcos:
                # Caso de llenado inicial
                frames.append(p)
            else:
                # Buscar la página con el menor 'last_use_time' (menos usada recientemente)
                # La clave es buscar en frames, no en last_use_time directamente.
                # get(x, -1) maneja el caso teórico de una página sin tiempo (debe ser el primero en salir)
                lru_page = min(frames, key=lambda x: last_use_time.get(x, -1))
                
                # Reemplazar la página LRU por la nueva página (p)
                idx = frames.index(lru_page)
                frames[idx] = p
                
                # Eliminar el registro de la página reemplazada
                last_use_time.pop(lru_page, None)
            
            # Registrar el tiempo de uso de la nueva página (o actualizar la recién insertada)
            last_use_time[p] = i
            historial.append((i, p, list(frames), True))
            
    return fallos, historial

def opt(paginas, marcos):
    frames = []
    historial = []
    fallos = 0
    n = len(paginas)
    for i, p in enumerate(paginas, start=1):
        if p in frames:
            # Acierto
            historial.append((i, p, list(frames), False))
        else:
            # Fallo
            fallos += 1
            if len(frames) < marcos:
                frames.append(p)
            else:
                future = paginas[i:]  # Páginas desde el siguiente paso
                distances = {}
                for f in frames:
                    try:
                        # Distancia = índice en el futuro + 1 (cuántos pasos faltan)
                        dist = future.index(f) + 1 
                    except ValueError:
                        dist = float('inf') # Nunca se usará
                    distances[f] = dist
                    
                # La víctima es la que tiene la mayor distancia (será usada más tarde o nunca)
                victim = max(distances, key=lambda x: distances[x])
                idx = frames.index(victim)
                frames[idx] = p
            historial.append((i, p, list(frames), True))
    return fallos, historial

def clock(paginas, marcos):
    frames = [None] * marcos
    # 'ref_bits' almacena el bit de referencia (0 o 1) para cada marco.
    ref_bits = [0] * marcos
    pointer = 0 # Puntero de la manecilla del reloj
    filled = 0  # Contador de marcos llenos
    historial = []
    fallos = 0
    
    for i, p in enumerate(paginas, start=1):
        
        if p in frames:
            # Acierto: Establecer el bit de referencia a 1
            idx = frames.index(p)
            ref_bits[idx] = 1
            historial.append((i, p, list(frames), False))
        else:
            # Fallo
            fallos += 1
            if filled < marcos:
                # Caso de llenado inicial
                frames[filled] = p
                ref_bits[filled] = 1
                filled += 1
            else:
                # Algoritmo CLOCK: Buscar víctima
                while True:
                    if ref_bits[pointer] == 0:
                        # Encontró víctima (ref = 0)
                        frames[pointer] = p
                        ref_bits[pointer] = 1 # Nuevo bit de referencia = 1
                        pointer = (pointer + 1) % marcos # Avanzar puntero
                        break
                    else:
                        # Segunda oportunidad: bajar ref a 0
                        ref_bits[pointer] = 0
                        pointer = (pointer + 1) % marcos # Avanzar puntero
                        
            historial.append((i, p, list(frames), True))
            
    return fallos, historial

# -----------------------------
# UTILIDADES: parseo, formato y exportación
# -----------------------------

def parse_input_sequence(seq_text):
    # acepta comas, espacios, tabs; retorna lista de ints
    try:
        # Reemplazar comas por espacios, luego dividir por espacios y eliminar vacíos
        parts = seq_text.replace(',', ' ').split()
        paginas = [int(p) for p in parts if p.isdigit()]
    except Exception:
        raise ValueError("La secuencia debe contener solo números enteros separados por espacios o comas.")
    if len(paginas) == 0:
        raise ValueError("La secuencia no puede estar vacía.")
    return paginas

def format_estado(estado, marcos):
    # devuelve lista con None representados como '-' hasta tamaño marcos
    estado_repr = []
    for i in range(marcos):
        if i < len(estado):
            v = estado[i]
            estado_repr.append(str(v) if v is not None else "-")
        else:
            estado_repr.append("-")
    return estado_repr

def exportar_historial_a_csv(historial, ruta):
    try:
        with open(ruta, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Asegurar encabezados para el tamaño máximo de marcos
            marcos_max = max(len(h[2]) for h in historial) if historial else 0
            headers = ["Paso", "Página"] + [f"Marco_{i+1}" for i in range(marcos_max)] + ["Fallo"]
            writer.writerow(headers)
            
            for paso, pagina, estado, fallo in historial:
                # Rellenar con '-' si el estado es menor al max_marcos
                estado_full = format_estado(estado, marcos_max)
                writer.writerow([paso, pagina] + estado_full + ["Sí" if fallo else "No"])
        return True, None
    except Exception as e:
        return False, str(e)

# -----------------------------
# INTERFAZ: funciones para mostrar resultados y animación
# -----------------------------

class SimuladorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador de Reemplazo de Páginas - GO_LAB (Mejorado)")
        self.root.geometry("1000x700")

        # Configuración de tema y colores
        if TB_AVAILABLE:
            try:
                self.root.style = ttk.Style()
                # 1. Usamos el tema 'cyborg' como base para el look oscuro
                self.root.style.theme_use('cyborg') 
                
                # 2. Configurar colores personalizados del tema sobre el base
                F_GENERAL = COLORES['fondo_general']
                F_PANEL = COLORES['fondo_panel']
                T_PRINCIPAL = COLORES['texto']
                C_ACCENT = COLORES['acento']
                C_BOTON = COLORES['boton']

                self.root.config(bg=F_GENERAL)
                self.root.style.configure('.', background=F_GENERAL, foreground=T_PRINCIPAL)
                self.root.style.configure('TFrame', background=F_GENERAL)
                
                # Labelframe (paneles)
                self.root.style.configure('TLabelframe', background=F_PANEL, bordercolor=C_ACCENT, foreground=T_PRINCIPAL)
                self.root.style.configure('TLabelframe.Label', background=F_PANEL, foreground=T_PRINCIPAL, font=("Arial", 10, "bold"))
                
                # Labels generales
                self.root.style.configure('TLabel', background=F_GENERAL, foreground=T_PRINCIPAL)
                
                # Botones estándar
                self.root.style.configure('TButton', foreground=T_PRINCIPAL, background=C_BOTON, bordercolor=C_BOTON, font=("Arial", 9, "bold"))
                self.root.style.map('TButton', background=[('active', C_ACCENT), ('!disabled', C_BOTON)])
                
                # Botones de acción (Comparar)
                self.root.style.configure('Action.TButton', foreground='#000000', background=C_ACCENT)
                self.root.style.map('Action.TButton', background=[('active', C_BOTON), ('!disabled', C_ACCENT)])

            except Exception as e:
                print(f"Error aplicando estilo ttkbootstrap: {e}")
                pass

        # variables y estado
        self.current_historial = []
        self.current_fallos = 0
        self.current_algo = None
        self.current_paginas = []
        self.current_marcos = 0
        self.animation_idx = 0
        self.animation_running = False
        self.animation_job = None
        self.marco_labels = [] # Lista de tk.Label para la animación

        self._construir_ui()

    def _construir_ui(self):
        # Frames principales
        top_frame = ttk.Frame(self.root)
        top_frame.pack(fill=tk.X, padx=12, pady=8)

        # Entrada de secuencia y marcos
        lbl_seq = ttk.Label(top_frame, text="📄 Secuencia de páginas (espacios o comas):")
        lbl_seq.grid(row=0, column=0, sticky=tk.W, padx=4, pady=2)
        
        # ScrolledText (usa colores personalizados ya que no es un widget ttk)
        self.seq_entry = ScrolledText(top_frame, height=3, wrap=tk.WORD, 
                                     bg=COLORES['fondo_animacion'], fg=COLORES['texto'], 
                                     insertbackground=COLORES['acento'], borderwidth=1, relief=tk.SOLID,
                                     font=("Consolas", 10))
        self.seq_entry.grid(row=1, column=0, columnspan=5, sticky="we", padx=4)
        self.seq_entry.insert(tk.END, "1 2 3 4 1 2 5 1 2 3 4 5")

        lbl_frames = ttk.Label(top_frame, text="🧩 Marcos (n):")
        lbl_frames.grid(row=2, column=0, sticky=tk.W, padx=4, pady=6)
        self.frames_entry = ttk.Entry(top_frame, width=6)
        self.frames_entry.grid(row=2, column=1, sticky=tk.W, padx=4, pady=6)
        self.frames_entry.insert(0, "3")

        # Botones de ejecución
        btns_frame = ttk.Frame(top_frame)
        btns_frame.grid(row=2, column=2, columnspan=3, sticky=tk.E, padx=6)

        ttk.Button(btns_frame, text="▶ FIFO", command=lambda: self.ejecutar_alg("FIFO")).grid(row=0, column=0, padx=6)
        ttk.Button(btns_frame, text="▶ LRU", command=lambda: self.ejecutar_alg("LRU")).grid(row=0, column=1, padx=6)
        ttk.Button(btns_frame, text="▶ OPT", command=lambda: self.ejecutar_alg("OPT")).grid(row=0, column=2, padx=6)
        ttk.Button(btns_frame, text="▶ CLOCK", command=lambda: self.ejecutar_alg("CLOCK")).grid(row=0, column=3, padx=6)
        
        # Botones con estilo Action para resaltar
        ttk.Button(btns_frame, text="📊 Comparar todos", command=self.comparar_todos, style='Action.TButton').grid(row=0, column=4, padx=8)
        ttk.Button(btns_frame, text="🗂 Exportar CSV", command=self.exportar_csv).grid(row=0, column=5, padx=8)

        # Area central: resultados y animación
        center_frame = ttk.Frame(self.root)
        center_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        # Left: Text con historial (coloreado simple)
        left = ttk.LabelFrame(center_frame, text="Resultado paso a paso")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.textbox = ScrolledText(left, state='disabled', wrap=tk.NONE,
                                   bg=COLORES['fondo_panel'], fg=COLORES['texto'], 
                                   borderwidth=0, relief=tk.FLAT, font=("Consolas", 10))
        self.textbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        
        # tags de color para el historial
        self.textbox.tag_configure("fallo", foreground=COLORES['fallo'], font=("Consolas", 10, "bold"))
        self.textbox.tag_configure("acierto", foreground=COLORES['acierto'], font=("Consolas", 10, "bold"))
        self.textbox.tag_configure("mono", foreground=COLORES['texto'], font=("Consolas", 10))
        self.textbox.tag_configure("header", foreground=COLORES['acento'], font=("Consolas", 11, "bold"))


        # Right: panel de animación y estadísticas
        right = ttk.Frame(center_frame)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=6, pady=6)

        anim_frame = ttk.LabelFrame(right, text="Visualización (animada)")
        anim_frame.pack(fill=tk.X, padx=4, pady=4)

        # Frame que contendrá las etiquetas (tk.Label) de los marcos
        self.marcos_vis_frame = ttk.Frame(anim_frame, style='TFrame')
        self.marcos_vis_frame.pack(fill=tk.X, pady=8, padx=8)

        # Controles de animación
        controls = ttk.Frame(anim_frame)
        controls.pack(fill=tk.X, pady=4)
        self.btn_play = ttk.Button(controls, text="▶ Play", command=self.play_animation)
        self.btn_pause = ttk.Button(controls, text="⏸ Pause", command=self.pause_animation)
        self.btn_prev = ttk.Button(controls, text="⏮ Anterior", command=self.anim_prev)
        self.btn_next = ttk.Button(controls, text="⏭ Siguiente", command=self.anim_next)
        self.btn_play.grid(row=0, column=0, padx=4)
        self.btn_pause.grid(row=0, column=1, padx=4)
        self.btn_prev.grid(row=0, column=2, padx=4)
        self.btn_next.grid(row=0, column=3, padx=4)

        # Barra de progreso simple (texto) - Usamos tk.Label para controlar bg/fg
        self.lbl_progress = tk.Label(anim_frame, text="Progreso: 0 / 0", 
                                     bg=COLORES['fondo_animacion'], fg=COLORES['texto'],
                                     anchor=tk.CENTER, font=("Arial", 10, "bold"),
                                     relief=tk.FLAT, pady=5)
        self.lbl_progress.pack(pady=6, fill=tk.X)

        # Estadísticas
        stats_frame = ttk.LabelFrame(right, text="Estadísticas")
        stats_frame.pack(fill=tk.X, padx=4, pady=4)
        self.lbl_stats = ttk.Label(stats_frame, text="Total de fallos: -\nEficiencia: -", anchor=tk.W)
        self.lbl_stats.pack(padx=6, pady=6)

        # Footer / créditos
        footer = ttk.Frame(self.root)
        footer.pack(fill=tk.X, padx=6, pady=6)
        self.lbl_footer = ttk.Label(footer, text="Simulador de Reemplazo de Páginas | GO_LAB • Autor: Yhonier Guerrero", 
                                    anchor='center', background=COLORES['fondo_general'], foreground=COLORES['texto'])
        self.lbl_footer.pack(fill=tk.X)

    # -------------------------------------
    # Mostrar resultados en textbox (coloreado)
    # -------------------------------------
    def mostrar_resultado_en_textbox(self, historial, fallos, algoritmo_nombre):
        self.textbox.config(state='normal')
        self.textbox.delete('1.0', tk.END)
        header = f"🔎 Algoritmo: {algoritmo_nombre}\n"
        self.textbox.insert(tk.END, header, "header")
        seq_info = f"Pasos: {len(historial)}      Fallos: {fallos}\n\n"
        self.textbox.insert(tk.END, seq_info, "mono")
        
        self.textbox.insert(tk.END, f"{'Paso':<6}{'Página':<8}{'Estado de marcos':<30}{'Resultado'}\n", "header")
        self.textbox.insert(tk.END, "-"*80 + "\n", "mono")
        
        for paso, pagina, estado, hubo_fallo in historial:
            # Mostrar solo los valores no None en el estado
            estado_str = "[" + ", ".join(str(x) for x in estado if x is not None) + "]"
            linea = f"{paso:<6}{pagina:<8}{estado_str:<30}"
            
            if hubo_fallo:
                linea += "🔥 FALLO\n"
                self.textbox.insert(tk.END, linea, "mono")
                self.textbox.insert(tk.END, "🔥 FALLO\n", "fallo")
                # Eliminar la última línea
                self.textbox.delete(f"{self.textbox.index(tk.END)} -2 lines", f"{self.textbox.index(tk.END)} -1 line")
                self.textbox.insert(tk.END, linea.strip())
                self.textbox.insert(tk.END, " 🔥 FALLO\n", "fallo")
            else:
                linea += "✅ ACIERTO\n"
                self.textbox.insert(tk.END, linea.strip())
                self.textbox.insert(tk.END, " ✅ ACIERTO\n", "acierto")
        
        self.textbox.insert(tk.END, "\n")
        self.textbox.insert(tk.END, f"Total de fallos: {fallos}\n", "header")
        self.textbox.config(state='disabled')

    # -------------------------------------
    # Ejecutar algoritmo seleccionado
    # -------------------------------------
    def ejecutar_alg(self, algoritmo):
        seq_text = self.seq_entry.get("1.0", tk.END).strip()
        frames_text = self.frames_entry.get().strip()
        try:
            paginas = parse_input_sequence(seq_text)
            marcos = int(frames_text)
            if marcos <= 0:
                raise ValueError("El número de marcos debe ser mayor que 0.")
        except Exception as e:
            messagebox.showerror("Error de entrada", str(e))
            return

        start_t = time.time()
        if algoritmo == "FIFO":
            fallos, historial = fifo(paginas, marcos)
        elif algoritmo == "LRU":
            fallos, historial = lru(paginas, marcos)
        elif algoritmo == "OPT":
            fallos, historial = opt(paginas, marcos)
        elif algoritmo == "CLOCK":
            fallos, historial = clock(paginas, marcos)
        else:
            messagebox.showerror("Error", "Algoritmo no reconocido.")
            return
        elapsed = time.time() - start_t

        # actualizar estado actual
        self.pause_animation() # Detener cualquier animación en curso
        self.current_historial = historial
        self.current_fallos = fallos
        self.current_algo = algoritmo
        self.current_paginas = paginas
        self.current_marcos = marcos
        self.animation_idx = 0

        # mostrar texto y stats
        self.mostrar_resultado_en_textbox(historial, fallos, algoritmo)
        total_referencias = len(paginas)
        aciertos = total_referencias - fallos
        eficiencia = 100.0 * aciertos / total_referencias
        stats_text = (f"Total de fallos: {fallos}\n"
                      f"Total de aciertos: {aciertos}\n"
                      f"Eficiencia (aciertos %): {eficiencia:.2f}%\n"
                      f"Tiempo ejecución: {elapsed*1000:.1f} ms")
        self.lbl_stats.config(text=stats_text)

        # preparar animación: generar widgets de marcos
        self._crear_marcos_visuales(marcos)
        self._actualizar_animacion(0)  # mostrar estado inicial

    # -------------------------------------
    # Crear / limpiar etiquetas que representan marcos
    # -------------------------------------
    def _crear_marcos_visuales(self, marcos):
        # limpiar
        for widget in self.marcos_vis_frame.winfo_children():
            widget.destroy()
        self.marco_labels = []
        BG_MARCO_NEUTRO = COLORES['fondo_animacion']
        FG_TEXTO_MARCO = COLORES['texto']
        
        for i in range(marcos):
            # Usar tk.Label para un control total sobre background/foreground, necesario para la animación
            lbl = tk.Label(self.marcos_vis_frame, text=f"-", width=8, anchor='center', 
                           relief=tk.FLAT, borderwidth=1, highlightthickness=1,
                           highlightbackground=COLORES['acento'],
                           bg=BG_MARCO_NEUTRO, fg=FG_TEXTO_MARCO, font=("Consolas", 14, "bold"))
            lbl.grid(row=0, column=i, padx=6, pady=2)
            self.marco_labels.append(lbl)

    # -------------------------------------
    # Actualizar visualización para un índice de historial
    # -------------------------------------
    def _actualizar_animacion(self, idx):
        if not self.current_historial:
            return
        
        # Ajustar límites
        idx = max(0, min(idx, len(self.current_historial) - 1))
        
        paso, pagina, estado_paso, hubo_fallo = self.current_historial[idx]
        
        # 1. Actualizar labels de marcos
        estado_pad = format_estado(estado_paso, self.current_marcos)
        
        for i, lbl in enumerate(self.marco_labels):
            lbl_text = estado_pad[i]
            lbl.config(text=lbl_text)
            
            # --- Lógica de Color ---
            
            # La celda fue modificada o accedida en este paso (el valor actual es la página de referencia)
            is_referenced_cell = (lbl_text != "-" and str(pagina) == lbl_text)
            
            # 2. Asignar el color de fondo
            if is_referenced_cell:
                if hubo_fallo:
                    # Fallo: color de fallo
                    lbl.config(background=COLORES['fallo'], foreground=COLORES['texto'], relief=tk.SOLID, borderwidth=2)
                else:
                    # Acierto: color de acierto (texto negro para contraste en el verde claro/lima)
                    lbl.config(background=COLORES['acierto'], foreground='#000000', relief=tk.SOLID, borderwidth=2)
            else:
                # Fondo neutro 
                neutral_bg = COLORES['fondo_animacion']
                neutral_fg = COLORES['texto']
                
                # Si la celda está vacía, hacemos el texto más tenue
                if lbl_text == "-":
                    neutral_fg = COLORES['fondo_panel'] 
                
                lbl.config(background=neutral_bg, foreground=neutral_fg, relief=tk.FLAT, borderwidth=1, highlightcolor=COLORES['acento'])
                
        # 3. Actualizar progreso label
        resultado_str = '🔥 FALLO' if hubo_fallo else '✅ ACIERTO'
        progress_text = f"Paso {paso} / {len(self.current_paginas)}  |  Ref: {pagina}  |  Resultado: {resultado_str}"
        
        progress_fg = COLORES['fallo'] if hubo_fallo else COLORES['acierto']
        self.lbl_progress.config(text=progress_text, foreground=progress_fg)
        self.animation_idx = idx

    # -------------------------------------
    # Animación: play / pause / next / prev
    # -------------------------------------
    def play_animation(self):
        if not self.current_historial:
            messagebox.showwarning("Animación", "Ejecuta un algoritmo antes de reproducir la animación.")
            return
        if self.animation_running:
            return
        self.animation_running = True
        self._run_animation_step()

    def _run_animation_step(self):
        if not self.animation_running:
            return
        
        # Si ya estamos en el último paso, detener la animación
        if self.animation_idx >= len(self.current_historial) - 1:
            self.animation_running = False
            return
            
        next_idx = self.animation_idx + 1
        self._actualizar_animacion(next_idx)
        
        # Intervalo (ms) entre pasos 
        self.animation_job = self.root.after(1000, self._run_animation_step)

    def pause_animation(self):
        if not self.animation_running and not self.animation_job:
            return
        self.animation_running = False
        if self.animation_job:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None

    def anim_next(self):
        if not self.current_historial:
            return
        self.pause_animation()
        next_idx = min(len(self.current_historial)-1, self.animation_idx + 1)
        self._actualizar_animacion(next_idx)

    def anim_prev(self):
        if not self.current_historial:
            return
        self.pause_animation()
        prev_idx = max(0, self.animation_idx - 1)
        self._actualizar_animacion(prev_idx)

    # -------------------------------------
    # Comparar los 4 algoritmos y graficar
    # -------------------------------------
    def comparar_todos(self):
        seq_text = self.seq_entry.get("1.0", tk.END).strip()
        frames_text = self.frames_entry.get().strip()
        try:
            paginas = parse_input_sequence(seq_text)
            marcos = int(frames_text)
            if marcos <= 0:
                raise ValueError("El número de marcos debe ser mayor que 0.")
        except Exception as e:
            messagebox.showerror("Error de entrada", str(e))
            return

        algos = ["FIFO", "LRU", "OPT", "CLOCK"]
        resultados = {}
        for a in algos:
            if a == "FIFO":
                f, _ = fifo(paginas, marcos)
            elif a == "LRU":
                f, _ = lru(paginas, marcos)
            elif a == "OPT":
                f, _ = opt(paginas, marcos)
            else:
                f, _ = clock(paginas, marcos)
            resultados[a] = f

        # mostrar resumen en textbox
        self.textbox.config(state='normal')
        self.textbox.delete('1.0', tk.END)
        self.textbox.insert(tk.END, "📊 Comparación de algoritmos\n\n", "header")
        
        for a in algos:
            self.textbox.insert(tk.END, f"{a:<8} -> Fallos: {resultados[a]}\n", "mono")
        self.textbox.insert(tk.END, "\nSe mostrará la gráfica comparativa.", "mono")
        self.textbox.config(state='disabled')

        # gráfica con estilo Matplotlib (tema oscuro)
        plt.style.use('dark_background') 
        fig, ax = plt.subplots(figsize=(7,4))
        
        # Colores personalizados para las barras
        COLORES_BAR = [COLORES['boton'], COLORES['acento'], COLORES['acierto'], COLORES['fallo']]
        
        nombres = list(resultados.keys())
        valores = [resultados[n] for n in nombres]
        
        # Crear la figura
        bars = ax.bar(nombres, valores, color=COLORES_BAR, edgecolor=COLORES['texto'], linewidth=1.5)
        
        # Estilo de la gráfica
        fig.patch.set_facecolor(COLORES['fondo_general'])
        ax.set_facecolor(COLORES['fondo_animacion'])
        
        # Personalizar ejes y ticks
        ax.spines['bottom'].set_color(COLORES['acento'])
        ax.spines['left'].set_color(COLORES['acento'])
        ax.tick_params(axis='x', colors=COLORES['texto'])
        ax.tick_params(axis='y', colors=COLORES['texto'])
        
        ax.set_title(f"Fallos de página (Marcos: {marcos})", fontsize=14, weight='bold', color=COLORES['texto'])
        ax.set_ylabel("Número de fallos", fontsize=10, color=COLORES['texto'])
        ax.set_xlabel("Algoritmo", fontsize=10, color=COLORES['texto'])
        ax.grid(axis='y', linestyle='--', alpha=0.3, color=COLORES['acento'])

        # Anotaciones de valores
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{int(h)}", xy=(bar.get_x() + bar.get_width()/2, h),
                         xytext=(0,5), textcoords="offset points", ha='center', va='bottom', 
                         fontsize=10, weight='bold', color=COLORES['texto'])

        # ventana Tk para la figura
        win = tk.Toplevel(self.root)
        win.title("Comparación de algoritmos - Gráfica")
        win.config(bg=COLORES['fondo_general']) 
        
        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        ttk.Button(win, text="Cerrar", command=win.destroy).pack(pady=10)

    # -------------------------------------
    # Exportar CSV (usa current_historial)
    # -------------------------------------
    def exportar_csv(self):
        if not self.current_historial:
            messagebox.showwarning("Exportar", "No hay historial para exportar. Ejecuta un algoritmo primero.")
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".csv",
                                             filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not ruta:
            return
        ok, err = exportar_historial_a_csv(self.current_historial, ruta)
        if ok:
            messagebox.showinfo("Exportar", f"Historial exportado correctamente a:\n{ruta}")
        else:
            messagebox.showerror("Exportar", f"No se pudo exportar: {err}")

# -----------------------------
# MAIN
# -----------------------------

def main():
    if not TB_AVAILABLE:
        # Lógica de advertencia si no está ttkbootstrap
        root = tk.Tk()
        root.withdraw()
        msg = ("Para una apariencia moderna te recomiendo instalar 'ttkbootstrap'.\n\n"
               "Ejecuta en terminal:\n  pip install ttkbootstrap\n\n"
               "¿Quieres abrir la ventana de la aplicación de todos modos?")
        if not messagebox.askyesno("Sugerencia (opcional)", msg):
            root.destroy()
            sys.exit(0)
        root.destroy()
        # Iniciar main window con ttk clásico
        main_root = tk.Tk()
    else:
        # con ttkbootstrap, crear ventana estilizada
        # Nota: El tema inicial 'cyborg' se define y personaliza en __init__
        main_root = ttk.Window(themename="cyborg") 
    
    app = SimuladorGUI(main_root)
    main_root.mainloop()

if __name__ == "__main__":
    main()
