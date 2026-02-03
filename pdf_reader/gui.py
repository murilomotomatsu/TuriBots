"""
GUI do Turibot - Painel de Controle
Interface gráfica para visualizar processamento de PDFs em tempo real.
"""

import os
import sys
import threading
import queue
import tkinter as tk
from tkinter import ttk, scrolledtext
from datetime import datetime
import subprocess
import glob

# Adiciona o diretório do projeto ao path para imports funcionarem no exe
if getattr(sys, 'frozen', False):
    # Rodando como executável
    BASE_PATH = os.path.dirname(sys.executable)
    # Adiciona pdf_reader ao path
    sys.path.insert(0, BASE_PATH)
else:
    # Rodando como script
    BASE_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TuribotGUI:
    """Interface gráfica principal do Turibot."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Turibot - Processador de PDF")
        self.root.geometry("800x600")
        self.root.minsize(700, 500)
        
        # Diretórios - usa BASE_PATH que funciona tanto como módulo quanto como exe
        self.base_dir = BASE_PATH
        self.input_dir = os.path.join(self.base_dir, "input")
        self.output_dir = os.path.join(self.base_dir, "output")
        self.logs_dir = os.path.join(self.base_dir, "logs")
        
        # Cria diretórios se não existirem
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        
        # Queue para logs thread-safe
        self.log_queue = queue.Queue()
        
        # Status
        self.is_processing = False
        
        # Configura estilo
        self.setup_style()
        
        # Cria interface
        self.create_widgets()
        
        # Inicia verificação de logs da queue
        self.check_log_queue()
        
        # Atualiza contagem inicial
        self.update_file_count()
    
    def setup_style(self):
        """Configura estilo visual."""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Cores
        self.colors = {
            'bg': '#1e1e2e',
            'fg': '#cdd6f4',
            'accent': '#89b4fa',
            'success': '#a6e3a1',
            'error': '#f38ba8',
            'warning': '#fab387',
            'button': '#313244',
            'button_hover': '#45475a'
        }
        
        self.root.configure(bg=self.colors['bg'])
        
        # Estilo dos botões
        style.configure('TButton', 
                       padding=10, 
                       font=('Segoe UI', 10))
        
        style.configure('TFrame', background=self.colors['bg'])
        style.configure('TLabel', 
                       background=self.colors['bg'], 
                       foreground=self.colors['fg'],
                       font=('Segoe UI', 10))
        style.configure('Title.TLabel', 
                       font=('Segoe UI', 14, 'bold'))
        style.configure('Status.TLabel', 
                       font=('Segoe UI', 11))
    
    def create_widgets(self):
        """Cria todos os widgets da interface."""
        # Frame principal
        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Título
        title_label = ttk.Label(
            main_frame, 
            text="🤖 Turibot - Processador de PDF",
            style='Title.TLabel'
        )
        title_label.pack(pady=(0, 15))
        
        # Frame dos botões
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        
        # Botão Abrir Input
        self.btn_input = tk.Button(
            btn_frame,
            text="📂 Abrir Input",
            command=self.open_input_folder,
            bg='#45475a',
            fg='white',
            font=('Segoe UI', 10),
            relief=tk.FLAT,
            padx=20,
            pady=10,
            cursor='hand2'
        )
        self.btn_input.pack(side=tk.LEFT, padx=5)
        
        # Botão Abrir Output
        self.btn_output = tk.Button(
            btn_frame,
            text="📁 Abrir Output",
            command=self.open_output_folder,
            bg='#45475a',
            fg='white',
            font=('Segoe UI', 10),
            relief=tk.FLAT,
            padx=20,
            pady=10,
            cursor='hand2'
        )
        self.btn_output.pack(side=tk.LEFT, padx=5)
        
        # Botão Abrir Logs
        self.btn_logs = tk.Button(
            btn_frame,
            text="📋 Abrir Logs",
            command=self.open_logs_folder,
            bg='#45475a',
            fg='white',
            font=('Segoe UI', 10),
            relief=tk.FLAT,
            padx=20,
            pady=10,
            cursor='hand2'
        )
        self.btn_logs.pack(side=tk.LEFT, padx=5)
        
        # Botão Iniciar (destaque)
        self.btn_start = tk.Button(
            btn_frame,
            text="▶️ Iniciar Processamento",
            command=self.start_processing,
            bg='#89b4fa',
            fg='#1e1e2e',
            font=('Segoe UI', 10, 'bold'),
            relief=tk.FLAT,
            padx=20,
            pady=10,
            cursor='hand2'
        )
        self.btn_start.pack(side=tk.RIGHT, padx=5)
        
        # Frame de status
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Status label
        self.status_var = tk.StringVar(value="📊 Status: Aguardando...")
        self.status_label = ttk.Label(
            status_frame, 
            textvariable=self.status_var,
            style='Status.TLabel'
        )
        self.status_label.pack(side=tk.LEFT)
        
        # Contagem de arquivos
        self.files_var = tk.StringVar(value="📄 Arquivos na fila: 0")
        self.files_label = ttk.Label(
            status_frame, 
            textvariable=self.files_var,
            style='Status.TLabel'
        )
        self.files_label.pack(side=tk.RIGHT)
        
        # Separador
        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)
        
        # Label logs
        logs_label = ttk.Label(main_frame, text="📋 Logs em Tempo Real")
        logs_label.pack(anchor=tk.W, pady=(5, 5))
        
        # Área de logs
        self.log_text = scrolledtext.ScrolledText(
            main_frame,
            height=20,
            bg='#11111b',
            fg='#cdd6f4',
            font=('Consolas', 9),
            relief=tk.FLAT,
            insertbackground='white',
            selectbackground='#45475a'
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.config(state=tk.DISABLED)
        
        # Tags para colorir logs
        self.log_text.tag_config('info', foreground='#cdd6f4')
        self.log_text.tag_config('success', foreground='#a6e3a1')
        self.log_text.tag_config('error', foreground='#f38ba8')
        self.log_text.tag_config('warning', foreground='#fab387')
        self.log_text.tag_config('header', foreground='#89b4fa', font=('Consolas', 9, 'bold'))
        
        # Botão limpar logs
        btn_clear = tk.Button(
            main_frame,
            text="🗑️ Limpar Logs",
            command=self.clear_logs,
            bg='#313244',
            fg='white',
            font=('Segoe UI', 9),
            relief=tk.FLAT,
            padx=10,
            pady=5,
            cursor='hand2'
        )
        btn_clear.pack(anchor=tk.E, pady=(5, 0))
    
    def open_input_folder(self):
        """Abre pasta de input no explorador."""
        os.startfile(self.input_dir)
    
    def open_output_folder(self):
        """Abre pasta de output no explorador."""
        os.startfile(self.output_dir)
    
    def open_logs_folder(self):
        """Abre pasta de logs no explorador."""
        os.startfile(self.logs_dir)
    
    def update_file_count(self):
        """Atualiza contagem de arquivos na fila."""
        # Conta PDFs ignorando arquivos com [ERRO]
        files = glob.glob(os.path.join(self.input_dir, "*.pdf"))
        valid_files = [f for f in files if not os.path.basename(f).startswith("[ERRO]")]
        self.files_var.set(f"📄 Arquivos na fila: {len(valid_files)}")
        
        # Reagenda atualização a cada 2 segundos
        self.root.after(2000, self.update_file_count)
    
    def log(self, message: str, level: str = 'info'):
        """Adiciona mensagem ao log (thread-safe)."""
        self.log_queue.put((f"{message}\n", level))
    
    def log_from_processor(self, message: str, level: str = 'info'):
        """Callback para receber logs do processador (thread-safe)."""
        self.log_queue.put((f"{message}\n", level))
    
    def check_log_queue(self):
        """Verifica e processa mensagens da queue de logs."""
        while not self.log_queue.empty():
            try:
                message, level = self.log_queue.get_nowait()
                self.append_log(message, level)
            except queue.Empty:
                break
        
        # Reagenda verificação
        self.root.after(100, self.check_log_queue)
    
    def append_log(self, message: str, level: str = 'info'):
        """Adiciona mensagem à área de logs."""
        self.log_text.config(state=tk.NORMAL)
        
        # Determina tag baseado no conteúdo
        if '✅' in message or 'Sucesso' in message:
            tag = 'success'
        elif '❌' in message or '💀' in message or 'Erro' in message or 'ERRO' in message:
            tag = 'error'
        elif '⚠️' in message or 'Warning' in message:
            tag = 'warning'
        elif '===' in message or '---' in message:
            tag = 'header'
        else:
            tag = level
        
        self.log_text.insert(tk.END, message, tag)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def clear_logs(self):
        """Limpa área de logs."""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def start_processing(self):
        """Inicia processamento em thread separada."""
        if self.is_processing:
            self.log("⚠️ Processamento já está em andamento!", 'warning')
            return
        
        # Verifica se há arquivos
        files = glob.glob(os.path.join(self.input_dir, "*.pdf"))
        valid_files = [f for f in files if not os.path.basename(f).startswith("[ERRO]")]
        
        if not valid_files:
            self.log("❌ Nenhum arquivo PDF encontrado na pasta input!", 'error')
            return
        
        # Inicia thread de processamento
        self.is_processing = True
        self.status_var.set("📊 Status: Processando...")
        self.btn_start.config(state=tk.DISABLED, bg='#6c7086')
        
        thread = threading.Thread(target=self.process_files_thread, daemon=True)
        thread.start()
    
    def process_files_thread(self):
        """Thread de processamento de arquivos."""
        try:
            # Imports condicionais para funcionar como módulo e como exe
            try:
                from pdf_reader.logger_config import set_gui_log_callback
                from pdf_reader.pdf_processor import PDFProcessor, MissionAbortedError
            except ImportError:
                from .logger_config import set_gui_log_callback
                from .pdf_processor import PDFProcessor, MissionAbortedError
            
            # Registra callback para capturar logs do processador
            set_gui_log_callback(self.log_from_processor)
            
            # Lista arquivos válidos
            files = glob.glob(os.path.join(self.input_dir, "*.pdf"))
            valid_files = [f for f in files if not os.path.basename(f).startswith("[ERRO]")]
            
            self.log("=" * 50, 'header')
            self.log(f"🚀 Iniciando processamento de {len(valid_files)} arquivo(s)")
            self.log("=" * 50, 'header')
            
            processor = PDFProcessor(self.output_dir)
            
            sucesso = 0
            desclassificados = 0
            erro = 0
            
            for i, pdf_path in enumerate(valid_files, 1):
                filename = os.path.basename(pdf_path)
                self.log(f"\n📋 [{i}/{len(valid_files)}] {filename}")
                
                try:
                    output = processor.process_single_file(pdf_path)
                    
                    # Se retornou None, arquivo foi desclassificado (já movido pelo processor)
                    if output is None:
                        self.log(f"📦 Desclassificado: {filename}", 'warning')
                        desclassificados += 1
                    else:
                        self.log(f"✅ Sucesso! → {os.path.basename(output)}", 'success')
                        sucesso += 1
                    
                except MissionAbortedError as e:
                    self.log(f"💀 Abortado: {e}", 'error')
                    # Renomeia arquivo com tag [ERRO]
                    self.tag_error_file(pdf_path)
                    erro += 1
                    
                except Exception as e:
                    self.log(f"💥 Erro: {e}", 'error')
                    self.tag_error_file(pdf_path)
                    erro += 1
            
            # Resumo
            self.log("\n" + "=" * 50, 'header')
            self.log("📊 RESUMO DO PROCESSAMENTO", 'header')
            self.log("=" * 50, 'header')
            self.log(f"✅ Sucesso: {sucesso} arquivo(s)", 'success')
            if desclassificados > 0:
                self.log(f"📦 Desclassificados: {desclassificados} arquivo(s)", 'warning')
            if erro > 0:
                self.log(f"❌ Erro: {erro} arquivo(s)", 'error')
            
        except Exception as e:
            self.log(f"💥 Erro crítico: {e}", 'error')
        
        finally:
            # Restaura estado
            self.is_processing = False
            self.root.after(0, self.restore_button)
    
    def tag_error_file(self, pdf_path: str):
        """Renomeia arquivo com tag [ERRO] para não processar novamente."""
        try:
            dirname = os.path.dirname(pdf_path)
            basename = os.path.basename(pdf_path)
            
            if not basename.startswith("[ERRO]"):
                new_name = f"[ERRO] {basename}"
                new_path = os.path.join(dirname, new_name)
                os.rename(pdf_path, new_path)
                self.log(f"🏷️ Arquivo marcado: {new_name}", 'warning')
        except Exception as e:
            self.log(f"⚠️ Não foi possível marcar arquivo: {e}", 'warning')
    
    def restore_button(self):
        """Restaura botão de iniciar."""
        self.status_var.set("📊 Status: Concluído!")
        self.btn_start.config(state=tk.NORMAL, bg='#89b4fa')
    
    def run(self):
        """Inicia a interface."""
        self.log("Turibot iniciado!")
        self.log(f"📂 Input: {self.input_dir}")
        self.log(f"📁 Output: {self.output_dir}")
        self.log("💡 Coloque PDFs na pasta Input e clique em 'Iniciar Processamento'\n")
        self.root.mainloop()


def main():
    """Função principal."""
    app = TuribotGUI()
    app.run()


if __name__ == "__main__":
    main()
