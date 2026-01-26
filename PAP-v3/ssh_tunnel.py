"""
Módulo de Gerenciamento de Túnel SSH
Autor: Baseado no projeto de Iuri Malacute
"""

import paramiko
import socket
import threading
import time
from typing import Optional, Callable


class TunelSSH:
    """Gerencia túnel SSH para comunicação segura"""
    
    def __init__(self, ssh_host: str, ssh_port: int, ssh_user: str, 
                 ssh_password: str, remote_host: str, remote_port: int,
                 local_port: int = 0):
        """
        Inicializa o túnel SSH
        
        Args:
            ssh_host: Host do servidor SSH
            ssh_port: Porta SSH (geralmente 22)
            ssh_user: Usuário SSH
            ssh_password: Senha SSH
            remote_host: Host remoto para encaminhar
            remote_port: Porta remota para encaminhar
            local_port: Porta local (0 = automático)
        """
        self.ssh_host = ssh_host
        self.ssh_port = ssh_port
        self.ssh_user = ssh_user
        self.ssh_password = ssh_password
        self.remote_host = remote_host
        self.remote_port = remote_port
        self.local_port = local_port
        
        self.ssh_client: Optional[paramiko.SSHClient] = None
        self.transport: Optional[paramiko.Transport] = None
        self.tunnel_thread: Optional[threading.Thread] = None
        self.local_socket: Optional[socket.socket] = None
        self.running = False
        self.connected = False
        
        self.log_callback: Optional[Callable] = None
    
    def set_log_callback(self, callback: Callable):
        """Define callback para logs"""
        self.log_callback = callback
    
    def _log(self, message: str):
        """Envia log se callback definido"""
        if self.log_callback:
            self.log_callback(message)
    
    def conectar(self) -> bool:
        """
        Estabelece conexão SSH
        
        Returns:
            True se conexão bem-sucedida
        """
        try:
            self._log("🔐 Conectando ao servidor SSH...")
            
            # Criar cliente SSH
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            # Conectar ao servidor SSH
            self.ssh_client.connect(
                hostname=self.ssh_host,
                port=self.ssh_port,
                username=self.ssh_user,
                password=self.ssh_password,
                timeout=10
            )
            
            self.transport = self.ssh_client.get_transport()
            self.connected = True
            
            self._log(f"✅ Conectado ao SSH: {self.ssh_user}@{self.ssh_host}:{self.ssh_port}")
            return True
            
        except paramiko.AuthenticationException:
            self._log("❌ Erro de autenticação SSH - Verifique usuário/senha")
            return False
        except paramiko.SSHException as e:
            self._log(f"❌ Erro SSH: {str(e)}")
            return False
        except socket.timeout:
            self._log("❌ Timeout na conexão SSH")
            return False
        except Exception as e:
            self._log(f"❌ Erro ao conectar SSH: {str(e)}")
            return False
    
    def criar_tunel(self) -> Optional[int]:
        """
        Cria túnel SSH port forwarding
        
        Returns:
            Porta local do túnel ou None se falhar
        """
        if not self.connected or not self.transport:
            self._log("❌ SSH não conectado")
            return None
        
        try:
            # Criar socket local
            self.local_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.local_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Bind em porta disponível
            self.local_socket.bind(('127.0.0.1', self.local_port))
            self.local_socket.listen(5)
            
            # Obter porta atribuída
            self.local_port = self.local_socket.getsockname()[1]
            
            self._log(f"🔧 Túnel SSH criado: localhost:{self.local_port} → "
                     f"{self.remote_host}:{self.remote_port}")
            
            # Iniciar thread de forwarding
            self.running = True
            self.tunnel_thread = threading.Thread(target=self._forward_tunnel, daemon=True)
            self.tunnel_thread.start()
            
            return self.local_port
            
        except Exception as e:
            self._log(f"❌ Erro ao criar túnel: {str(e)}")
            return None
    
    def _forward_tunnel(self):
        """Thread que gerencia o port forwarding"""
        while self.running:
            try:
                # Aceitar conexão local
                local_conn, addr = self.local_socket.accept()
                self._log(f"🔗 Nova conexão local de {addr}")
                
                # Criar canal SSH para remote
                try:
                    channel = self.transport.open_channel(
                        'direct-tcpip',
                        (self.remote_host, self.remote_port),
                        addr
                    )
                    
                    # Iniciar forwarding bidirecional
                    threading.Thread(
                        target=self._forward_data,
                        args=(local_conn, channel),
                        daemon=True
                    ).start()
                    
                except Exception as e:
                    self._log(f"❌ Erro ao criar canal SSH: {str(e)}")
                    local_conn.close()
                    
            except Exception as e:
                if self.running:
                    self._log(f"❌ Erro no túnel: {str(e)}")
                break
    
    def _forward_data(self, local_conn: socket.socket, channel: paramiko.Channel):
        """Encaminha dados entre conexão local e canal SSH"""
        try:
            # Thread para local → remote
            def forward_local_to_remote():
                while True:
                    data = local_conn.recv(8192)
                    if len(data) == 0:
                        break
                    channel.send(data)
            
            # Thread para remote → local
            def forward_remote_to_local():
                while True:
                    data = channel.recv(8192)
                    if len(data) == 0:
                        break
                    local_conn.send(data)
            
            t1 = threading.Thread(target=forward_local_to_remote, daemon=True)
            t2 = threading.Thread(target=forward_remote_to_local, daemon=True)
            
            t1.start()
            t2.start()
            
            t1.join()
            t2.join()
            
        except Exception as e:
            self._log(f"⚠️ Erro no forwarding: {str(e)}")
        finally:
            try:
                channel.close()
                local_conn.close()
            except:
                pass
    
    def desconectar(self):
        """Fecha túnel e conexão SSH"""
        self.running = False
        
        try:
            if self.local_socket:
                self.local_socket.close()
                self._log("🔌 Socket local fechado")
        except:
            pass
        
        try:
            if self.ssh_client:
                self.ssh_client.close()
                self._log("🔌 Conexão SSH fechada")
        except:
            pass
        
        self.connected = False
        self._log("✅ Túnel SSH desconectado")
    
    def is_connected(self) -> bool:
        """Verifica se túnel está ativo"""
        return self.connected and self.running


