"""
Sistema de Transmissão Segura de Ficheiros via SSH
Cliente - Fragmenta e envia ficheiros
Autor: Baseado no projeto de Iuri Malacute
"""

import socket
import hashlib
import struct
import os
import json
from pathlib import Path

class ClienteTransmissao:
    def __init__(self, host_servidor='localhost', porta_servidor=5555):
        self.host_servidor = host_servidor
        self.porta_servidor = porta_servidor
        self.tamanho_pacote = 8192  # 8 KB por pacote
        self.socket_cliente = None
    
    def conectar(self):
        """Estabelece conexão com o servidor"""
        try:
            self.socket_cliente = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket_cliente.connect((self.host_servidor, self.porta_servidor))
            print(f"[CLIENTE] Conectado ao servidor {self.host_servidor}:{self.porta_servidor}")
            return True
        except Exception as e:
            print(f"[ERRO] Falha na conexão: {e}")
            return False
    
    def enviar_ficheiro(self, caminho_ficheiro):
        """Envia um ficheiro para o servidor"""
        if not os.path.exists(caminho_ficheiro):
            print(f"[ERRO] Ficheiro não encontrado: {caminho_ficheiro}")
            return False
        
        if not self.conectar():
            return False
        
        try:
            # Ler o ficheiro
            with open(caminho_ficheiro, 'rb') as f:
                dados_ficheiro = f.read()
            
            nome_ficheiro = os.path.basename(caminho_ficheiro)
            tamanho_ficheiro = len(dados_ficheiro)
            
            print(f"\n[FICHEIRO] Nome: {nome_ficheiro}")
            print(f"[FICHEIRO] Tamanho: {tamanho_ficheiro} bytes")
            
            # Calcular hash SHA-256
            hash_sha256 = self.calcular_hash_sha256(dados_ficheiro)
            print(f"[FICHEIRO] Hash SHA-256: {hash_sha256}")
            
            # Fragmentar ficheiro
            pacotes = self.fragmentar_ficheiro(dados_ficheiro)
            total_pacotes = len(pacotes)
            
            print(f"[FRAGMENTAÇÃO] Total de pacotes: {total_pacotes}")
            print(f"[FRAGMENTAÇÃO] Tamanho do pacote: {self.tamanho_pacote} bytes")
            
            # Enviar metadados
            metadados = {
                'nome_ficheiro': nome_ficheiro,
                'tamanho_ficheiro': tamanho_ficheiro,
                'total_pacotes': total_pacotes,
                'hash_sha256': hash_sha256
            }
            self.enviar_metadados(metadados)
            
            # Enviar pacotes
            print("\n[TRANSMISSÃO] Iniciando envio de pacotes...")
            for id_pacote, dados_pacote in enumerate(pacotes):
                self.enviar_pacote(id_pacote, dados_pacote, total_pacotes)
            
            print("\n[TRANSMISSÃO] Todos os pacotes enviados!")
            
            # Aguardar confirmação
            confirmacao = self.receber_confirmacao()
            if confirmacao:
                print("[SUCESSO] Servidor confirmou recepção com sucesso! ✓")
            else:
                print("[AVISO] Servidor reportou problemas na recepção")
            
            return confirmacao
            
        except Exception as e:
            print(f"[ERRO] Erro durante transmissão: {e}")
            return False
        finally:
            if self.socket_cliente:
                self.socket_cliente.close()
                print("[CLIENTE] Conexão encerrada")
    
    def fragmentar_ficheiro(self, dados):
        """Fragmenta o ficheiro em pacotes"""
        pacotes = []
        offset = 0
        
        while offset < len(dados):
            fim = min(offset + self.tamanho_pacote, len(dados))
            pacote = dados[offset:fim]
            pacotes.append(pacote)
            offset = fim
        
        return pacotes
    
    def enviar_metadados(self, metadados):
        """Envia os metadados do ficheiro"""
        dados_json = json.dumps(metadados).encode('utf-8')
        tamanho = len(dados_json)
        
        # Enviar tamanho dos metadados (4 bytes) + dados JSON
        self.socket_cliente.send(struct.pack('>I', tamanho))
        self.socket_cliente.send(dados_json)
        
        print("[METADADOS] Enviados ao servidor")
    
    def enviar_pacote(self, id_pacote, dados, total_pacotes):
        """Envia um pacote de dados"""
        checksum = self.calcular_checksum(dados)
        tamanho_dados = len(dados)
        
        # Cabeçalho: id (4 bytes) + tamanho (4 bytes) + checksum (4 bytes)
        cabecalho = struct.pack('>III', id_pacote, tamanho_dados, checksum)
        
        # Enviar cabeçalho + dados
        self.socket_cliente.send(cabecalho)
        self.socket_cliente.send(dados)
        
        # Mostrar progresso
        percentagem = ((id_pacote + 1) / total_pacotes) * 100
        print(f"[PACOTE {id_pacote+1}/{total_pacotes}] Enviado ({percentagem:.1f}%)")
    
    def calcular_checksum(self, dados):
        """Calcula checksum simples dos dados"""
        return sum(dados) % (2**32)
    
    def calcular_hash_sha256(self, dados):
        """Calcula hash SHA-256 dos dados"""
        return hashlib.sha256(dados).hexdigest()
    
    def receber_confirmacao(self):
        """Recebe confirmação do servidor"""
        try:
            confirmacao = struct.unpack('?', self.socket_cliente.recv(1))[0]
            return confirmacao
        except:
            return False

def menu_principal():
    """Menu interativo do cliente"""
    print("=" * 60)
    print("SISTEMA DE TRANSMISSÃO SEGURA DE FICHEIROS")
    print("Cliente - Envio de Ficheiros")
    print("=" * 60)
    
    host = input("\nEndereço do servidor [localhost]: ").strip() or "localhost"
    porta = input("Porta do servidor [5555]: ").strip() or "5555"
    porta = int(porta)
    
    cliente = ClienteTransmissao(host_servidor=host, porta_servidor=porta)
    
    while True:
        print("\n" + "=" * 60)
        print("MENU PRINCIPAL")
        print("=" * 60)
        print("1. Enviar ficheiro")
        print("2. Alterar configurações de servidor")
        print("3. Sair")
        print("=" * 60)
        
        opcao = input("\nEscolha uma opção: ").strip()
        
        if opcao == '1':
            caminho = input("\nCaminho do ficheiro a enviar: ").strip()
            if caminho:
                print("\n" + "-" * 60)
                sucesso = cliente.enviar_ficheiro(caminho)
                print("-" * 60)
                if sucesso:
                    input("\nPressione Enter para continuar...")
                else:
                    input("\nErro no envio. Pressione Enter para continuar...")
        
        elif opcao == '2':
            host = input("\nNovo endereço do servidor: ").strip()
            porta = int(input("Nova porta do servidor: ").strip())
            cliente = ClienteTransmissao(host_servidor=host, porta_servidor=porta)
            print("\nConfigurações atualizadas!")
        
        elif opcao == '3':
            print("\nEncerrando cliente...")
            break
        
        else:
            print("\nOpção inválida!")

if __name__ == "__main__":
    menu_principal()