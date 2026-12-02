#!/usr/bin/env python3
"""BOTIZIN A22: one-shot, fail-closed recovery of an unhealthy primary tunnel.

Runs in A22 Debian PRoot, via SSH from A35. Does not reboot Android, touch
Termux SSH, modify ESP32, kill unverified processes or expose credentials.
Uses a healthy temporary 18081 connection as a safety prerequisite.
"""
import argparse
import datetime as dt
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT=Path("/root/botizin-mcp")
TUNNEL_DIR=Path("/root/botizin-tunnel")
PRIMARY=18080
FALLBACK=18081
EXPECTED_REPO="Fernandodsrm/botizin-core-v2"
SUPERVISOR=ROOT/"botizin-supervisor.py"
DIAGNOSTIC=ROOT/"diagnostico_supervisor.py"
MCP=ROOT/".venv/bin/python"
SSH_PORT=8022


class Refuse(RuntimeError):
    pass


def say(message):
    print(message,flush=True)


def listening(port):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=1):
            return True
    except OSError:
        return False


def ready(port):
    url=f"http://127.0.0.1:{port}/readyz"
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"BOTIZIN-recovery/1"})
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req,timeout=3) as resp:
            return resp.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError,ValueError,urllib.error.URLError):
        return 0


def snapshot():
    output=[]
    for item in Path("/proc").iterdir():
        if not item.name.isdigit():
            continue
        pid=int(item.name)
        if pid==os.getpid():
            continue
        try:
            cmd=[s.decode("utf-8","replace") for s in
                 (item/"cmdline").read_bytes().split(b"\\0") if s]
            if not cmd:
                continue
            try:
                cwd=os.readlink(str(item/"cwd"))
            except OSError:
                cwd=""
            output.append((pid,cmd,cwd))
        except (OSError,ValueError):
            continue
    return output


def command_kind(pid,argv,cwd):
    if not argv:
        return None
    cmd=" ".join(argv[1:])
    if argv[0].rsplit("/",1)[-1] in ("sh","bash") and "while true" in cmd:
        if "cd /root/botizin-tunnel" in cmd and "tunnel-client" in cmd and "botizin-a22" in cmd:
            return "legacy_tunnel_loop"
        if "cd /root/botizin-mcp" in cmd and "servidor.py" in cmd:
            return "legacy_mcp_loop"
    if str(SUPERVISOR) in argv[1:] and argv[0].rsplit("/",1)[-1] in ("python","python3","python3.11"):
        return "supervisor"
    if "run" in argv and "--profile" in argv:
        i=argv.index("--profile")
        if i+1>=len(argv) or argv[i+1]!="botizin-a22":
            return None
        if argv[0] not in (str(TUNNEL_DIR/"tunnel-client"),"./tunnel-client"):
            return None
        if argv[0]=="./tunnel-client" and cwd!=str(TUNNEL_DIR):
            return None
        if "--health.listen-addr" in argv:
            j=argv.index("--health.listen-addr")
            if j+1>=len(argv):
                return None
            return "fallback" if argv[j+1].endswith(f":{FALLBACK}") else (
                "primary" if argv[j+1].endswith(f":{PRIMARY}") else None)
        try:
            env=(Path("/proc")/str(pid)/"environ").read_bytes()[:65536]
            tags=[x for x in env.split(b"\\0") if x.startswith(b"HEALTH_LISTEN_ADDR=")]
            if tags:
                return "fallback" if tags[0]==b"HEALTH_LISTEN_ADDR=127.0.0.1:18081" else (
                    "primary" if tags[0]==b"HEALTH_LISTEN_ADDR=127.0.0.1:18080" else None)
        except OSError:
            return None
        return "primary"
    return None


def inventory():
    found={k:[] for k in ("primary","fallback","supervisor","legacy_tunnel_loop","legacy_mcp_loop")}
    for pid,argv,cwd in snapshot():
        kind=command_kind(pid,argv,cwd)
        if kind:
            found[kind].append(pid)
    return found


def obtain_sources(ref):
    if not re.fullmatch("[0-9a-f]{40}",ref):
        raise Refuse("Commit inválido; exigir SHA imutável de 40 caracteres.")
    result={}
    for path,marker in (("supervisor_linux.py","def tunnel_command_verified"),
                        ("diagnostico_supervisor.py","def legacy_initiators")):
        url=("https://raw.githubusercontent.com/"+EXPECTED_REPO+"/"+ref+
             "/tools/a22/"+path)
        req=urllib.request.Request(url,headers={"User-Agent":"BOTIZIN-recovery/1"})
        with urllib.request.urlopen(req,timeout=20) as response:
            raw=response.read(100000)
        data=raw.decode("utf-8")
        compile(data,path,"exec")
        if marker not in data or len(data)<3000:
            raise Refuse("Arquivo GitHub diferente do esperado: "+path)
        result[path]=data
    return result


def signal_verified(pid,kind):
    if pid not in inventory()[kind]:
        raise Refuse("PID deixou de corresponder ao tipo seguro esperado: "+kind)
    os.kill(pid,signal.SIGTERM)
    say("Parada solicitada para "+kind+" PID "+str(pid))