class GerenciadorTunelSSH:
    """Gerenciador simplificado de túnel SSH"""
    
    @staticmethod
    def criar_conexao_segura(
        servidor_host: str,
        servidor_porta: int,
        usar_ssh: bool,
        ssh_host: str = None,
        ssh_porta: int = 22,
        ssh_usuario: str = None,
        ssh_senha: str = None,
        log_callback: Callable = None
    ) -> tuple:
        """
        Cria conexão com ou sem SSH
        
        Returns:
            (host_final, porta_final, tunel_ssh ou None)
        """
        if not usar_ssh:
            if log_callback:
                log_callback("📡 Conectando diretamente (sem SSH)...")
            return (servidor_host, servidor_porta, None)
        
        # Criar túnel SSH
        if log_callback:
            log_callback("🔐 Criando túnel SSH...")
        
        tunel = TunelSSH(
            ssh_host=ssh_host,
            ssh_port=ssh_porta,
            ssh_user=ssh_usuario,
            ssh_password=ssh_senha,
            remote_host=servidor_host,
            remote_port=servidor_porta
        )
        
        if log_callback:
            tunel.set_log_callback(log_callback)
        
        # Conectar SSH
        if not tunel.conectar():
            return (None, None, None)
        
        # Criar túnel
        porta_local = tunel.criar_tunel()
        if not porta_local:
            tunel.desconectar()
            return (None, None, None)
        
        # Aguardar túnel ficar pronto
        time.sleep(0.5)
        
        return ('127.0.0.1', porta_local, tunel)
    
    @staticmethod
    def fechar_conexao(tunel: Optional[TunelSSH]):
        """Fecha túnel SSH se existir"""
        if tunel:
            tunel.desconectar()