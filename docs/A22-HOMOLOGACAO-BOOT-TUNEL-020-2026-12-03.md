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

## Pendências de bancada e retornos do usuário (03/12/2026)

**A situação do A22 foi homologada independentemente das pendências abaixo.** Não alterar boot, watchdog, supervisor, MCP ou túnel por causa delas.

### MacroDroid — aguarda reativação da licença gratuita

- Observação do diagnóstico anterior: a porta HTTP **8080** do MacroDroid não estava respondendo. Não é uma falha comprovada do túnel ou do A22.
- Informação do usuário: a modalidade gratuita de seu MacroDroid exige assistir a um anúncio para renovar o uso por cerca de **3 dias**; quando a renovação expira, recursos/macros podem deixar de funcionar. **Hipótese operacional informada pelo usuário**, não verificada como causa única do HTTP 8080 indisponível.
- Usuário está reativando o aplicativo e avisará quando terminar.
- **Próxima ação somente após aviso:** chamar `consultar_macrodroid` pela ponte, comparar acesso à porta 8080 e validação da identidade do serviço. Se responder, registrar recuperação; se não, diagnosticar especificamente o gatilho HTTP/macro, sem alterar a infraestrutura do A22.

### WROOM — OLED travado e placa não identificada no USB

- Evidência remota: WROOM **CORE 0.0.40** respondeu via Wi-Fi em `192.168.0.21`; seu status reportou `OLED: PAUSED_I2C_ERROR`. Portanto, **Wi-Fi/firmware acessíveis não comprovam OLED funcionando**.
- Relato do usuário: WROOM ligada por USB ao notebook, aparentemente travada; Arduino IDE mostra **S3 na COM4**, mas **não mostra a porta USB da WROOM**. Ainda não foi possível distinguir problema de cabo (somente carga/defeito), driver/USB, conector/porta ou travamento da placa. A ausência da porta COM é diferente do erro I2C do OLED; não assumir causa única.
- Usuário fará uma reinicialização da WROOM e avisará o resultado.
- **Próxima ação somente após aviso:** consultar `consultar_status_wroom` e `OLED`; confirmar com o usuário se surgiu uma porta COM no notebook. Se a placa ainda responder por Wi-Fi com OLED I2C em erro, tratar o OLED separadamente; não reinstalar firmware por causa da porta COM ausente.

### Critério de fechamento de cada pendência

- **MacroDroid:** `consultar_macrodroid` verifica resposta HTTP e identidade correta após reativação do app.
- **WROOM/OLED:** OLED volta a atualizar e status deixa de reportar `PAUSED_I2C_ERROR`; enumerar USB/COM é um segundo resultado independente a conferir.
- **Infraestrutura A22:** permanecer homologada pelo reboot + `readyz=200` + consulta real às duas ESP32, sem misturar pendências de aplicativo ou periférico.

Nenhum teste ou mudança adicional foi efetuado ao registrar estas observações.

## Reteste de MacroDroid e OLED WROOM após ações do usuário — 03/12/2026

**Contexto:** o usuário renovou a licença gratuita do MacroDroid assistindo dois anúncios (relatou seis dias concedidos), reativou o aplicativo e reconectou a alimentação USB da WROOM. Esta seção documenta apenas o que as ferramentas de consulta confirmaram, sem atribuir causa eletrônica definitiva.

### MacroDroid — RECUPERADO

Ferramenta MCP somente-leitura `consultar_macrodroid`:

```text
origin: BOTIZIN_MACRODROID
endereco_local: 127.0.0.1
porta: 8080
servidor_http_acessivel: true
identidade_macrodroid_confirmada: true
diagnostico: resposta_de_diagnostico_confirmada
```

**Conclusão:** o servidor HTTP do MacroDroid voltou a responder e a identidade foi comprovada por diagnóstico específico. A associação com a expiração/reativação gratuita é consistente com o relato, mas não é prova independente de causalidade. **Não foi executada nenhuma macro de efeito** e o funcionamento de todas as automações individuais não foi homologado.

### WROOM — OLED RECUPERADO, USB/COM ainda pendente

Ferramenta MCP `consultar_status_wroom` retornou:

```text
BOTIZIN WROOM V0.0.40
IP: 192.168.0.21
RESET_REASON: POWERON (1)
RUNNING_PARTITION: app0
WIFI: OK
OTA: READY
OLED: READY_128x64_SDA21_SCL22
FACE_FRAMES: 934
FACE_MAX_GAP_MS: 81
```

**Conclusão:** após retirar e recolocar o cabo USB, WROOM reiniciou, voltou a atualizar o OLED e segue acessível na rede. Não reinstalar firmware em função desse incidente. O notebook ainda não identificou a porta serial esperada (provável COM6 segundo o usuário), situação **não verificável pela ponte MCP** e independente do OLED já recuperado. Próxima verificação: testar outro cabo USB com dados, observar enumeração no Gerenciador de Dispositivos/Arduino IDE, sem mexer em OTA ou partições.

### Infraestrutura A22 — CONTINUA HOMOLOGADA

Ferramenta `consultar_status_a22` respondeu com `mcp_porta_8765=true`, `tunel_readyz_http=200`, `ssh_porta_8022=true`, um processo MCP e um túnel reconhecidos, `saude=OK`, `alertas=[]`, mapa LAN atualizado e S3/WROOM online.

A captura periódica de `diagnostico_supervisor` ainda mostrava `macrodroid_identidade_validada=false`, mas a consulta **específica e mais recente** `consultar_macrodroid` confirmou `true`; não confundir a amostra periódica com o teste direto de identidade.

**Pendências atuais:** porta serial USB/COM da WROOM; validação das macros individuais, caso necessário; teste futuro de recuperação após queda prolongada de rede. Nenhum serviço foi reiniciado, nenhuma macro acionada, nenhum firmware alterado durante essas consultas.

## Fechamento operacional da etapa — MacroDroid, OLED e USB WROOM (03/12/2026)

**Status geral: CONCLUÍDA — recuperação operacional da bancada.**

Confirmações após retomada dos serviços e reinício do A22:

| Componente | Resultado | Evidência |
|---|---|---|
| A22 e automação de boot | **APROVADO** | Termux:Boot iniciou watchdog e supervisor automaticamente; MCP 8765 ativo, túnel 18080 `readyz=200`, processos reconhecidos 1 MCP / 1 túnel, `alertas=[]` |
| MacroDroid (HTTP) | **APROVADO** | `consultar_macrodroid`: `servidor_http_acessivel=true`, `identidade_macrodroid_confirmada=true`, porta 8080 |
| MacroDroid licença gratuita | **ATIVA segundo tela do usuário** | Captura do A22 mostra **9 dias restantes**, com opção de anúncios de +3 dias cada; não presumir renovação automática |
| WROOM OLED / olhos | **APROVADO** | Foto mostra olhos ativos e botões físicos; `consultar_status_wroom`: `OLED: READY_128x64_SDA21_SCL22`, `FACE_FRAMES: 1219`, `WIFI: OK`, `OTA: READY` |
| WROOM USB serial | **DETECTADA; identidade não confirmada** | Arduino IDE 2.3.11 lista `COM6 — Unknown`; `COM4 — Unconfirmed board`. A enumeração confirma dispositivo serial USB na COM6, mas não prova sozinha que é a WROOM (confirmar por desconectar/reconectar ou pelo ID USB, sem gravar firmware). |

**Atenção à alimentação:** no último `/status` da WROOM o `RESET_REASON` atual foi `BROWNOUT (9)`. A placa seguiu operando e renderizando olhos; se a tela travar novamente, checar fonte/cabo/USB e conexões, não reinstalar firmware automaticamente.

**Limites:** o diagnóstico específico confirmou a identidade MacroDroid mesmo que o snapshot periódico anterior ainda tivesse `macrodroid_identidade_validada=false`; um teste de acionamento de macro individual não foi efetuado. Ainda não foi homologada a resiliência a queda prolongada da internet sem reboot, nem a identidade USB exata da COM6. Esses itens são acompanhamentos separados e não impedem o fechamento da etapa **A22 + ponte + periféricos operacionais**.

**Decisão:** não modificar firmware, OTA, ponte, watchdog ou supervisor. Retomar o plano do BOTIZIN 2.0 a partir do ambiente estabilizado.
