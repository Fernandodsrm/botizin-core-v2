# BOTIZIN — Homologação da inicialização automática do A22 após reboot (03/12/2026)

**Resultado:** APROVADO para boot automático + saúde do MCP/túnel + consulta ChatGPT → A22 → ESP32. **Ainda não homologado:** queda e retorno prolongado da rede, Tailscale em dados móveis, OLED da WROOM e MacroDroid.

## Teste físico

Após a instalação da migração de `tools/a22/migrar_boot_020.sh`, o usuário reiniciou o **A22 pelo menu do Android**, sem iniciar manualmente serviços no Termux e sem reiniciar roteador ou ESP32. O painel de notificações do Android indicou `Termux — 0 sessions, 1 task (wake lock held)`, consistente com inicialização silenciosa pelo Termux:Boot.

Log `watchdog-host.log`, exibido no Termux nativo:

```text
2026-12-03 01:13:53 Supervisor Termux ativo
2026-12-03 01:13:53 Linux: supervisor iniciado PID 16202
```

Status do supervisor coletado pela ferramenta MCP `consultar_status_a22` (horários UTC de 03/12/2026):

```text
04:13:55 BOTIZIN v2 supervisor active
04:13:55 MCP=DOWN; TUNNEL HTTP=0
04:13:55 MCP: starting PID 16223
04:14:08 MCP=UP; TUNNEL HTTP=0
04:14:08 TUNNEL: starting PID 16311
04:14:20 MCP=UP; TUNNEL HTTP=200
```

Teste manual de **leitura** no A22 nativo às ~01:16 BRT: HTTP 404 em `http://127.0.0.1:8765/` (servidor HTTP respondeu à rota não publicada) e HTTP **200** em `http://127.0.0.1:18080/readyz` (túnel pronto).

## Confirmação externa ChatGPT — após o reboot

Foi feita consulta **real** por `mcp__BOTIZIN_S3_PRIVADO__consultar_status_a22` às 04:16:58 UTC e `consultar_status_ambas`.

- SSH porta 8022: aberta
- MCP porta 8765: aberta
- Túnel principal porta 18080: `readyz HTTP 200`, `tunel_pronto=true`
- Supervisor: **MCP=1, tunnel=1** processos reconhecidos; lista de alertas `[]`.
- S3: `BOTIZIN CORE V0.0.31`, IP `192.168.0.20`, `MDNS: READY`, `WIFI: OK`, APP0 ativa
- WROOM: `BOTIZIN WROOM V0.0.40`, IP `192.168.0.21`, `WIFI: OK`, APP0 ativa
- **Problema separado identificado:** OLED WROOM `PAUSED_I2C_ERROR`. A placa responde à rede, mas sua tela está com erro I2C.
- MacroDroid HTTP porta 8080: fechada no diagnóstico; não necessário para provar MCP/S3/WROOM.
- VPN Tailscale: não verificada no diagnóstico.

## O que esta homologação comprova e não comprova

**Comprova:** Termux:Boot/watchdog realmente iniciou sozinho após reboot; supervisor iniciou MCP antes do túnel; túnel chegou a HTTP 200 em 18080; ChatGPT conseguiu consultar remotamente as duas placas pelo MCP depois do reboot; supervisor reconheceu um MCP e um túnel; nenhum alerta na captura final.

**Não comprova:** que o sistema se recuperará após qualquer oscilação longa de DHCP/Wi-Fi sem reboot, nem que os inicializadores antigos foram eliminados de todos os locais de persistência fora das verificações do instalador, nem o estado do OLED ou MacroDroid.

**Não realizar novos scripts concorrentes.** A cadeia homologada é Android/Termux:Boot → watchdog-host.py → botizin-supervisor.py → MCP e tunnel-client 0.0.20. Priorizar monitoramento de continuidade e teste de perda/retorno de rede antes de declarar recuperação geral definitiva.

Códigos: `tools/a22/migrar_boot_020.sh`; `tools/a22/supervisor_termux.py`; `tools/a22/supervisor_linux.py` na branch `fix/a22-reconexao-supervisor-20261202`. Este registro não implica que o PR #4 tenha sido mesclado à main.
