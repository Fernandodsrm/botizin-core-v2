# BOTIZIN — plano fechado de entrega: S3 CORE + BOTIZIN 0.0.50 + WROOM + controle autorizado

**Data:** 03/12/2026. **Estado:** plano técnico; nenhum firmware, macro, serviço ou máquina foi alterado com este registro.

## Objetivo e fronteira

Entregar uma S3 com **CORE/painel preservado na APP0**, aplicação de voz XiaoZhi/web **BOTIZIN 0.0.50 na APP1**, olhos WROOM sincronizados com a IA, e um **módulo de controle seguro** para consultas ao A22/Windows, com qualquer alteração sujeita à autorização explícita. Não reiniciar o projeto nem acumular projetos paralelos até concluir os critérios de aceite.

**IMPORTANTE:** 0.0.50 é **versão-alvo**, não firmware já compilado/gravado/homologado. A fonte de voz comprovada fisicamente é **S3 LAB 0.0.41**. A candidata WROOM de olhos é **0.0.43**, compilada e testada em CI, mas não validada fisicamente.

## Base real auditada

| Componente | Existente e confirmado | Falta |
|---|---|---|
| S3 N16R8 APP0 | CORE **0.0.31** (Wi-Fi, mDNS, HTTP, OTA3, painel); 3MB no slot app0 0x10000; APP1 atualmente CORE 0.0.30 | Garantir APP0 imutável pela operação normal, acesso/retorno à CORE e distinção APP0/APP1/identidade |
| S3 APP1 voz | XiaoZhi LAB **0.0.41** no branch `Fernandodsrm/botizin-core:lab/s3-voice-transcript-mcp-041`: voz PCM navegador, transcrição, interface `/botizin`, telemetria e prova MCP interna testadas em 13/11 | Nova candidata 0.0.50 compilada, comunicação web A35/notebook, proteção e retorno à **CORE 0.0.31** |
| WROOM APP0 | **0.0.40**, OLED, botões, Wi-Fi, OTA, animação procedural, segura para retorno | Preservar sem alterar durante o primeiro piloto |
| WROOM APP1 | Candidata **0.0.43** compilada com SHA, polled S3 + state mapping/TTL, porém sem validação física final | Trocar IP fixo `192.168.0.24`, atualizar instalador com IP dinâmico, testar em bancada e proteger APP0 .40 |
| A22 | Android/Termux:Boot → watchdog → MCP 8765 + tunnel-client 0.0.20; reboot e consulta S3/WROOM aprovados | Ações tipadas: consulta sem permissão de alteração, execução somente com aprovação e auditoria |
| MacroDroid | Endpoint `/botizin_diagnostico_v1` em `127.0.0.1:8080` validado; modalidade gratuita sujeita a renovação | Nenhuma macro de controle geral homologada; definir duas ações-piloto e fluxos de confirmação |
| Notebook/Windows | Arduino IDE, USB COM4 S3 e COM6 detectada, GitHub e projeto Windows Hub MCP temporário em branch de estudo | Agente local **somente-leitura** e acesso condicionado à máquina ligada, autorização forte para escrever/executar comandos |

## Descobertas obrigatórias que impedem apenas 'ligar as versões'

