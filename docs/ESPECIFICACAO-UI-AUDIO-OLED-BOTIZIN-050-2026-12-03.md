# BOTIZIN 0.0.50 — Contrato de interface Web, áudio e OLED WROOM

**Data:** 03/12/2026. **Status:** especificação fechada para implementação e testes. Não é software entregue, binário compilado nem firmware gravado.

## 1. Base existente verificada (não reescrever)

Código consultado: `Fernandodsrm/botizin-core`, branch `lab/s3-voice-transcript-mcp-041`, arquivos:
- `research/xiaozhi-028aba2/upstream/main/boards/botizin-web-s3/web_panel.h` — página HTML/JS embutida, rosto web, sessão de voz, transcrição (até 8 turnos), WebSocket, iniciar/encerrar, estados, diagnóstico, retorno à CORE .25 **antiga**.
- `.../web_audio_server.cc` — rotas `GET /botizin`, `GET /status`, `GET /lab/telemetry`, `GET /lab/slots`, `POST /lab/return-core`, WebSocket `/botizin/audio`. `/status` declara `origin: XIAOZHI_REAL`, estado numérico e `web_audio_connected`.
- WROOM `Fernandodsrm/botizin-core-v2`, branch `wroom/voice-face-stable-043`, `wroom/firmware/voice_poll_s3.h`: consulta de estado a cada ~650 ms com IP fixo antigo, valida `XIAOZHI_REAL` e `web_audio_connected`, sem texto; `voice_sync_state.h`: overlay transitório com TTL de 4 segundos.

**Restrições conhecidas:** voz da S3 .41 usa navegador para microfone e reprodução, não Bluetooth nativo S3/WROOM. APP0 S3 CORE .31 preservada; APP1 será candidata 0.0.50. WROOM APP0 .40 preservada; APP1 piloto da .43 corrigida. As trocas de slot são firmwares mutuamente exclusivos: APP0 e APP1 da mesma placa não executam ao mesmo tempo.

## 2. Desenho fechado de /botizin

### Visão vertical em celular (A35/A22) e desktop

1. **Cabeçalho compacto**: BOTIZIN, versão do firmware lida de diagnóstico, identificador discreto da sessão/placa; `CORE / Painel` é botão separado de retorno **somente** quando retorno seguro à CORE .31 estiver validado e confirmado; nunca fazer link direto para firmware inexistente.
2. **Rosto + status**: olhos animados para o estado real da IA, texto principal `DESCONECTADO / CONECTANDO / OUVINDO / FALANDO / ÁUDIO SUSPENSO`; indicadores pequenos `S3`, `Navegador`, `Microfone`, `Saída`, `Olhos WROOM`. Não apresentar WROOM conectada se telemetria não confirma.
3. **Conversa**: botão principal `Iniciar conversa` (ou `Continuar ouvindo` se sessão já existe), `Mutar microfone` com estado inequívoco, `Encerrar conversa` que libera getUserMedia e fecha WebSocket. Re-conexão automática no canal com limites e aviso claro; não deixar o microfone aberto após encerrar. Com estado erro, botão `Tentar novamente`.
4. **Áudio**: painel expansível/visível: `Entrada (microfone)` (select de `audioinput` quando disponível), `Saída` (select de `audiooutput` quando `setSinkId`/permissões permitem), `Testar saída` (áudio de teste local original, sem chamada à IA), `Atualizar dispositivos`. Indicador `pelo navegador` ou `pelo sistema`; se seleção de saída estiver indisponível, orientar a troca no seletor de mídia Android/Windows. Não prometer que a S3 enumera fones ou caixas: o próprio navegador e o sistema operativo gerenciam o Bluetooth.
5. **Transcrição**: `VOCÊ DISSE` e `BOTIZIN DISSE` no máximo 8 mensagens na página; botão `Limpar`; sem histórico remoto persistente por padrão. Campo `Enviar texto` fica fora do MVP, a menos que haja canal real implementado; não inventar chatbot de texto.
6. **Olhos WROOM**: indicador `Sincronizados` / `Autônomos` / `Indisponível` obtido de estado real; opção `Texto OLED: Status | Fala curta | Desligado` com preferência da sessão, sem enviar dados privados desnecessários. Essa opção exige endpoint/contrato implementados; ocultar ou desabilitar enquanto não existirem.
7. **Diagnóstico**: seção recolhida por padrão com estado S3, conexão WebSocket, frames de microfone/alto-falante, saída de áudio (se reconhecida), estado recebido da WROOM, slots APP0/APP1, versão e erros sem segredos. `Atualizar diagnóstico` é somente leitura.
8. **Manutenção/segurança**: `Voltar ao CORE` exige confirmação explícita + verificação de identidade/hash CORE .31; não permitir instalação de firmware nem alterar GPIO por mera abertura da página.

