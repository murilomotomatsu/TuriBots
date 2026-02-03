# -*- coding: utf-8 -*-
"""
TuriBaixador - Main Application
Tkinter-based monitoring interface for PJe process download automation.
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import queue
from datetime import datetime
from typing import Optional

from config import COLORS, PROCESSOS_FILE, DOWNLOADS_DIR
from utils.logger import TuriLogger, LogLevel, setup_logger
from utils.parser import parse_processo
from engine.workflow_runner import WorkflowRunner, ProcessItem, ProcessStatus


class TuriBaixadorApp:
    """Main application window."""
    
    def __init__(self):
        """Initialize the application."""
        self.root = tk.Tk()
        self.root.title("TuriBaixador - PJe Process Downloader")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # Configure dark theme
        self.root.configure(bg=COLORS["bg"])
        self._setup_styles()
        
        # Message queue for thread-safe UI updates
        self.log_queue = queue.Queue()
        
        # Setup logger
        self.logger = setup_logger(ui_queue=self.log_queue)
        
        # Workflow runner
        self.runner = WorkflowRunner(
            logger=self.logger,
            on_status_change=self._on_process_status_change
        )
        
        # Build UI
        self._build_ui()
        
        # Start log processor
        self._process_log_queue()
        
        # Load initial data
        self._load_processos()
    
    def _setup_styles(self):
        """Configure ttk styles for dark theme."""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure dark theme colors
        style.configure(
            "Dark.TFrame",
            background=COLORS["bg"]
        )
        style.configure(
            "Dark.TLabel",
            background=COLORS["bg"],
            foreground=COLORS["fg"],
            font=("Segoe UI", 10)
        )
        style.configure(
            "Title.TLabel",
            background=COLORS["bg"],
            foreground=COLORS["accent"],
            font=("Segoe UI", 14, "bold")
        )
        style.configure(
            "Dark.TButton",
            background=COLORS["accent"],
            foreground=COLORS["fg"],
            font=("Segoe UI", 10),
            padding=(10, 5)
        )
        style.map(
            "Dark.TButton",
            background=[("active", "#5aa0e9"), ("disabled", "#555555")]
        )
        style.configure(
            "Success.TButton",
            background=COLORS["success"],
            foreground="#000000"
        )
        style.configure(
            "Danger.TButton",
            background=COLORS["error"],
            foreground="#ffffff"
        )
        
        # Treeview style
        style.configure(
            "Dark.Treeview",
            background="#252540",
            foreground=COLORS["fg"],
            fieldbackground="#252540",
            font=("Consolas", 9)
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=COLORS["accent"],
            foreground=COLORS["fg"],
            font=("Segoe UI", 10, "bold")
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", COLORS["accent"])]
        )
    
    def _build_ui(self):
        """Build the user interface."""
        # Main container
        main_frame = ttk.Frame(self.root, style="Dark.TFrame", padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Header
        self._build_header(main_frame)
        
        # Content area (split into left and right)
        content = ttk.Frame(main_frame, style="Dark.TFrame")
        content.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Left panel - Queue
        left_panel = ttk.Frame(content, style="Dark.TFrame")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self._build_queue_panel(left_panel)
        
        # Right panel - Logs
        right_panel = ttk.Frame(content, style="Dark.TFrame")
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        self._build_log_panel(right_panel)
        
        # Footer - Controls
        self._build_controls(main_frame)
    
    def _build_header(self, parent):
        """Build the header section."""
        header = ttk.Frame(parent, style="Dark.TFrame")
        header.pack(fill=tk.X, pady=(0, 10))
        
        # Title and TRF Selection container
        left_header = ttk.Frame(header, style="Dark.TFrame")
        left_header.pack(side=tk.LEFT)
        
        # Title
        title_label = ttk.Label(
            left_header,
            text="🚀 TuriBaixador",
            style="Title.TLabel"
        )
        title_label.pack(side=tk.LEFT)
        
        # TRF Selection
        ttk.Label(
            left_header,
            text=" |  Região:",
            style="Dark.TLabel"
        ).pack(side=tk.LEFT, padx=(10, 5))
        
        self.trf_var = tk.StringVar(value="Auto")
        
        auto_radio = tk.Radiobutton(
            left_header,
            text="Auto",
            variable=self.trf_var,
            value="Auto",
            selectcolor="#1a1a2e",
            bg="#1a1a2e",
            fg="white",
            activebackground="#1a1a2e",
            activeforeground="white",
            font=("Segoe UI", 9)
        )
        auto_radio.pack(side=tk.LEFT, padx=5)
        
        trf3_radio = tk.Radiobutton(
            left_header,
            text="TRF3",
            variable=self.trf_var,
            value="TRF3",
            selectcolor="#1a1a2e",
            bg="#1a1a2e",
            fg="white",
            activebackground="#1a1a2e",
            activeforeground="white",
            font=("Segoe UI", 9)
        )
        trf3_radio.pack(side=tk.LEFT, padx=5)
        
        trf1_radio = tk.Radiobutton(
            left_header,
            text="TRF1",
            variable=self.trf_var,
            value="TRF1",
            selectcolor="#1a1a2e",
            bg="#1a1a2e",
            fg="white",
            activebackground="#1a1a2e",
            activeforeground="white",
            font=("Segoe UI", 9)
        )
        trf1_radio.pack(side=tk.LEFT, padx=5)
        
        # Status
        self.status_label = ttk.Label(
            header,
            text="Status: Aguardando",
            style="Dark.TLabel"
        )
        self.status_label.pack(side=tk.RIGHT)
        
        # Stats
        self.stats_label = ttk.Label(
            header,
            text="0/0 processos",
            style="Dark.TLabel"
        )
        self.stats_label.pack(side=tk.RIGHT, padx=20)
    
    def _build_queue_panel(self, parent):
        """Build the process queue panel."""
        # Title
        ttk.Label(
            parent,
            text="📋 Fila de Processos",
            style="Dark.TLabel"
        ).pack(anchor=tk.W)
        
        # Treeview for queue
        columns = ("numero", "status")
        self.queue_tree = ttk.Treeview(
            parent,
            columns=columns,
            show="headings",
            style="Dark.Treeview",
            height=15
        )
        
        self.queue_tree.heading("numero", text="Número do Processo")
        self.queue_tree.heading("status", text="Status")
        
        self.queue_tree.column("numero", width=250)
        self.queue_tree.column("status", width=100)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.queue_tree.yview)
        self.queue_tree.configure(yscrollcommand=scrollbar.set)
        
        self.queue_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=5)
        
        # Queue buttons
        btn_frame = ttk.Frame(parent, style="Dark.TFrame")
        btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(
            btn_frame,
            text="📂 Carregar JSON",
            style="Dark.TButton",
            command=self._load_json_file
        ).pack(side=tk.LEFT, padx=2)
        
        ttk.Button(
            btn_frame,
            text="🔄 Recarregar",
            style="Dark.TButton",
            command=self._load_processos
        ).pack(side=tk.LEFT, padx=2)
    
    def _build_log_panel(self, parent):
        """Build the log output panel."""
        # Title
        ttk.Label(
            parent,
            text="📜 Logs",
            style="Dark.TLabel"
        ).pack(anchor=tk.W)
        
        # Log text area
        self.log_text = scrolledtext.ScrolledText(
            parent,
            bg="#1e1e2e",
            fg=COLORS["fg"],
            font=("Consolas", 9),
            wrap=tk.WORD,
            state=tk.DISABLED,
            height=20
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Configure log tags for colors
        self.log_text.tag_configure("DEBUG", foreground="#888888")
        self.log_text.tag_configure("INFO", foreground=COLORS["accent"])
        self.log_text.tag_configure("SUCCESS", foreground=COLORS["success"])
        self.log_text.tag_configure("WARNING", foreground=COLORS["warning"])
        self.log_text.tag_configure("ERROR", foreground=COLORS["error"])
        self.log_text.tag_configure("timestamp", foreground="#666666")
        
        # Clear button
        ttk.Button(
            parent,
            text="🗑️ Limpar Logs",
            style="Dark.TButton",
            command=self._clear_logs
        ).pack(anchor=tk.E)
    
    def _build_controls(self, parent):
        """Build the control buttons."""
        controls = ttk.Frame(parent, style="Dark.TFrame")
        controls.pack(fill=tk.X, pady=10)
        
        # Start button
        self.start_btn = ttk.Button(
            controls,
            text="▶️ Iniciar",
            style="Success.TButton",
            command=self._start_automation
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        # Pause button
        self.pause_btn = ttk.Button(
            controls,
            text="⏸️ Pausar",
            style="Dark.TButton",
            command=self._pause_automation,
            state=tk.DISABLED
        )
        self.pause_btn.pack(side=tk.LEFT, padx=5)
        
        # Stop button
        self.stop_btn = ttk.Button(
            controls,
            text="⏹️ Parar",
            style="Danger.TButton",
            command=self._stop_automation,
            state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        # Reset button
        ttk.Button(
            controls,
            text="🔄 Resetar",
            style="Dark.TButton",
            command=self._reset_queue
        ).pack(side=tk.LEFT, padx=5)
        
        # Download folder button
        ttk.Button(
            controls,
            text="📁 Abrir Downloads",
            style="Dark.TButton",
            command=self._open_downloads
        ).pack(side=tk.RIGHT, padx=5)
    
    def _process_log_queue(self):
        """Process log messages from the queue."""
        try:
            while True:
                level, message, timestamp = self.log_queue.get_nowait()
                self._append_log(level, message, timestamp)
        except queue.Empty:
            pass
        
        # Schedule next check
        self.root.after(100, self._process_log_queue)
    
    def _append_log(self, level: str, message: str, timestamp: str):
        """Append a log message to the log text area."""
        self.log_text.configure(state=tk.NORMAL)
        
        # Insert timestamp
        self.log_text.insert(tk.END, f"[{timestamp}] ", "timestamp")
        
        # Insert level and message
        self.log_text.insert(tk.END, f"[{level}] ", level)
        self.log_text.insert(tk.END, f"{message}\n")
        
        # Auto-scroll to bottom
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)
    
    def _clear_logs(self):
        """Clear the log text area."""
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.configure(state=tk.DISABLED)
    
    def _load_processos(self):
        """Load processes from the default file."""
        if self.runner.load_processos():
            self._refresh_queue_display()
            self._update_stats()
    
    def _load_json_file(self):
        """Open file dialog to load a JSON file."""
        filepath = filedialog.askopenfilename(
            title="Selecionar arquivo de processos",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filepath:
            if self.runner.load_processos(filepath):
                self._refresh_queue_display()
                self._update_stats()
    
    def _refresh_queue_display(self):
        """Refresh the queue treeview."""
        # Clear existing items
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        
        # Add items from queue
        for i, item in enumerate(self.runner.queue):
            status_text = self._get_status_text(item.status)
            self.queue_tree.insert("", tk.END, iid=str(i), values=(item.numero, status_text))
            self._update_item_style(str(i), item.status)
    
    def _get_status_text(self, status: ProcessStatus) -> str:
        """Get display text for status."""
        status_map = {
            ProcessStatus.PENDING: "⏳ Pendente",
            ProcessStatus.PROCESSING: "🔄 Processando",
            ProcessStatus.SUCCESS: "✅ Concluído",
            ProcessStatus.ERROR: "❌ Erro",
            ProcessStatus.SKIPPED: "⏭️ Pulado",
        }
        return status_map.get(status, str(status))
    
    def _update_item_style(self, iid: str, status: ProcessStatus):
        """Update the visual style of a queue item based on status."""
        # Note: Treeview tag styling is limited in ttk
        pass
    
    def _on_process_status_change(self, item: ProcessItem):
        """Callback when a process status changes."""
        # Find the item in the treeview and update it
        for i, queue_item in enumerate(self.runner.queue):
            if queue_item.numero == item.numero:
                status_text = self._get_status_text(item.status)
                self.queue_tree.item(str(i), values=(item.numero, status_text))
                break
        
        self._update_stats()
    
    def _update_stats(self):
        """Update the statistics display."""
        stats = self.runner.get_stats()
        self.stats_label.configure(
            text=f"✅ {stats['success']}/{stats['total']} | ❌ {stats['error']} | ⏳ {stats['pending']}"
        )
    
    def _start_automation(self):
        """Start the automation."""
        if not self.runner.queue:
            messagebox.showwarning("Aviso", "Carregue os processos primeiro!")
            return
        
        # Update button states
        self.start_btn.configure(state=tk.DISABLED)
        self.pause_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.NORMAL)
        self.status_label.configure(text="Status: 🟢 Executando")
        
        # Start runner
        self.runner.trf_type = self.trf_var.get()
        self.runner.start()
        
        # Monitor runner status
        self._monitor_runner()
    
    def _pause_automation(self):
        """Pause/resume the automation."""
        if self.runner.is_paused:
            self.runner.resume()
            self.pause_btn.configure(text="⏸️ Pausar")
            self.status_label.configure(text="Status: 🟢 Executando")
        else:
            self.runner.pause()
            self.pause_btn.configure(text="▶️ Retomar")
            self.status_label.configure(text="Status: 🟡 Pausado")
    
    def _stop_automation(self):
        """Stop the automation."""
        self.runner.stop()
        self._reset_button_states()
        self.status_label.configure(text="Status: 🔴 Parado")
    
    def _reset_queue(self):
        """Reset the queue."""
        self.runner.reset()
        self._refresh_queue_display()
        self._update_stats()
        self._reset_button_states()
        self.status_label.configure(text="Status: Aguardando")
    
    def _reset_button_states(self):
        """Reset button states to initial."""
        self.start_btn.configure(state=tk.NORMAL)
        self.pause_btn.configure(state=tk.DISABLED, text="⏸️ Pausar")
        self.stop_btn.configure(state=tk.DISABLED)
    
    def _monitor_runner(self):
        """Monitor the runner status."""
        if self.runner.is_running:
            self._update_stats()
            self.root.after(500, self._monitor_runner)
        else:
            self._reset_button_states()
            self.status_label.configure(text="Status: ✅ Concluído")
    
    def _open_downloads(self):
        """Open the downloads folder."""
        import subprocess
        import os
        if os.path.exists(DOWNLOADS_DIR):
            subprocess.Popen(f'explorer "{DOWNLOADS_DIR}"')
        else:
            messagebox.showinfo("Info", f"Pasta não encontrada: {DOWNLOADS_DIR}")
    
    def run(self):
        """Start the application."""
        self.logger.info("TuriBaixador iniciado")
        self.logger.info(f"Pasta de downloads: {DOWNLOADS_DIR}")
        self.root.mainloop()


def main():
    """Entry point."""
    app = TuriBaixadorApp()
    app.run()


if __name__ == "__main__":
    main()