1. `firmware/ota3_manager.h` da S3 CORE usa partição **inativa** para gravar o catálogo. Se o código de um firmware APP1 permitir escrita sem trava específica, APP0 pode virar destino: **proteger a CORE por política explícita em todo firmware alternativo**; não confiar apenas na declaração do painel.
2. A XiaoZhi .41 só aceita retorno seguro à **CORE .25** via `lab_return_025.cc` que valida SHA e tamanho específicos; na S3 real está a **.31**. Migrar contrato de retorno e verificar assinatura/tamanho atuais, não desabilitar validação. A APP1 precisa ter caminho seguro de retorno à APP0 mesmo se não houver navegador aberto.
3. WROOM .43 em `wroom/firmware/voice_poll_s3.h` aponta para `http://192.168.0.24/status` e `instalar-botizin-043.ps1` também contém IPs fixos antigos: corrigir com descoberta de identidade (mDNS `botizin-s3.local`, fallback restrito LAN com assinatura/identidade, TTL e IP cache atualizável). Nunca fixar `192.168.0.20` como solução.
4. `phone_bridge.h` da XiaoZhi .41 aponta para A22 `192.168.0.14:8080`; não confundir Handoff HTTP recebido com MacroDroid/app aberto. Se mantido, precisa de endpoint A22 resolvido dinamicamente e recibo explícito, sem impor dependência do MacroDroid a voz básica.
5. Navegador A35/notebook é microfone/alto-falante do primeiro produto; fone Bluetooth deve ser gerenciado pelo **sistema operacional do navegador**, não pela WROOM. A S3/WROOM não dependem de Bluetooth Classic para esse fluxo.
6. O OTA no piloto APP1 não é o mesmo que ativação do boot; instalar, validar SHA, selecionar slot, observar boot e confirmar retorno são passos distintos. Nunca alegar rollback universal para todo tipo de travamento.

## Fases travadas / entregas

### F0 — Freeze e pré-voo (sem flash)
- Exportar inventário `/status` S3/WROOM: identidade, MAC, partição, versão, OTA state, NVS/Wi-Fi e saúde.
- Registrar commit/release e SHA dos binários CORE .31, XiaoZhi .41 e WROOM .40/.43. Backup das duas flash offline, sem credenciais no GitHub.
- Criar matriz de contrato da S3: APP0 apenas CORE; APP1 voz/laboratório; qualquer instalador APP1 deve bloquear escrita em APP0; publicação somente firmware validado.
- CI: simular partição destino, rollback/retorno, SHA incorreto, instalação interrompida e ausência do IP esperado.
- **Aceite:** estados e artefatos verificáveis; APP0 jamais selecionada como destino de gravação de LAB; nada foi gravado.

### F1 — S3 APP1 BOTIZIN 0.0.50 (primeiro produto funcional)
- Reutilizar lógica XiaoZhi comprovada na LAB .41 sem copiar indiscriminadamente firmware CORE para dentro da IA: corrigir, compilar e validar nova candidata `0.0.50-rc`.
- API e UI mínima: `/botizin`, `/status`, `/lab/telemetry` ou rota nomeada equivalente, estados `idle/connecting/listening/speaking/disconnected`, controle de sessão (iniciar, encerrar, reconectar, mute), transcrição limitada sem persistência por padrão; não publicar ativação/segredos em diagnóstico.
- Corrigir retorno seguro de APP1 para CORE .31 e acesso à seleção de slots, com verificação de integridade do binário CORE. Não instalar/selecionar slot sem aprovação.
- Áudio navegador A35 e notebook; saída para Bluetooth via sistema operacional; A22 é suporte remoto, **não** requisito para conversa na LAN quando o navegador conecta diretamente.
- Atualizar catálogo GitHub de APP1 somente depois de SHA, tamanho, CI e teste físico de ida e volta APP0↔APP1.
- **Aceite:** CORE .31 preservada; instalar .50-rc somente em APP1; três turnos completos por voz no navegador A35 e notebook; transcrição correta, sem crashes; retorno à CORE .31 e nova entrada na IA com estado verificável.