### Maquete textual (referência de hierarquia, não screenshot implementado)

```text
BOTIZIN                           IA 0.0.50
[     OLHOS / EXPRESSÃO WEB     ]
        OUVINDO VOCÊ
S3 ●    WEB ●    MIC ●    ÁUDIO ●    WROOM ◌

[ 🎙️ Continuar ouvindo ] [ 🔇 Mutar ]
[ Encerrar conversa ]

ÁUDIO
Entrada: [ Microfone do celular       v ]
Saída:   [ Caixinha Bluetooth*        v ]
[ Testar saída ] [ Atualizar dispositivos ]
*Se o navegador permitir. Senão: "usar seletor de mídia do Android"

TRANSCRIÇÃO
VOCÊ DISSE:      "acenda os olhos"
BOTIZIN DISSE:   "entendido"
[ Limpar ]

OLHOS WROOM
Sincronização: conectada
Texto superior: [ Status | Fala curta | Desligado ]

[ Diagnóstico técnico  v ]
[ Voltar ao CORE (ação protegida) ]
```

### Estados obrigatórios de botões

| Evento | Botão e texto | Resultado comprovável |
|---|---|---|
| Abrir página | `Iniciar conversa`, nenhum mic antes da permissão | `getUserMedia` só inicia com intenção real do usuário ou sessão explicitamente retomada |
| Conversa pronta | `Continuar ouvindo`, `Mutar`, `Encerrar` | Microfone e WebSocket com indicadores separados |
| Mutar | `Ativar microfone` | **Captura/pipeline não envia frames**; estado local `mic_muted=true` |
| Trocar microfone | seletor `Entrada` | Uma pista antiga encerrada e uma nova pista autorizada; erro mantém sessão segura, sem mic duplicado |
| Trocar saída permitida | seletor `Saída` | teste sonoro sai pelo dispositivo selecionado e reproduções da IA seguem o mesmo sink |
| Trocar saída não permitida | `Saída gerenciada pelo sistema` | sem select enganoso; sugestão do seletor Android/Windows |
| Testar áudio | `Testar saída` | emitir sinal sonoro curto **original**, somente após clique, sem abrir IA nem microfone |
| Perder Bluetooth | `Saída indisponível` | retomar saída padrão do SO, informar e permitir novo teste |
| Encerrar | `Encerrar conversa` | WebSocket fechado, pistas getUserMedia paradas e buffers de reprodução limpos |
| Perder S3/Wi-Fi | `Reconectando` | backoff curto e retomada sem exigir regravar firmware |
| Voltar ao CORE | confirmar + autenticar | só trocar boot após verificar hash da CORE .31, nunca sobrescrever APP0 |

## 3. Contrato S3 → WROOM (dados de apresentação, sem áudio)

### Arquitetura

A WROOM faz GET apenas para a **S3 atualmente identificada** (mDNS `botizin-s3.local` quando a LAN resolver, mais mecanismo de descoberta LAN restrito com revalidação da identidade). Nada de IP fixo embutido. Sempre validar `origin` e identidade; um IP descoberto só é cache temporário. Quando mudar DHCP, atualizar sem recompilar.

A WROOM **não precisa receber áudio PCM**, não pareia caixa Bluetooth e não recebe comandos de motor; apenas os dados mínimos para olhos e faixa superior. Preferência: GET local com resposta JSON limitada e TTL de segurança; não criar WebSocket extra sem justificativa de recursos.

