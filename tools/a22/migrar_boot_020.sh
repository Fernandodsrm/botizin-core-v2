#!/data/data/com.termux/files/usr/bin/bash
# BOTIZIN A22 - stage a single-owner boot chain for controlled reboot.
# Run from the native Termux shell, including via SSH from A35.
# No process/SSH/tunnel is stopped here. User reboots A22 physically after success.
set -euo pipefail
umask 077
PREFIX_EXPECTED="/data/data/com.termux/files/usr"
if [[ "${PREFIX:-}" != "$PREFIX_EXPECTED" ]]; then
  echo "PARADO: executar no Termux nativo (inclusive pelo SSH), nao dentro do Debian."
  exit 2
fi
for cmd in proot-distro python curl grep cp mv mktemp date; do
  command -v "$cmd" >/dev/null || { echo "PARADO: falta $cmd"; exit 2; }
done
ROOT="$HOME/.local/share/botizin"
BOOT_DIR="$HOME/.termux/boot"
BOOT="$BOOT_DIR/10-botizin.sh"
WATCHDOG="$ROOT/watchdog_host.py"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="$ROOT/migracao-020-$STAMP"
PIN="dc6a573e833a6b1540e8736e35afc3cb2b3b2b87"
URL="https://raw.githubusercontent.com/Fernandodsrm/botizin-core-v2/$PIN/tools/a22/supervisor_linux.py"
STAGE="$ROOT/.botizin-supervisor-020-stage.py"

echo "BOTIZIN A22 - migracao de inicializacao 0.0.20 (sem parar servicos)"
echo "1/5 - Conferindo supervisao instalada e scripts de boot..."
test -f "$WATCHDOG" || { echo "PARADO: watchdog existente ausente; sem alteracoes."; exit 2; }
python -m py_compile "$WATCHDOG" || { echo "PARADO: watchdog invalido; sem alteracoes."; exit 2; }
test -d "$BOOT_DIR" || { echo "PARADO: Termux:Boot nao esta configurado; sem alteracoes."; exit 2; }
test -f "$BOOT" || { echo "PARADO: boot 10-botizin.sh nao encontrado; sem alteracoes."; exit 2; }
grep -q 'watchdog_host.py' "$BOOT" || { echo "PARADO: boot personalizado. Inspecionar antes de substituir."; exit 2; }
if [[ -d "$BOOT_DIR" ]]; then
  while IFS= read -r -d '' file; do
    if [[ "$file" != "$BOOT" ]] && grep -Eq 'botizin-supervisor|watchdog_host|servidor[.]py|tunnel-client|botizin-tunnel' "$file"; then
      echo "PARADO: outro script de boot inicia servicos do BOTIZIN: $file"
      echo "Nenhum arquivo alterado. Precisamos revisar esse ponto antes do reboot."
      exit 2
    fi
  done < <(find "$BOOT_DIR" -maxdepth 1 -type f -name '*.sh' -print0)
fi
for file in "$HOME/.bashrc" "$HOME/.profile" "$HOME/.bash_profile"; do
  if [[ -f "$file" ]] && grep -Eq 'servidor[.]py|tunnel-client|botizin-supervisor[.]py' "$file"; then
    echo "PARADO: inicializador extra encontrado em $file. Nenhum arquivo alterado."
    exit 2
  fi
done

echo "2/5 - Validando cliente v0.0.20 e chave local, sem revelar a chave..."
proot-distro login botizin-linux -- python3 -c '
from pathlib import Path
import subprocess,sys
p=Path("/root/botizin-tunnel/isolated-v0.0.20/tunnel-client")
profile=Path("/root/.config/tunnel-client/botizin-a22.yaml")
keys=(Path("/root/.botizin-tunnel-key"),Path("/root/.botizin-control-plane-key"))
active=Path("/root/botizin-mcp/botizin-supervisor.py")
mcp=Path("/root/botizin-mcp/servidor.py")
if not (p.is_file() and profile.is_file() and active.is_file() and mcp.is_file()):
    sys.exit("PARADO: binario/perfil/supervisor/MCP ausente")
