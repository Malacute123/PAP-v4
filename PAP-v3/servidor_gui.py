"""
Interface Gráfica do Servidor - Sistema de Transmissão Segura
Autor: Baseado no projeto de Iuri Malacute
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import socket
import hashlib
import struct
import json
import os
import threading
from pathlib import Path
from datetime import datetime


class ServidorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("🖥️ Servidor - Transmissão Segura de Ficheiros")
        self.root.geometry("900x700")
        self.root.resizable(True, True)
        
        # Variáveis
        self.servidor_ativo = False
        self.socket_servidor = None
        self.thread_servidor = None
        self.porta = 5555
        
        # Diretórios
        self.dir_recebidos = Path("ficheiros_recebidos")
        self.dir_logs = Path("logs")
        self.dir_recebidos.mkdir(exist_ok=True)
        self.dir_logs.mkdir(exist_ok=True)
        
        # Configurar estilo
        self.configurar_estilo()
        
        # Criar interface
        self.criar_interface()
        
        # Obter IP local
        self.ip_local = self.obter_ip_local()
        self.adicionar_log(f"💻 IP do servidor: {self.ip_local}", "info")
        self.adicionar_log("🎯 Servidor pronto para receber conexões", "info")
        
        # Protocolo de fechamento
        self.root.protocol("WM_DELETE_WINDOW", self.fechar_aplicacao)
    
    def configurar_estilo(self):
        """Configura o estilo visual"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Cores
        self.cor_primaria = "#667eea"
        self.cor_sucesso = "#28a745"
        self.cor_erro = "#dc3545"
        
        # Botões
        style.configure('Primary.TButton',
                       background=self.cor_primaria,
                       foreground='white',
                       padding=10,
                       font=('Segoe UI', 10, 'bold'))
        
        style.configure('Success.TButton',
                       background=self.cor_sucesso,
                       foreground='white',
                       padding=10,
                       font=('Segoe UI', 10, 'bold'))
        
        style.configure('Danger.TButton',
                       background=self.cor_erro,
                       foreground='white',
                       padding=10,
                       font=('Segoe UI', 10, 'bold'))
    
    def criar_interface(self):
        """Cria a interface gráfica"""
        # Frame principal
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Título
        titulo_frame = ttk.Frame(main_frame)
        titulo_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(titulo_frame, text="🖥️ Servidor de Recepção", 
                 font=('Segoe UI', 18, 'bold')).pack()
        ttk.Label(titulo_frame, text="Aguardando ficheiros de clientes", 
                 font=('Segoe UI', 10)).pack()
        
        # Configuração e controle
        controle_frame = ttk.LabelFrame(main_frame, text="Controle do Servidor", padding="15")
        controle_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        controle_frame.columnconfigure(1, weight=1)
        
        # Porta
        ttk.Label(controle_frame, text="Porta de Escuta:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.entry_porta = ttk.Entry(controle_frame, width=20)
        self.entry_porta.grid(row=0, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        self.entry_porta.insert(0, "5555")
        
        # Status
        ttk.Label(controle_frame, text="Status:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.label_status = ttk.Label(controle_frame, text="🔴 Desligado", 
                                      font=('Segoe UI', 10, 'bold'),
                                      foreground='red')
        self.label_status.grid(row=1, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        
        # IP
        ttk.Label(controle_frame, text="Endereço IP:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.label_ip = ttk.Label(controle_frame, text="Detectando...", 
                                  font=('Segoe UI', 10))
        self.label_ip.grid(row=2, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        
        # Botões
        botoes_frame = ttk.Frame(controle_frame)
        botoes_frame.grid(row=3, column=0, columnspan=2, pady=(15, 0))
        
        self.btn_iniciar = ttk.Button(botoes_frame, text="▶️ Iniciar Servidor",
                                      command=self.iniciar_servidor,
                                      style='Success.TButton')
        self.btn_iniciar.pack(side=tk.LEFT, padx=5)
        
        self.btn_parar = ttk.Button(botoes_frame, text="⏹️ Parar Servidor",
                                    command=self.parar_servidor,
                                    style='Danger.TButton',
                                    state='disabled')
        self.btn_parar.pack(side=tk.LEFT, padx=5)
        
        # Informações
        info_frame = ttk.LabelFrame(main_frame, text="Estatísticas", padding="15")
        info_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        stats_frame = ttk.Frame(info_frame)
        stats_frame.pack(fill=tk.X)
        
        ttk.Label(stats_frame, text="Ficheiros Recebidos:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.label_ficheiros = ttk.Label(stats_frame, text="0", font=('Segoe UI', 10, 'bold'))
        self.label_ficheiros.grid(row=0, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        
        ttk.Label(stats_frame, text="Conexões Ativas:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.label_conexoes = ttk.Label(stats_frame, text="0", font=('Segoe UI', 10, 'bold'))
        self.label_conexoes.grid(row=1, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        
        ttk.Label(stats_frame, text="Diretório:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.label_diretorio = ttk.Label(stats_frame, text=str(self.dir_recebidos), 
                                        font=('Segoe UI', 9))
        self.label_diretorio.grid(row=2, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        
        # Botão abrir diretório
        ttk.Button(info_frame, text="📁 Abrir Diretório", 
                  command=self.abrir_diretorio).pack(pady=(10, 0))
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Log de Atividades", padding="10")
        log_frame.grid(row=3, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, 
                                                  font=('Consolas', 9))
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Tags para cores
        self.log_text.tag_config('info', foreground='#0066cc')
        self.log_text.tag_config('success', foreground='#28a745')
        self.log_text.tag_config('error', foreground='#dc3545')
        self.log_text.tag_config('warning', foreground='#ffc107')
        
        # Botão limpar log
        ttk.Button(log_frame, text="🗑️ Limpar Log", 
                  command=self.limpar_log).grid(row=1, column=0, pady=(10, 0))
    
    def obter_ip_local(self):
        """Obtém o IP local da máquina"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            self.root.after(0, lambda: self.label_ip.config(text=ip))
            return ip
        except:
            return "localhost"
    
    def iniciar_servidor(self):
        """Inicia o servidor"""
        try:
            self.porta = int(self.entry_porta.get())
            if self.porta < 1 or self.porta > 65535:
                raise ValueError("Porta inválida")
        except ValueError:
            messagebox.showerror("Erro", "Porta inválida! Use um número entre 1 e 65535.")
            return
        
        try:
            self.socket_servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket_servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket_servidor.bind(('0.0.0.0', self.porta))
            self.socket_servidor.listen(5)
            
            self.servidor_ativo = True
            
            # Atualizar interface
            self.label_status.config(text="🟢 Ativo", foreground='green')
            self.btn_iniciar.config(state='disabled')
            self.btn_parar.config(state='normal')
            self.entry_porta.config(state='disabled')
            
            self.adicionar_log(f"✅ Servidor iniciado em 0.0.0.0:{self.porta}", "success")
            self.adicionar_log(f"📡 Clientes podem conectar em {self.ip_local}:{self.porta}", "info")
            
            # Iniciar thread do servidor
            self.thread_servidor = threading.Thread(target=self.aceitar_conexoes, daemon=True)
            self.thread_servidor.start()
            
        except OSError as e:
            messagebox.showerror("Erro", f"Não foi possível iniciar servidor: {e}")
            self.adicionar_log(f"❌ Erro ao iniciar: {e}", "error")
    
    def parar_servidor(self):
        """Para o servidor"""
        self.servidor_ativo = False
        
        try:
            if self.socket_servidor:
                self.socket_servidor.close()
        except:
            pass
        
        # Atualizar interface
        self.label_status.config(text="🔴 Desligado", foreground='red')
        self.btn_iniciar.config(state='normal')
        self.btn_parar.config(state='disabled')
        self.entry_porta.config(state='normal')
        self.label_conexoes.config(text="0")
        
        self.adicionar_log("⏹️ Servidor parado", "warning")
    
    def aceitar_conexoes(self):
        """Aceita conexões de clientes (roda em thread)"""
        self.adicionar_log("👂 Aguardando conexões...", "info")
        
        while self.servidor_ativo:
            try:
                cliente_socket, endereco = self.socket_servidor.accept()
                self.adicionar_log(f"🔗 Cliente conectado: {endereco[0]}:{endereco[1]}", "info")
                
                # Processar em thread separada
                thread = threading.Thread(target=self.processar_cliente,
                                        args=(cliente_socket, endereco),
                                        daemon=True)
                thread.start()
                
            except OSError:
                break
            except Exception as e:
                if self.servidor_ativo:
                    self.adicionar_log(f"❌ Erro ao aceitar conexão: {e}", "error")
    
    def processar_cliente(self, cliente_socket, endereco):
        """Processa recepção de ficheiro de um cliente"""
        try:
            # Atualizar conexões ativas
            conexoes = int(self.label_conexoes.cget("text"))
            self.root.after(0, lambda: self.label_conexoes.config(text=str(conexoes + 1)))
            
            # Receber metadados
            metadados = self.receber_metadados(cliente_socket)
            if not metadados:
                return
            
            nome_ficheiro = metadados['nome_ficheiro']
            total_pacotes = metadados['total_pacotes']
            tamanho_ficheiro = metadados['tamanho_ficheiro']
            hash_original = metadados['hash_sha256']
            
            self.adicionar_log(f"📦 Recebendo: {nome_ficheiro} ({self.formatar_bytes(tamanho_ficheiro)})", "info")
            self.adicionar_log(f"📊 Total de pacotes: {total_pacotes}", "info")
            
            # Receber pacotes
            pacotes_recebidos = {}
            pacotes_corrompidos = []
            
            for i in range(total_pacotes):
                pacote = self.receber_pacote(cliente_socket)
                if pacote:
                    id_pacote = pacote['id']
                    dados = pacote['dados']
                    checksum_recebido = pacote['checksum']
                    
                    # Validar checksum
                    checksum_calculado = sum(dados) % (2**32)
                    
                    if checksum_calculado == checksum_recebido:
                        pacotes_recebidos[id_pacote] = dados
                        if (i + 1) % 10 == 0 or i == total_pacotes - 1:
                            self.adicionar_log(f"✓ Pacote {i+1}/{total_pacotes}", "info")
                    else:
                        pacotes_corrompidos.append(id_pacote)
                        self.adicionar_log(f"✗ Pacote {i+1} corrompido", "error")
            
            # Reconstruir ficheiro
            if len(pacotes_corrompidos) == 0:
                ficheiro_reconstruido = self.reconstruir_ficheiro(pacotes_recebidos, total_pacotes)
                
                # Validar hash
                hash_reconstruido = hashlib.sha256(ficheiro_reconstruido).hexdigest()
                
                if hash_reconstruido == hash_original:
                    # Salvar ficheiro
                    caminho = self.dir_recebidos / nome_ficheiro
                    contador = 1
                    while caminho.exists():
                        nome_base = Path(nome_ficheiro).stem
                        extensao = Path(nome_ficheiro).suffix
                        caminho = self.dir_recebidos / f"{nome_base}_{contador}{extensao}"
                        contador += 1
                    
                    with open(caminho, 'wb') as f:
                        f.write(ficheiro_reconstruido)
                    
                    self.adicionar_log(f"✅ Ficheiro salvo: {caminho.name}", "success")
                    self.adicionar_log(f"🔐 Hash validado com sucesso!", "success")
                    
                    # Atualizar contador
                    ficheiros = int(self.label_ficheiros.cget("text"))
                    self.root.after(0, lambda: self.label_ficheiros.config(text=str(ficheiros + 1)))
                    
                    # Gerar relatório
                    self.gerar_relatorio(metadados, pacotes_corrompidos, endereco, True)
                    
                    # Enviar confirmação de sucesso
                    cliente_socket.send(struct.pack('?', True))
                else:
                    self.adicionar_log(f"❌ Hash não corresponde!", "error")
                    cliente_socket.send(struct.pack('?', False))
                    self.gerar_relatorio(metadados, pacotes_corrompidos, endereco, False)
            else:
                self.adicionar_log(f"❌ {len(pacotes_corrompidos)} pacotes corrompidos", "error")
                cliente_socket.send(struct.pack('?', False))
                self.gerar_relatorio(metadados, pacotes_corrompidos, endereco, False)
        
        except Exception as e:
            self.adicionar_log(f"❌ Erro ao processar cliente: {e}", "error")
        finally:
            cliente_socket.close()
            # Atualizar conexões ativas
            conexoes = int(self.label_conexoes.cget("text"))
            self.root.after(0, lambda: self.label_conexoes.config(text=str(max(0, conexoes - 1))))
            self.adicionar_log(f"🔌 Cliente {endereco[0]} desconectado", "info")
    
    def receber_metadados(self, socket_cliente):
        """Recebe metadados do ficheiro"""
        try:
            tamanho_dados = struct.unpack('>I', socket_cliente.recv(4))[0]
            dados_json = socket_cliente.recv(tamanho_dados).decode('utf-8')
            return json.loads(dados_json)
        except Exception as e:
            self.adicionar_log(f"❌ Erro ao receber metadados: {e}", "error")
            return None
    
    def receber_pacote(self, socket_cliente):
        """Recebe um pacote de dados"""
        try:
            cabecalho = socket_cliente.recv(12)
            if len(cabecalho) < 12:
                return None
            
            id_pacote, tamanho_dados, checksum = struct.unpack('>III', cabecalho)
            
            dados = b''
            while len(dados) < tamanho_dados:
                chunk = socket_cliente.recv(min(4096, tamanho_dados - len(dados)))
                if not chunk:
                    break
                dados += chunk
            
            return {
                'id': id_pacote,
                'dados': dados,
                'checksum': checksum
            }
        except Exception as e:
            self.adicionar_log(f"❌ Erro ao receber pacote: {e}", "error")
            return None
    
    def reconstruir_ficheiro(self, pacotes, total):
        """Reconstrói ficheiro a partir dos pacotes"""
        ficheiro = b''
        for i in range(total):
            if i in pacotes:
                ficheiro += pacotes[i]
        return ficheiro
    
    def gerar_relatorio(self, metadados, pacotes_corrompidos, endereco, sucesso):
        """Gera relatório da transmissão"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_relatorio = f"relatorio_{timestamp}.txt"
        caminho_relatorio = self.dir_logs / nome_relatorio
        
        with open(caminho_relatorio, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("RELATÓRIO DE TRANSMISSÃO DE FICHEIRO\n")
            f.write("=" * 60 + "\n\n")
            f.write(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Cliente: {endereco[0]}:{endereco[1]}\n\n")
            f.write("METADADOS:\n")
            f.write(f"  Nome: {metadados['nome_ficheiro']}\n")
            f.write(f"  Tamanho: {metadados['tamanho_ficheiro']} bytes\n")
            f.write(f"  Pacotes: {metadados['total_pacotes']}\n")
            f.write(f"  Hash: {metadados['hash_sha256']}\n\n")
            f.write("RESULTADO:\n")
            f.write(f"  Corrompidos: {len(pacotes_corrompidos)}\n")
            f.write(f"  Status: {'SUCESSO' if sucesso else 'FALHA'}\n")
            f.write("=" * 60 + "\n")
    
    def abrir_diretorio(self):
        """Abre o diretório de ficheiros recebidos"""
        import subprocess
        import platform
        
        try:
            if platform.system() == 'Windows':
                os.startfile(self.dir_recebidos)
            elif platform.system() == 'Darwin':  # macOS
                subprocess.Popen(['open', self.dir_recebidos])
            else:  # Linux
                subprocess.Popen(['xdg-open', self.dir_recebidos])
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível abrir o diretório: {e}")
    
    def adicionar_log(self, mensagem, tipo='info'):
        """Adiciona mensagem ao log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        msg = f"[{timestamp}] {mensagem}\n"
        
        self.root.after(0, lambda: self.log_text.insert(tk.END, msg, tipo))
        self.root.after(0, lambda: self.log_text.see(tk.END))
    
    def limpar_log(self):
        """Limpa o log"""
        self.log_text.delete(1.0, tk.END)
        self.adicionar_log("🗑️ Log limpo", "info")
    
    def formatar_bytes(self, bytes):
        """Formata bytes para leitura humana"""
        for unidade in ['B', 'KB', 'MB', 'GB']:
            if bytes < 1024:
                return f"{bytes:.2f} {unidade}"
            bytes /= 1024
        return f"{bytes:.2f} TB"
    
    def fechar_aplicacao(self):
        """Fecha a aplicação de forma segura"""
        if self.servidor_ativo:
            resposta = messagebox.askyesno("Confirmar", 
                                          "Servidor está ativo. Deseja realmente sair?")
            if resposta:
                self.parar_servidor()
                self.root.destroy()
        else:
            self.root.destroy()


def main():
    root = tk.Tk()
    app = ServidorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()