### Payload candidato (novo endpoint na S3, NÃO existente na .41)

`GET /botizin/face-state` (rota a criar e testar, sem dados de acesso):

```json
{
  "schema": 1,
  "origin": "XIAOZHI_REAL",
  "source": "BOTIZIN_S3",
  "session_active": true,
  "state": "listening",
  "seq": 104,
  "uptime_ms": 98512,
  "text": {
    "kind": "status",
    "value": "OUVINDO"
  }
}
```

Campos: `schema` versão; `origin` para não aceitar CORE em lugar de XiaoZhi; `session_active` booleano; `state` `idle|connecting|listening|speaking|error|disconnected` (normalizados de estados reais, não fabricar "thinking" como estado nativo); `seq` contador monotônico uint32 por boot; `uptime_ms` observabilidade; `text.kind` `status|user|assistant|none` e `text.value` texto curto já sanitizado, limite de 48 bytes UTF-8 da S3 e limite adicional visual na WROOM.

Política de privacidade: transcrição **somente se usuário habilitar "Fala curta"** na sessão. Não registrar falas em logs, NVS, flash ou histórico do OLED. Não mostrar códigos de ativação, IP, senha, identificador de contas ou conteúdo de arquivos. Limitar taxa e cortar textos longos com UTF-8 válido.

### Recepção e renderização WROOM

- Usar TTL de cerca de 4 s para perda de conexão, como no overlay existente. Após TTL, olhos voltam ao comportamento autônomo.
- Polling inicial **650 ms** (base .43); medir heap, tempo de quadro e estabilidade antes de reduzir intervalo. Não bloquear desenho dos olhos por falha HTTP.
- JSON tamanho máximo recomendado **384 bytes** após UTF-8/escape, sem variáveis gigantes ou `String` alocada repetidamente fora do limite.
- `seq` rejeita repetição ou estado anterior após perda temporária, ressincroniza ao reiniciar a S3 verificando `uptime_ms`/boot de forma segura; expiração de texto de fala em ~4 s, status permanece enquanto sessão ativa. Não armazenar transcrição.
- **Display OLED bicolor 128×64**: reservar **y=0..15 (16 px superiores amarelos)** para uma linha de texto/status; **y=16..63 (48 px inferiores)** para olhos e expressão. A cor é característica física do OLED, não configuração RGB; verificar orientação real do módulo WROOM na bancada.
- Linha de texto com fonte pequena, no máximo ~20 caracteres dependendo da fonte; cortar/rolar com limite, sem ultrapassar o setor amarelo. Desenho dos olhos é restrito ao retângulo inferior. Não assumir que posicionamento dos olhos .40 atual já cabe nessa área; ajustar e medir.
- Eventos de maior prioridade: `ERRO` / `DESCONECTADO` > `FALANDO` / `OUVINDO` > `texto de fala` > `status idle`. Evitar pisca-pisca e interrupção dos olhos a cada poll.
- Preferências `status`, `fala curta`, `off`: configurar explicitamente no navegador, aplicação só envia `fala curta` quando ativada; se não houver navegador ativo, usar apenas status público. Não criar endpoint geral de comando na WROOM.
- Teste I2C físico necessário: o SSD1306 endereçamento 128×64 não permite duas janelas de atualização independentes "mágicas"; delimitar desenho no framebuffer e transmitir de forma segura, testando FPS/heap.

## 4. Componentes a implementar e ordem de código