r=subprocess.run([str(p),"--version"],capture_output=True,text=True,timeout=8)
if r.returncode!=0 or "0.0.20" not in r.stdout+r.stderr:sys.exit("PARADO: tunel nao e 0.0.20")
if not any(k.is_file() and k.read_text().strip().startswith("sk-") and len(k.read_text().strip())>30 for k in keys):
    sys.exit("PARADO: nenhuma chave local valida encontrada")
print("OK: cliente 0.0.20 e configuracao existente localizados")
'

echo "3/5 - Baixando supervisor versionado e validando sintaxe..."
mkdir -p "$ROOT"
curl -fL --retry 2 --max-time 40 "$URL" -o "$STAGE"
python -m py_compile "$STAGE"
grep -q 'isolated-v0.0.20/tunnel-client' "$STAGE" || {
  echo "PARADO: supervisor nao aponta para a versao validada."; exit 2;
}
grep -q 'MCP_STARTUP_WAIT_TIMEOUT' "$STAGE" || {
  echo "PARADO: supervisor sem espera de inicializacao MCP."; exit 2;
}
echo "OK: supervisor candidato compilado."

echo "4/5 - Salvando backups e instalando somente a configuracao de boot..."
mkdir -p "$BACKUP" "$BOOT_DIR"
cp -p "$WATCHDOG" "$BACKUP/watchdog_host.py"
cp -p "$BOOT" "$BACKUP/10-botizin.sh"
cp -p "$STAGE" "$BACKUP/supervisor-020.py"
# PRoot writes its own backup and atomically replaces only the supervisor source.
proot-distro login botizin-linux -- bash -c '
  set -e
  umask 077
  cd /root/botizin-mcp
  test -f botizin-supervisor.py
  cp -p botizin-supervisor.py "botizin-supervisor.py.before-020-$1"
  cat > .botizin-supervisor-020-new
  python3 -m py_compile .botizin-supervisor-020-new
  mv .botizin-supervisor-020-new botizin-supervisor.py
  chmod 700 botizin-supervisor.py
  echo "OK: backup Debian criado, supervisor 0.0.20 instalado."
' _ "$STAMP" < "$STAGE"
TEMP_BOOT="$BOOT_DIR/.10-botizin-020-new"
cat > "$TEMP_BOOT" <<'BOOT'
#!/data/data/com.termux/files/usr/bin/sh
# Single boot entry: Termux:Boot -> locked watchdog -> locked Linux supervisor.
termux-wake-lock >/dev/null 2>&1 || true
nohup /data/data/com.termux/files/usr/bin/python "$HOME/.local/share/botizin/watchdog_host.py" >> "$HOME/.local/share/botizin/termux-boot.log" 2>&1 < /dev/null &
BOOT
chmod 700 "$TEMP_BOOT"
mv "$TEMP_BOOT" "$BOOT"
# Recovery helper is intentionally an explicit command, never an autorun.
ROLLBACK="$BACKUP/rollback.sh"
cat > "$ROLLBACK" <<ROLL
#!/data/data/com.termux/files/usr/bin/bash
set -e
cp -p "$BACKUP/10-botizin.sh" "$BOOT"
cp -p "$BACKUP/watchdog_host.py" "$WATCHDOG"
proot-distro login botizin-linux -- bash -c 'cp -p /root/botizin-mcp/botizin-supervisor.py.before-020-$STAMP /root/botizin-mcp/botizin-supervisor.py'
echo "Arquivos anteriores restaurados. Reinicie o A22 para ativar."
ROLL
chmod 700 "$ROLLBACK"
echo "Backups Termux: $BACKUP"
echo "Rollback local: bash $ROLLBACK"

echo "5/5 - Concluido. Nenhum processo foi parado ou reiniciado."
echo "PROXIMO: reinicie SOMENTE o A22 pelo menu do Android (agora que voce esta em casa)."
echo "Aguarde o Termux:Boot e confira a porta 18080 apos o reboot."
echo "Se o Termux:Boot nao iniciar, abra o aplicativo Termux no A22."
