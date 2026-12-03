#!/usr/bin/env python3
"""BOTIZIN - run the already-verified tunnel-client 0.0.20 in FOREGROUND.

This keeps the Debian PRoot session alive so the tunnel process cannot disappear
when an enclosing 'proot-distro login -- python ...' returns. It does NOT
replace or stop the old v0.0.19, supervisor, SSH, or MCP. For remote testing only.
Use a dedicated SSH window and leave it open while ChatGPT checks the connector.
"""
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT=Path("/root/botizin-tunnel")
BINARY=ROOT/"isolated-v0.0.20"/"tunnel-client"
KEY=Path("/root/.botizin-tunnel-key")
PORT=18081

def listening(port):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=2):
            return True
    except OSError:
        return False

def ready():
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open("http://127.0.0.1:18081/readyz",timeout=4) as response:
            return response.status
    except urllib.error.HTTPError as e:
        return e.code
    except (OSError,ValueError,urllib.error.URLError):
        return 0

def main():
    if os.geteuid()!=0 or not (BINARY.is_file() and KEY.is_file()):
        print("PARADO: binario v0.0.20 verificado ou chave local ausente.")
        return 2
    if not listening(8022) or not listening(8765):
        print("PARADO: SSH 8022 ou MCP 8765 indisponivel.")
        return 2
    if listening(PORT):
        print("PARADO: a porta 18081 ja esta ocupada; nada sera encerrado.")
        return 2
    check=subprocess.run([str(BINARY),"--version"],capture_output=True,text=True,timeout=8)
    if check.returncode!=0 or "0.0.20" not in (check.stdout+" "+check.stderr):
        print("PARADO: binario nao confirmou v0.0.20.")
        return 2
    env=os.environ.copy()
    env["CONTROL_PLANE_API_KEY"]=KEY.read_text(encoding="utf-8").strip()
    env["HEALTH_LISTEN_ADDR"]="127.0.0.1:18081"
    if len(env["CONTROL_PLANE_API_KEY"])<30:
        print("PARADO: credencial local nao reconhecida.")
        return 2
    # Deliberately no unverified MCP_OAUTH_DISCOVERY flag here.
    logfile=ROOT/"isolated-v0.0.20"/"foreground.log"
    os.umask(0o077)
    print("Iniciando cliente v0.0.20 em 18081 com sessao SSH persistente.",flush=True)
    with logfile.open("ab") as log:
        child=subprocess.Popen([str(BINARY),"run","--profile","botizin-a22",
                                "--health.listen-addr","127.0.0.1:18081"],
            cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,
            stderr=subprocess.STDOUT,env=env)
        del env
        try:
            for i in range(36):
                if child.poll() is not None:
                    print("FALHOU: cliente encerrou. Log privado no A22. Nenhum processo antigo alterado.",flush=True)
                    return 2
                code=ready()
                if code==200:
                    print("APROVADO: porta 18081 pronta. MANTENHA ESTA SESSAO SSH ABERTA.",flush=True)
                    print("Aguardando verificacao externa; Ctrl+C encerra somente este cliente de teste.",flush=True)
                    return child.wait()
                time.sleep(2)
            print("PARADO: 18081 nao ficou pronta. Cliente de teste sera encerrado.",flush=True)
        except KeyboardInterrupt:
            print("Encerrando somente o cliente 0.0.20 de teste.",flush=True)
        finally:
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    print("ATENCAO: cliente de teste nao encerrou; verificar porta 18081.",flush=True)
    return 2

if __name__=="__main__":
    sys.exit(main())