1. `web_panel.h`: adicionar painel de áudio, switches, seletor de `audioinput`, `audiooutput` quando permitido, `testar saída`, indicadores e novos estados, reaproveitando o JS de sessão/PCM 16 kHz de entrada e 24 kHz de saída. Uso de `navigator.mediaDevices.enumerateDevices`, `devicechange`, `getUserMedia` para entrada; `HTMLMediaElement.setSinkId` ou `AudioContext.setSinkId` apenas quando houver suporte verificado. Não assumir que Android Chrome apresenta todos os sinks nem que o nome do Bluetooth estará disponível.
2. `web_audio_server.cc`: endpoint de estado/legenda **somente leitura** com sanitização e controle de sessão, que não provoque abertura de microfone ou comandos ao A22.
3. `lab_return_025.cc` → retorno à **CORE .31**, validação SHA/tamanho e confirmação; proteção APP0, OTA3 APP1 apenas; sem parâmetros para escolher partição arbitrária.
4. `voice_poll_s3.h`: resolver S3 por identidade dinâmica, aceitar somente endpoint novo e schema definido. Desligado e indisponível sem IA ativa.
5. `voice_sync_state.h` e camada OLED WROOM: estado + texto em 16px amarelos, olhos em 48px inferiores, TTL, sem travamentos.
6. Atualizar instaladores e catálogo **apenas após builds reproduzíveis, hash SHA-256, testes de CI e teste físico com autorização**.

## 5. Critérios de aceite físicos e automatizados

| ID | Teste | Aprovação |
|---|---|---|
| UI-01 | Abrir /botizin A35/notebook | Página funcional, sem ativar microfone silenciosamente |
| UI-02 | Microfone selecionado | Permissão real e frames PCM na S3; mutar impede envio |
| UI-03 | Trocar caixinha Bluetooth para saída local | Com suporte do navegador usa sink selecionado; sem suporte há instrução e áudio segue saída do SO |
| UI-04 | Testar saída | Som curto local só após clique, sem comandos de IA |
| UI-05 | 3 turnos completos | XiaoZhi real recebe voz, responde com áudio e transcrição |
| UI-06 | Encerrar/reconectar | Sem mic pendurado, sem WebSocket/zumbis, estados corretos |
| FACE-01 | Idle → connecting → listening → speaking | WROOM reage a estados reais e renderiza olhos |
| FACE-02 | Textos/status no topo | Letra legível y=0..15; olhos não invadem região |
| FACE-03 | Legenda longa/Unicode | Truncamento UTF-8 seguro, sem corrupção do framebuffer |
| FACE-04 | S3 desconectada | TTL volta ao rosto autônomo; nenhuma travada OLED |
| FACE-05 | IP alterado | WROOM redescobre S3 sem atualizar firmware |
| SAFE-01 | Core 0.0.31 na APP0 | SHA e partição conservados antes/depois |
| SAFE-02 | Volta IA → CORE → IA | Seleção e boot corretos, reversíveis e comprovados |
| SAFE-03 | Rede/celular sem MacroDroid | Voz web local e rosto independentes da licença MacroDroid |
| SAFE-04 | Dispositivo sem Bluetooth | Áudio local funciona pelo alto-falante padrão |
| SAFE-05 | Texto da conversa desabilitado | Nenhuma fala transmitida à WROOM ou persistida |
| WIN-01 | Carregamento de fonte sem hardware | CI valida tamanho de payload, enum de estado, compatibilidade da função de retorno, XSS em texto e proteção de slots |

## 6. Decisões e limites

- **Áudio do projeto** é conexão do **navegador e sistema operacional** ao periférico, não um par BT estabelecido pelo ESP32-S3. Se o navegador impedir escolher sink, o usuário escolhe no Android ou Windows. O site não pode fingir ter listado dispositivos que ele não consegue enxergar.
- **Faixa amarela** representa área física colorida de OLED bicolor; confirmar alinhamento visual porque o código WROOM .40 já ocupa framebuffer e precisa ser rearranjado, não só sobrepor texto.
- **Privacidade:** transcrição exibida na tela do navegador só na sessão ativa, envio ao OLED opt-in, sem logs de falas.
- **Invariantes:** nenhuma alteração automática em A22/WROOM/S3, sem autorização; sem novas funções de execução remota neste bloco.
- **Escopo congelado neste documento:** interface /botizin + seletor de áudio + rosto WROOM com texto. MacroDroid e Windows CONTROL são outras entregas do plano mestre, não misturar com firmware de voz agora.

**Próxima ação de engenharia:** preparar um protótipo de HTML/JS isolado, responsivo e testável no PC (sem comunicação de hardware), e um contrato parser WROOM com testes host de payload e renderização limitada. Só depois integrar ao código XiaoZhi existente. Nenhuma instalação física aconteceu nesta especificação.
