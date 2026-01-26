"""
Sistema de Transmissão Segura de Ficheiros via SSH
Servidor - Recebe e reconstrói ficheiros transmitidos
Autor: Baseado no projeto de Iuri Malacute
"""

import socket
import hashlib
import struct
import os
import json
from datetime import datetime
from pathlib import Path

class ServidorTransmissao:
    def __init__(self, host='0.0.0.0', porta=5555):
        self.host = host
        self.porta = porta
        self.pacotes_recebidos = {}
        self.diretorio_recepcao = Path("ficheiros_recebidos")
        self.diretorio_logs = Path("logs")
        
        # Criar diretórios necessários
        self.diretorio_recepcao.mkdir(exist_ok=True)
        self.diretorio_logs.mkdir(exist_ok=True)
        
        self.socket_servidor = None
        
    def iniciar(self):
        """Inicia o servidor e aguarda conexões"""
        self.socket_servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket_servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket_servidor.bind((self.host, self.porta))
        self.socket_servidor.listen(5)
        
        print(f"[SERVIDOR] Iniciado em {self.host}:{self.porta}")
        print(f"[SERVIDOR] Aguardando conexões...")
        
        try:
            while True:
                cliente_socket, endereco = self.socket_servidor.accept()
                print(f"\n[CONEXÃO] Cliente conectado: {endereco}")
                self.processar_cliente(cliente_socket, endereco)
        except KeyboardInterrupt:
            print("\n[SERVIDOR] Encerrando...")
        finally:
            if self.socket_servidor:
                self.socket_servidor.close()
    
    def processar_cliente(self, cliente_socket, endereco):
        """Processa a transmissão de um cliente"""
        try:
            # Receber metadados do ficheiro
            metadados = self.receber_metadados(cliente_socket)
            if not metadados:
                return
            
            nome_ficheiro = metadados['nome_ficheiro']
            total_pacotes = metadados['total_pacotes']
            tamanho_ficheiro = metadados['tamanho_ficheiro']
            hash_original = metadados['hash_sha256']
            
            print(f"[METADADOS] Ficheiro: {nome_ficheiro}")
            print(f"[METADADOS] Tamanho: {tamanho_ficheiro} bytes")
            print(f"[METADADOS] Total de pacotes: {total_pacotes}")
            print(f"[METADADOS] Hash SHA-256: {hash_original}")
            
            # Receber pacotes
            self.pacotes_recebidos = {}
            pacotes_corrompidos = []
            
            for i in range(total_pacotes):
                pacote = self.receber_pacote(cliente_socket)
                if pacote:
                    id_pacote = pacote['id']
                    dados = pacote['dados']
                    checksum_recebido = pacote['checksum']
                    
                    # Validar checksum
                    checksum_calculado = self.calcular_checksum(dados)
                    
                    if checksum_calculado == checksum_recebido:
                        self.pacotes_recebidos[id_pacote] = dados
                        print(f"[PACOTE {id_pacote+1}/{total_pacotes}] ✓ Válido")
                    else:
                        pacotes_corrompidos.append(id_pacote)
                        print(f"[PACOTE {id_pacote+1}/{total_pacotes}] ✗ Corrompido")
            
            # Reconstruir ficheiro
            if len(pacotes_corrompidos) == 0:
                ficheiro_reconstruido = self.reconstruir_ficheiro(total_pacotes)
                caminho_ficheiro = self.diretorio_recepcao / nome_ficheiro
                
                with open(caminho_ficheiro, 'wb') as f:
                    f.write(ficheiro_reconstruido)
                
                # Validar integridade final
                hash_reconstruido = self.calcular_hash_sha256(ficheiro_reconstruido)
                
                if hash_reconstruido == hash_original:
                    print(f"\n[SUCESSO] Ficheiro reconstruído com sucesso!")
                    print(f"[SUCESSO] Guardado em: {caminho_ficheiro}")
                    print(f"[VALIDAÇÃO] Hash corresponde ao original ✓")
                    self.enviar_confirmacao(cliente_socket, True)
                else:
                    print(f"\n[ERRO] Hash do ficheiro não corresponde!")
                    print(f"[ERRO] Esperado: {hash_original}")
                    print(f"[ERRO] Recebido: {hash_reconstruido}")
                    self.enviar_confirmacao(cliente_socket, False)
            else:
                print(f"\n[ERRO] {len(pacotes_corrompidos)} pacotes corrompidos")
                print(f"[ERRO] IDs dos pacotes: {pacotes_corrompidos}")
                self.enviar_confirmacao(cliente_socket, False)
            
            # Gerar relatório
            self.gerar_relatorio(metadados, pacotes_corrompidos, endereco)
            
        except Exception as e:
            print(f"[ERRO] Erro ao processar cliente: {e}")
        finally:
            cliente_socket.close()
            print(f"[DESCONEXÃO] Cliente {endereco} desconectado\n")
    
    def receber_metadados(self, socket_cliente):
        """Recebe os metadados do ficheiro"""
        try:
            tamanho_dados = struct.unpack('>I', socket_cliente.recv(4))[0]
            dados_json = socket_cliente.recv(tamanho_dados).decode('utf-8')
            return json.loads(dados_json)
        except Exception as e:
            print(f"[ERRO] Falha ao receber metadados: {e}")
            return None
    
    def receber_pacote(self, socket_cliente):
        """Recebe um pacote de dados"""
        try:
            # Receber cabeçalho: id (4 bytes) + tamanho (4 bytes) + checksum (4 bytes)
            cabecalho = socket_cliente.recv(12)
            if len(cabecalho) < 12:
                return None
            
            id_pacote, tamanho_dados, checksum = struct.unpack('>III', cabecalho)
            
            # Receber dados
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
            print(f"[ERRO] Falha ao receber pacote: {e}")
            return None
    
    def calcular_checksum(self, dados):
        """Calcula checksum simples dos dados"""
        return sum(dados) % (2**32)
    
    def calcular_hash_sha256(self, dados):
        """Calcula hash SHA-256 dos dados"""
        return hashlib.sha256(dados).hexdigest()
    
    def reconstruir_ficheiro(self, total_pacotes):
        """Reconstrói o ficheiro a partir dos pacotes"""
        ficheiro_completo = b''
        for i in range(total_pacotes):
            if i in self.pacotes_recebidos:
                ficheiro_completo += self.pacotes_recebidos[i]
        return ficheiro_completo
    
    def enviar_confirmacao(self, socket_cliente, sucesso):
        """Envia confirmação de recepção ao cliente"""
        try:
            confirmacao = struct.pack('?', sucesso)
            socket_cliente.send(confirmacao)
        except:
            pass
    
    def gerar_relatorio(self, metadados, pacotes_corrompidos, endereco):
        """Gera relatório da transmissão"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_relatorio = f"relatorio_{timestamp}.txt"
        caminho_relatorio = self.diretorio_logs / nome_relatorio
        
        with open(caminho_relatorio, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("RELATÓRIO DE TRANSMISSÃO DE FICHEIRO\n")
            f.write("=" * 60 + "\n\n")
            f.write(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Cliente: {endereco}\n\n")
            f.write("METADADOS DO FICHEIRO:\n")
            f.write(f"  Nome: {metadados['nome_ficheiro']}\n")
            f.write(f"  Tamanho: {metadados['tamanho_ficheiro']} bytes\n")
            f.write(f"  Total de pacotes: {metadados['total_pacotes']}\n")
            f.write(f"  Hash SHA-256: {metadados['hash_sha256']}\n\n")
            f.write("RESULTADO DA TRANSMISSÃO:\n")
            f.write(f"  Pacotes recebidos: {len(self.pacotes_recebidos)}\n")
            f.write(f"  Pacotes corrompidos: {len(pacotes_corrompidos)}\n")
            if pacotes_corrompidos:
                f.write(f"  IDs corrompidos: {pacotes_corrompidos}\n")
            f.write(f"  Status: {'SUCESSO' if not pacotes_corrompidos else 'FALHA'}\n")
            f.write("=" * 60 + "\n")
        
        print(f"[RELATÓRIO] Guardado em: {caminho_relatorio}")

if __name__ == "__main__":
    servidor = ServidorTransmissao(host='0.0.0.0', porta=5555)
    servidor.iniciar()