def wait_unready(port,seconds=12):
    for _ in range(seconds):
        if not listening(port):
            return True
        time.sleep(1)
    return False


def new_supervisor():
    log=ROOT/"watchdog-proot-recovery.log"
    with log.open("ab") as output:
        proc=subprocess.Popen(["/usr/bin/python3",str(SUPERVISOR)],
            cwd=ROOT,stdin=subprocess.DEVNULL,stdout=output,
            stderr=subprocess.STDOUT,start_new_session=True)
    return proc.pid


def restore(backups):
    for target,backup in backups:
        if backup.exists():
            shutil.copy2(backup,target)
            os.chmod(target,0o700)


def apply(args):
    if os.geteuid()!=0 or not ROOT.is_dir():
        raise Refuse("Executar como root dentro do Debian PRoot do A22.")
    for item in (SUPERVISOR,DIAGNOSTIC,ROOT/"servidor.py",MCP,
                 TUNNEL_DIR/"tunnel-client",Path("/root/.config/tunnel-client/botizin-a22.yaml")):
        if not item.is_file():
            raise Refuse("Pré-requisito ausente: "+str(item))
    if not listening(SSH_PORT) or not listening(8765):
        raise Refuse("SSH 8022 ou MCP 8765 não está respondendo. Sem alterações.")
    h0,h1=ready(PRIMARY),ready(FALLBACK)
    inv=inventory()
    say("DIAGNÓSTICO: MCP=UP SSH=UP principal="+str(h0)+
        " contingência="+str(h1))
    say("Processos identificados (contagem, sem comandos/chaves): "+
        " ".join(k+"="+str(len(v)) for k,v in inv.items()))
    if h0==200:
        say("Túnel principal já está pronto. Nenhum reinício necessário.")
        return 0
    if h1!=200:
        raise Refuse("Sem contingência 18081 confirmada: não vou arriscar acesso remoto.")
    if len(inv["supervisor"])!=1:
        raise Refuse("Esperado um único supervisor Linux reconhecido. Sem alterações.")
    if len(inv["primary"])!=1 or len(inv["fallback"])!=1:
        raise Refuse("Não consigo separar com segurança o túnel principal do temporário. Sem alterações.")
    if len(inv["legacy_tunnel_loop"])>1 or len(inv["legacy_mcp_loop"])>1:
        raise Refuse("Iniciadores legados ambíguos. Sem alterações.")
    sources=obtain_sources(args.ref)
    say("Candidatos carregados de commit imutável e compilados com sucesso.")
    if not args.apply:
        say("Modo somente-leitura concluído. Para reparar, usar --apply.")
        return 0
    backup_dir=ROOT/("recovery-a22-"+dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    backup_dir.mkdir(mode=0o700)
    backups=[]
    try:
        for target,name in ((SUPERVISOR,"supervisor_linux.py"),
                            (DIAGNOSTIC,"diagnostico_supervisor.py")):
            old=backup_dir/target.name
            shutil.copy2(target,old)
            backups.append((target,old))
            stage=ROOT/("."+target.name+".recovery-new")
            stage.write_text(sources[name],encoding="utf-8")
            os.chmod(stage,0o700)
            os.replace(stage,target)
        say("Supervisor e diagnóstico atualizados; cópias locais preservadas.")
        # Stop supervisor first; avoid fighting an old keepalive loop.
        signal_verified(inv["supervisor"][0],"supervisor")
        time.sleep(1)
        for kind in ("legacy_tunnel_loop","legacy_mcp_loop"):
            for pid in inv[kind]:
                if pid in inventory()[kind]:
                    signal_verified(pid,kind)
        time.sleep(2)
        if inv["primary"][0] in inventory()["primary"]:
            signal_verified(inv["primary"][0],"primary")
        else:
            raise Refuse("Túnel principal mudou durante reparo; verificar antes de agir.")
        if not wait_unready(PRIMARY,12):
            raise Refuse("Porta 18080 permanece ocupada após parar processo verificado.")
        if ready(FALLBACK)!=200:
            raise Refuse("Túnel temporário deixou de responder; abortando sem SSH/reboot.")
        new_pid=new_supervisor()
        say("Supervisor v2 reiniciado, PID "+str(new_pid)+". Verificando túnel principal...")
        for _ in range(45):
            if ready(PRIMARY)==200:
                say("APROVADO: principal 18080/readyz=200, MCP 8765=UP e SSH 8022 preservado.")
                say("BACKUP: "+str(backup_dir))
                say("A contingência 18081 pode ser encerrada depois de confirmar acesso externo.")
                return 0
            time.sleep(2)
        raise Refuse("Principal não ficou pronto. Contingência 18081 preservada.")
    except Exception:
        restore(backups)
        say("ALERTA: restaurei fontes antigas. SSH e túnel de contingência não foram encerrados.")
        raise


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--ref",required=True)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    try:
        return apply(args)
    except (Refuse,OSError,urllib.error.URLError,ValueError) as error:
        say("PARADO COM SEGURANÇA: "+str(error))
        return 2

if __name__=="__main__":
    sys.exit(main())
