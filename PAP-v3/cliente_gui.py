"""
Interface Gráfica do Cliente - Sistema de Transmissão Segura
Autor: Baseado no projeto de Iuri Malacute
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import socket
import hashlib
import struct
import json
import os
import threading
from pathlib import Path
from datetime import datetime

try:
    from ssh_tunnel import GerenciadorTunelSSH
    SSH_DISPONIVEL = True
except ImportError:
    SSH_DISPONIVEL = False
    print("⚠️ Módulo SSH não disponível. Instale: pip install paramiko")


class ClienteGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("📤 Cliente - Transmissão Segura de Ficheiros")
        self.root.geometry("900x700")
        self.root.resizable(True, True)
        
        # Variáveis
        self.ficheiro_selecionado = None
        self.socket_cliente = None
        self.tunel_ssh = None
        self.enviando = False
        
        # Configurar estilo
        self.configurar_estilo()
        
        # Criar interface
        self.criar_interface()
        
        # Log inicial
        self.adicionar_log("🎯 Cliente pronto para enviar ficheiros", "info")
        if not SSH_DISPONIVEL:
            self.adicionar_log("⚠️ SSH não disponível - apenas conexão direta", "warning")
    
    def configurar_estilo(self):
        """Configura o estilo visual"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Cores
        self.cor_primaria = "#667eea"
        self.cor_secundaria = "#764ba2"
        self.cor_sucesso = "#28a745"
        self.cor_erro = "#dc3545"
        self.cor_aviso = "#ffc107"
        
        # Configurar botões
        style.configure('Primary.TButton',
                       background=self.cor_primaria,
                       foreground='white',
                       padding=10,
                       font=('Segoe UI', 10, 'bold'))
        
        style.map('Primary.TButton',
                 background=[('active', self.cor_secundaria)])
    
    def criar_interface(self):
        """Cria a interface gráfica"""
        # Frame principal
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        
        # Título
        titulo_frame = ttk.Frame(main_frame)
        titulo_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(titulo_frame, text="📤 Cliente de Transmissão", 
                 font=('Segoe UI', 18, 'bold')).pack()
        ttk.Label(titulo_frame, text="Envie ficheiros de forma segura", 
                 font=('Segoe UI', 10)).pack()
        
        # Notebook (abas)
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        main_frame.rowconfigure(1, weight=1)
        
        # Aba 1: Configuração
        self.criar_aba_configuracao()
        
        # Aba 2: Envio
        self.criar_aba_envio()
        
        # Aba 3: Log
        self.criar_aba_log()
    
    def criar_aba_configuracao(self):
        """Cria aba de configuração"""
        frame = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(frame, text="⚙️ Configuração")
        
        # Configurações do Servidor
        servidor_frame = ttk.LabelFrame(frame, text="Servidor de Destino", padding="15")
        servidor_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        ttk.Label(servidor_frame, text="Endereço do Servidor:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.entry_servidor = ttk.Entry(servidor_frame, width=40)
        self.entry_servidor.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        self.entry_servidor.insert(0, "localhost")
        
        ttk.Label(servidor_frame, text="Porta do Servidor:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.entry_porta = ttk.Entry(servidor_frame, width=40)
        self.entry_porta.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        self.entry_porta.insert(0, "5555")
        
        servidor_frame.columnconfigure(1, weight=1)
        
        # Configurações SSH
        ssh_frame = ttk.LabelFrame(frame, text="Túnel SSH (Opcional)", padding="15")
        ssh_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        self.var_usar_ssh = tk.BooleanVar(value=False)
        self.check_ssh = ttk.Checkbutton(ssh_frame, text="Usar Túnel SSH", 
                                         variable=self.var_usar_ssh,
                                         command=self.toggle_ssh)
        self.check_ssh.grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        if not SSH_DISPONIVEL:
            self.check_ssh.config(state='disabled')
        
        ttk.Label(ssh_frame, text="Host SSH:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.entry_ssh_host = ttk.Entry(ssh_frame, width=40, state='disabled')
        self.entry_ssh_host.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        self.entry_ssh_host.insert(0, "localhost")
        
        ttk.Label(ssh_frame, text="Porta SSH:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.entry_ssh_porta = ttk.Entry(ssh_frame, width=40, state='disabled')
        self.entry_ssh_porta.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        self.entry_ssh_porta.insert(0, "22")
        
        ttk.Label(ssh_frame, text="Usuário SSH:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.entry_ssh_usuario = ttk.Entry(ssh_frame, width=40, state='disabled')
        self.entry_ssh_usuario.grid(row=3, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        
        ttk.Label(ssh_frame, text="Senha SSH:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.entry_ssh_senha = ttk.Entry(ssh_frame, width=40, show="*", state='disabled')
        self.entry_ssh_senha.grid(row=4, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        
        ssh_frame.columnconfigure(1, weight=1)
        
        # Informação
        info_frame = ttk.Frame(frame)
        info_frame.grid(row=2, column=0, sticky=(tk.W, tk.E))
        
        info_text = ("💡 Dica: Para testes locais, use 'localhost'. "
                    "Para rede local, use o IP do servidor (ex: 192.168.1.100)")
        ttk.Label(info_frame, text=info_text, wraplength=600, 
                 foreground='#666', font=('Segoe UI', 9)).pack(pady=10)
    
    def criar_aba_envio(self):
        """Cria aba de envio"""
        frame = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(frame, text="📤 Enviar Ficheiro")
        
        # Seleção de ficheiro
        ficheiro_frame = ttk.LabelFrame(frame, text="Ficheiro a Enviar", padding="15")
        ficheiro_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        ficheiro_frame.columnconfigure(0, weight=1)
        
        self.label_ficheiro = ttk.Label(ficheiro_frame, 
                                        text="📁 Nenhum ficheiro selecionado",
                                        font=('Segoe UI', 10))
        self.label_ficheiro.grid(row=0, column=0, sticky=tk.W, pady=(0, 10))
        
        ttk.Button(ficheiro_frame, text="Selecionar Ficheiro", 
                  command=self.selecionar_ficheiro,
                  style='Primary.TButton').grid(row=1, column=0, pady=5)
        
        # Informações do ficheiro
        self.info_frame = ttk.Frame(ficheiro_frame)
        self.info_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # Progresso
        progresso_frame = ttk.LabelFrame(frame, text="Progresso de Envio", padding="15")
        progresso_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        progresso_frame.columnconfigure(0, weight=1)
        
        self.progress_bar = ttk.Progressbar(progresso_frame, mode='determinate', length=500)
        self.progress_bar.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        
        self.label_progresso = ttk.Label(progresso_frame, text="Aguardando envio...")
        self.label_progresso.grid(row=1, column=0, sticky=tk.W)
        
        # Botões de ação
        botoes_frame = ttk.Frame(frame)
        botoes_frame.grid(row=2, column=0, sticky=(tk.W, tk.E))
        
        self.btn_enviar = ttk.Button(botoes_frame, text="🚀 Enviar Ficheiro",
                                     command=self.iniciar_envio,
                                     style='Primary.TButton',
                                     state='disabled')
        self.btn_enviar.pack(side=tk.LEFT, padx=5)
        
        self.btn_cancelar = ttk.Button(botoes_frame, text="❌ Cancelar",
                                       command=self.cancelar_envio,
                                       state='disabled')
        self.btn_cancelar.pack(side=tk.LEFT)
    
    def criar_aba_log(self):
        """Cria aba de log"""
        frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(frame, text="📋 Log")
        
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(frame, height=25, 
                                                  font=('Consolas', 9))
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Tags para cores
        self.log_text.tag_config('info', foreground='#0066cc')
        self.log_text.tag_config('success', foreground='#28a745')
        self.log_text.tag_config('error', foreground='#dc3545')
        self.log_text.tag_config('warning', foreground='#ffc107')
        
        # Botão limpar log
        ttk.Button(frame, text="🗑️ Limpar Log", 
                  command=self.limpar_log).grid(row=1, column=0, pady=10)
    
    def toggle_ssh(self):
        """Ativa/desativa campos SSH"""
        estado = 'normal' if self.var_usar_ssh.get() else 'disabled'
        self.entry_ssh_host.config(state=estado)
        self.entry_ssh_porta.config(state=estado)
        self.entry_ssh_usuario.config(state=estado)
        self.entry_ssh_senha.config(state=estado)
    
    def selecionar_ficheiro(self):
        """Seleciona ficheiro para envio"""
        ficheiro = filedialog.askopenfilename(
            title="Selecionar Ficheiro",
            filetypes=[
                ("Todos os ficheiros", "*.*"),
                ("Imagens", "*.png *.jpg *.bmp *.gif"),
                ("Documentos", "*.pdf *.docx *.txt")
            ]
        )
        
        if ficheiro:
            self.ficheiro_selecionado = ficheiro
            nome = os.path.basename(ficheiro)
            tamanho = os.path.getsize(ficheiro)
            
            self.label_ficheiro.config(text=f"✅ {nome}")
            self.btn_enviar.config(state='normal')
            
            # Mostrar informações
            for widget in self.info_frame.winfo_children():
                widget.destroy()
            
            ttk.Label(self.info_frame, 
                     text=f"Nome: {nome}").grid(row=0, column=0, sticky=tk.W, pady=2)
            ttk.Label(self.info_frame, 
                     text=f"Tamanho: {self.formatar_bytes(tamanho)}").grid(row=1, column=0, sticky=tk.W, pady=2)
            
            self.adicionar_log(f"✅ Ficheiro selecionado: {nome} ({self.formatar_bytes(tamanho)})", "success")
    
    def iniciar_envio(self):
        """Inicia o envio do ficheiro"""
        if not self.ficheiro_selecionado:
            messagebox.showwarning("Aviso", "Selecione um ficheiro primeiro!")
            return
        
        # Validar configurações
        if not self.validar_configuracoes():
            return
        
        # Desabilitar botões
        self.btn_enviar.config(state='disabled')
        self.btn_cancelar.config(state='normal')
        self.enviando = True
        
        # Iniciar thread de envio
        thread = threading.Thread(target=self.enviar_ficheiro, daemon=True)
        thread.start()
    
    def validar_configuracoes(self):
        """Valida as configurações antes de enviar"""
        try:
            porta = int(self.entry_porta.get())
            if porta < 1 or porta > 65535:
                raise ValueError("Porta inválida")
        except ValueError:
            messagebox.showerror("Erro", "Porta inválida! Use um número entre 1 e 65535.")
            return False
        
        if self.var_usar_ssh.get():
            if not self.entry_ssh_usuario.get() or not self.entry_ssh_senha.get():
                messagebox.showerror("Erro", "Configure usuário e senha SSH!")
                return False
        
        return True
    
    def enviar_ficheiro(self):
        """Envia o ficheiro (executa em thread separada)"""
        try:
            # Obter configurações
            servidor_host = self.entry_servidor.get()
            servidor_porta = int(self.entry_porta.get())
            usar_ssh = self.var_usar_ssh.get()
            
            # Criar conexão (com ou sem SSH)
            if usar_ssh and SSH_DISPONIVEL:
                host_final, porta_final, self.tunel_ssh = GerenciadorTunelSSH.criar_conexao_segura(
                    servidor_host=servidor_host,
                    servidor_porta=servidor_porta,
                    usar_ssh=True,
                    ssh_host=self.entry_ssh_host.get(),
                    ssh_porta=int(self.entry_ssh_porta.get()),
                    ssh_usuario=self.entry_ssh_usuario.get(),
                    ssh_senha=self.entry_ssh_senha.get(),
                    log_callback=lambda msg: self.adicionar_log(msg, 'info')
                )
                
                if not host_final:
                    self.adicionar_log("❌ Falha ao criar túnel SSH", "error")
                    self.finalizar_envio(False)
                    return
            else:
                host_final, porta_final = servidor_host, servidor_porta
                self.adicionar_log(f"📡 Conectando a {host_final}:{porta_final}...", "info")
            
            # Conectar ao servidor
            self.socket_cliente = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket_cliente.connect((host_final, porta_final))
            
            self.adicionar_log(f"✅ Conectado ao servidor!", "success")
            
            # Ler ficheiro
            with open(self.ficheiro_selecionado, 'rb') as f:
                dados_ficheiro = f.read()
            
            nome_ficheiro = os.path.basename(self.ficheiro_selecionado)
            tamanho_ficheiro = len(dados_ficheiro)
            
            # Calcular hash
            hash_sha256 = hashlib.sha256(dados_ficheiro).hexdigest()
            self.adicionar_log(f"🔐 Hash SHA-256: {hash_sha256[:32]}...", "info")
            
            # Fragmentar
            tamanho_pacote = 8192
            pacotes = self.fragmentar_ficheiro(dados_ficheiro, tamanho_pacote)
            total_pacotes = len(pacotes)
            
            self.adicionar_log(f"📦 Ficheiro fragmentado em {total_pacotes} pacotes", "info")
            
            # Enviar metadados
            metadados = {
                'nome_ficheiro': nome_ficheiro,
                'tamanho_ficheiro': tamanho_ficheiro,
                'total_pacotes': total_pacotes,
                'hash_sha256': hash_sha256
            }
            self.enviar_metadados(metadados)
            
            # Enviar pacotes
            self.atualizar_progresso(0, "Enviando pacotes...")
            
            for i, pacote in enumerate(pacotes):
                if not self.enviando:
                    self.adicionar_log("❌ Envio cancelado pelo usuário", "warning")
                    break
                
                self.enviar_pacote(i, pacote)
                progresso = ((i + 1) / total_pacotes) * 100
                self.atualizar_progresso(progresso, f"Pacote {i+1}/{total_pacotes}")
            
            if self.enviando:
                # Receber confirmação
                confirmacao = struct.unpack('?', self.socket_cliente.recv(1))[0]
                
                if confirmacao:
                    self.adicionar_log("🎉 Ficheiro enviado com sucesso!", "success")
                    self.finalizar_envio(True)
                else:
                    self.adicionar_log("⚠️ Servidor reportou problemas", "warning")
                    self.finalizar_envio(False)
            
        except ConnectionRefusedError:
            self.adicionar_log("❌ Conexão recusada - Verifique se o servidor está ligado", "error")
            self.finalizar_envio(False)
        except Exception as e:
            self.adicionar_log(f"❌ Erro: {str(e)}", "error")
            self.finalizar_envio(False)
        finally:
            if self.socket_cliente:
                self.socket_cliente.close()
            if self.tunel_ssh:
                GerenciadorTunelSSH.fechar_conexao(self.tunel_ssh)
                self.tunel_ssh = None
    
    def fragmentar_ficheiro(self, dados, tamanho_pacote):
        """Fragmenta ficheiro em pacotes"""
        pacotes = []
        offset = 0
        while offset < len(dados):
            fim = min(offset + tamanho_pacote, len(dados))
            pacotes.append(dados[offset:fim])
            offset = fim
        return pacotes
    
    def enviar_metadados(self, metadados):
        """Envia metadados do ficheiro"""
        dados_json = json.dumps(metadados).encode('utf-8')
        tamanho = len(dados_json)
        self.socket_cliente.send(struct.pack('>I', tamanho))
        self.socket_cliente.send(dados_json)
    
    def enviar_pacote(self, id_pacote, dados):
        """Envia um pacote"""
        checksum = sum(dados) % (2**32)
        tamanho_dados = len(dados)
        cabecalho = struct.pack('>III', id_pacote, tamanho_dados, checksum)
        self.socket_cliente.send(cabecalho)
        self.socket_cliente.send(dados)
    
    def cancelar_envio(self):
        """Cancela o envio em progresso"""
        self.enviando = False
        self.btn_cancelar.config(state='disabled')
    
    def finalizar_envio(self, sucesso):
        """Finaliza o processo de envio"""
        self.enviando = False
        self.root.after(0, lambda: self.btn_enviar.config(state='normal'))
        self.root.after(0, lambda: self.btn_cancelar.config(state='disabled'))
        
        if sucesso:
            self.root.after(0, lambda: messagebox.showinfo("Sucesso", "Ficheiro enviado com sucesso!"))
    
    def atualizar_progresso(self, valor, texto):
        """Atualiza barra de progresso"""
        self.root.after(0, lambda: self.progress_bar.config(value=valor))
        self.root.after(0, lambda: self.label_progresso.config(text=texto))
    
    def adicionar_log(self, mensagem, tipo='info'):
        """Adiciona mensagem ao log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        msg = f"[{timestamp}] {mensagem}\n"
        
        self.root.after(0, lambda: self.log_text.insert(tk.END, msg, tipo))
        self.root.after(0, lambda: self.log_text.see(tk.END))
    
    def limpar_log(self):
        """Limpa o log"""
        self.log_text.delete(1.0, tk.END)
        self.adicionar_log("🎯 Log limpo", "info")
    
    def formatar_bytes(self, bytes):
        """Formata bytes para leitura humana"""
        for unidade in ['B', 'KB', 'MB', 'GB']:
            if bytes < 1024:
                return f"{bytes:.2f} {unidade}"
            bytes /= 1024
        return f"{bytes:.2f} TB"


def main():
    root = tk.Tk()
    app = ClienteGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()