### F2 — Olhos WROOM seguindo S3
- Base WROOM .40 permanece na APP0; piloto derivado da .43 na APP1. NÃO alterar APP0 nesta fase.
- Substituir URL fixa da S3 por descoberta/revalidação da identidade e IP atual. Usar HTTP GET somente leitura + resposta de origem `XIAOZHI_REAL`; não abrir endpoint de comandos remoto.
- Mapear estados reais de XiaoZhi para expressões e TTL curto (código existente `voice_sync_state.h` faz fallback após cerca de 4 s). Desconectou: voltar aos olhos autônomos, sem travar.
- Testar sequência `idle→connecting→listening→speaking→idle`, suspensão do navegador e mudança de DHCP, monitorando `VOICE_S3_POLL_OK`, `VOICE_S3_POLL_FAIL`, OLED/I2C, heap e frame-gap.
- Instalação apenas após F1 e backup/validação APP0 .40, por USB COM6 e SHA fixado, com autorização para gravar APP1.
- **Aceite:** olhos acompanhando áudio verdadeiro e retomando a animação normal quando IA/navegador desconecta; IP alterado sem regravar WROOM; APP0 .40 disponível para retorno.

### F3 — BOTIZIN CONTROL: executar apenas o autorizado (separado dos firmwares)
- Primeiro produto: ampliar MCP atual **somente leitura** para consultas tipadas de diagnósticos A22/Android, MacroDroid e Windows, sem shell arbitrário, sem arquivos privados e sem credenciais. Falhas de disponibilidade resultam em `indisponivel` e não em tentativa destrutiva.
- MacroDroid: primeira macro piloto de **status/bateria** (somente leitura, resposta assinada/identificável); segunda macro de **notificação de teste** (efeito reversível) só criada/importada e executada após autorização. MacroDroid exige renovação gratuita; não depender dele para boot do A22/MCP.
- Notebook: aproveitar Windows Hub `tools/windows_hub/windows_mcp.py` do branch `lab/windows-hub-a22-offline-20261113` como base de auditoria, não deploy direto: agente local mínimo lista portas COM, dispositivos conectados e leitura de logs/serviços pré-definidos. Máquina precisa estar ligada, ter conector autorizado e canal privado. Não oferecer controle genérico de mouse/teclado/PowerShell sem projeto de permissão próprio.
- Modelo MCP `gerenciar_botizin`: `consultar` (read-only), `preparar` (plano com tipo, destinatário, parâmetros, pré-condições, riscos, expiração e rollback), `executar` (somente após comprovante de aprovação específico), `resultado` (recibo, antes/depois). Pedido único/nonce/TTL, antivisão/replay, limite de tentativas, logs sanitizados e lista explícita de ações. Sem `bash -c` ou código textual recebido do modelo.
- Para firmware OTA, escrita de arquivo, boot/rede, instalar apps ou operação de alto impacto: aprovação explícita **independente e confirmada no dispositivo**; backup e validação pós-ação obrigatórios.
- Codex/ambiente de código: programar, compilar, executar CI e propor PR no GitHub; **não confundir ambiente de nuvem com acesso ao hardware real do notebook/A22**. Deploy físico passa pelo agente local e autorização separada.
- **Aceite:** consultas de A22 e Windows efetivamente respondem sem intervenção manual repetida; teste de uma notificação aprovada deixa recibo; tentativa não autorizada é negada; nada de comandos genéricos.

### F4 — Homologação e congelamento
- Queda/retorno controlados de Wi-Fi/roteador: A22 recupera túnel, S3/WROOM são redescobertas e olhos voltam a acompanhar IA; sem alterar firmware por mudança de IP.
- Reboot A22 sem abrir Termux; manter o registro de sucesso de 03/12/2026; testar de novo após mudança nova apenas quando for seguro.
- Histórico no GitHub: tabela `versão → commit → binário SHA → partição → testes reais → status`, separar experimental de estável. Publicar instruções de ida/volta sem comandos que alterem a APP0 sem confirmação forte.
- **Aceite:** execução repetível, documentação e rollback testado, sem serviços duplicados e sem scripts paralelos.

## Ordem e governança

- **Execução seriada:** F0 → F1 → F2 → F3 → F4. F3 pode ter preparação offline em paralelo, mas **não implantá-la** antes da base F1/F2 validada.
- **Não modificar hardware só porque há código pronto.** Cada gravação de firmware, reinício remoto, macro de efeito ou instalação deve receber aprovação específica para dispositivo/partição/ação e retornar prova observada.
- **Ferramentas atuais do MCP** (verificadas): `consultar_status_botizin`, `consultar_status_wroom`, `consultar_status_ambas`, `consultar_status_a22`, `consultar_macrodroid`; ações `abrir_painel_botizin` e `controlar_led_wroom` (30 s). Nenhuma ferramenta genérica de executar comandos no A22/Windows está instalada.
- **Condições de parada:** falha de identidade, SHA, partição, boot, memória, autorização, comunicação ou ausência de rollback verificado. Não transformar erro simples em expansão de escopo.

## Próxima entrega executável

**F0:** produzir a matriz de compatibilidade exata CORE .31 ↔ XiaoZhi .50-rc ↔ WROOM .43 adaptada e testes de CI no GitHub, sem alterar dispositivos. **Só depois de a matriz passar:** pacote de instalação APP1 com binário verificado, retorno à CORE e teste físico autorizado. Em paralelo, preparar o desenho de duas macros, sem importar nem acioná-las até aprovação do usuário.

## Referências auditadas

- S3 CORE: `Fernandodsrm/botizin-core-v2`, branch `candidate/ota3-0.0.31-panel-final`, `firmware/ota3_manager.h` e `packages/ota3-0.0.31/build-record.json`.
- S3 XiaoZhi: `Fernandodsrm/botizin-core`, branch `lab/s3-voice-transcript-mcp-041`, `docs/BOTIZIN-S3-LAB-041-TRANSCRICAO-MCP-TESTE.md`; prova física posterior em `botizin-core-v2/docs/BOTIZIN-CHECKPOINT-VOZ-MCP-OLED-2026-11-13.md`.
- S3 retorno antigo: `research/xiaozhi-028aba2/upstream/main/boards/botizin-web-s3/lab_return_025.cc`.
- WROOM piloto: `botizin-core-v2`, branch `wroom/voice-face-stable-043`, `voice_poll_s3.h`, `voice_sync_state.h`, `tools/wroom043/README.md`, `instalar-botizin-043.ps1`.
- MacroDroid MCP: `botizin-core-v2/tools/a22_command_center/instalar_macrodroid_http_v1.py` e `docs/BOTIZIN-CONTROL-01-plano-execucao-segura.md`.
- A22 estabilizado: `docs/A22-HOMOLOGACAO-BOOT-TUNEL-020-2026-12-03.md`.

## Gate obrigatório acrescentado em 03/12/2026 — compatibilidade e atualização da dupla

O proprietário exigiu estabilidade de longo prazo ao atualizar firmware da S3 ou da WROOM: **descoberta LAN sem IP fixo, API/protocolo entre placas versionado independente da versão do firmware e pacote de atualização coordenado**. Este requisito é **bloqueante antes de instalar a candidata 0.0.50/olhos**.

Documento normativo detalhado: [CONTRATO-S3-WROOM-COMPATIBILIDADE-ATUALIZACAO-2026-12-03.md](./CONTRATO-S3-WROOM-COMPATIBILIDADE-ATUALIZACAO-2026-12-03.md).

**Novo critério de aceite de F0/F1/F2:** `face-link v1` com `/botizin/v1/hello` e `/botizin/v1/face-state` (rotas ainda propostas, não implementadas), descoberta dinâmica e identidade validada; WROOM ignora campos extras compatíveis e retorna aos olhos autônomos quando incompatível/desconectada. O mesmo firmware da WROOM deve continuar funcional quando S3 evoluir 0.0.50→0.0.51 mantendo contrato v1, sem troca manual de IP.

**F3/F4 futuro:** interface `Verificar compatibilidade` primeiro, leitura apenas; `Atualizar conjunto` só após executor autorizado no A22, manifesto imutável/autenticado com SHA por placa, pré-verificações, APP0 CORE intactas, preparação, testes e rollback compensatório. Não afirmar "atualização atômica" de duas ESP32. Sem atualização automática não aprovada.
