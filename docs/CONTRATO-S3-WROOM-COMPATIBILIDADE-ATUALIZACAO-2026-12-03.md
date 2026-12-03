# BOTIZIN — contrato estável entre S3 e WROOM + atualizações coordenadas

**Data:** 03/12/2026. **Estado:** projeto de engenharia obrigatório antes de implantar a 0.0.50. Nenhum binário compilado/gravado e nenhum dispositivo alterado por este documento.

## Problema que este contrato elimina

O usuário exige dois comportamentos duradouros:
1. Placas no mesmo Wi-Fi devem conseguir se descobrir sem hardcode de endereço IP ou dependência do A22; olhos e texto devem funcionar quando o áudio da S3 estiver num navegador A35, A22 ou notebook.
2. Evolução `BOTIZIN 0.0.50 → 0.0.51 → ...` não deve quebrar a WROOM por mudança involuntária de rota, formato JSON, interface ou endereço. Usuário deseja futuramente um botão **`Atualizar conjunto`** que instale versões compatíveis das duas placas, com verificação antes/depois e recuperação em falha.

### Evidências da base auditada

- S3 CORE atual **0.0.31 APP0** com OTA3 (`candidate/ota3-0.0.31-panel-final/firmware/ota3_manager.h`): escreve na partição *inativa*, exige proteção adicional explícita da APP0 para o uso pretendido.
- S3 XiaoZhi LAB .41 (em outro repositório `botizin-core`): `GET /status` identifica `origin: XIAOZHI_REAL`, estado, sessão Web; ainda não há API `/botizin/face-state`.
- WROOM candidata .43 (`wroom/voice-face-stable-043/wroom/firmware/voice_poll_s3.h`): GET em `192.168.0.24/status` **fixo**, parse de formato legado; nunca alegar resiliência a DHCP na .43 sem correção.
- WROOM estável **0.0.40 APP0**; .43 é candidata APP1 não homologada fisicamente.
- A22 tem MCP/túnel homologado, mas a comunicação do rosto S3↔WROOM deve continuar na LAN mesmo se o A22 desligar.

## A. Identidade e descoberta dinâmica (separadas de versões de firmware)

1. As placas anunciam nomes de serviço estáveis, não versões: nome lógico `botizin-s3` e `botizin-wroom`, hostnames `botizin-s3.local` e `botizin-wroom.local`. Para compatibilidade com dispositivos sem mDNS, prever descoberta UDP em LAN de forma estritamente limitada ou resolução de cache por serviço conhecido; não confundir multicast resolvendo com identidade autenticada.
2. WROOM descobre S3, chama endpoint `GET /botizin/v1/hello` e valida `device_type=s3`, `product=botizin`, `protocol_major=1`, `board`, ID estável provisionado e origem esperada. Em ambiente com potencial de dispositivos não confiáveis, **mDNS e strings em JSON não autenticam identidade**: para operações com efeito, exigir autenticação criptográfica e controle de emparelhamento; para o rosto, leitura LAN e exposição mínima de dados, com restrição a rede confiável.
3. Guardar IP apenas como cache com expiração; em falha ou DHCP novo, redescobrir com limite de tentativas e backoff, sem gravar flash continuamente. Não fixar `192.168.0.20` (atual) ou `192.168.0.24` (legado). Duplicidade de identidades => não selecionar uma arbitrariamente; reportar conflito.
4. A22 pode ver/monitorar ambos, mas **não integra o caminho de dados de expressões**; S3 e WROOM devem funcionar sozinhas no mesmo Wi-Fi (mesma LAN com multicast/unicast permitido). Wi-Fi com isolamento de clientes, redes convidadas ou VLANs separadas podem impedir a conexão mesmo sob o mesmo SSID: teste explícito de conectividade.
5. `hello` é somente leitura, dados públicos sem segredos, com `boot_id`, `firmware`, `protocol_major`, `protocol_minor`, `capabilities`. ID persistente não deve ser token de autenticação.

### Exemplo de `hello` (novo; ainda não implementado)
```json
{
  "product": "botizin",
  "device_type": "s3",
  "device_id": "botizin-s3-001",
  "firmware": "0.0.50",
  "protocol": {"name":"face-link","major":1,"minor":0},
  "capabilities": ["face-state-v1", "text-preview-v1"],
  "boot_id": "session-unique-id"
}
```

## B. Contrato versionado, independente do número do firmware

- Separar versão do produto (`0.0.50`, `0.0.51`) da versão da interface entre placas (`face-link v1.0`). **Não criar `/face-050` ou mudar JSON porque mudou firmware.**
- URLs estáveis `GET /botizin/v1/hello` e `GET /botizin/v1/face-state` (o `v1` representa protocolo, não firmware).
- Conteúdo de estados `idle|connecting|listening|speaking|disconnected|error`, com fallback para desconhecido; campos obrigatórios e opcionais declarados, limite de payload, `seq`, `boot_id`, TTL, `session_active`. Texto curto opcional em `text.kind` e `text.value`, removível sem falhar os olhos.
- **Regras v1:** novos campos opcionais podem ser adicionados sem elevar `major`; WROOM deve ignorar campos desconhecidos; remover/renomear campos obrigatórios ou mudar semântica exige `major=2` e compatibilidade ou adaptador por tempo definido. Se `major` desconhecido, não interpretar dados e voltar ao rosto autônomo.
- **Matriz de compatibilidade declarada no manifesto, sem depender de igualdade dos números de firmware.** Exemplos **ILUSTRATIVOS, NÃO homologados**:
  - S3 0.0.50 + WROOM piloto 0.0.43 corrigido → `face-link major 1`.
  - S3 0.0.51 + WROOM mesmo piloto → deve continuar se S3 mantiver major 1 e campos obrigatórios; exigir CI.
  - S3 0.0.52 com v2 apenas + WROOM v1 → negar ativação conjunta ou usar adaptador v1, nunca falhar silenciosamente.
- Texto de fala para WROOM é **opt-in, efêmero**; `status` público por padrão. Sem histórico/NVS/log de texto privado; limitar comprimento, caracteres e TTL. A sessão de voz só funciona com navegador captando/reproduzindo áudio.
- Payloads JSON e apresentação não são canal para ações externas, firmware OTA ou comandos arbitrários; **separar leitura de estado do controle**.

### Exemplo `face-state` v1 (novo; ainda não implementado)
```json
{
  "schema":1,
  "origin":"XIAOZHI_REAL",
  "protocol":{"major":1,"minor":0},
  "boot_id":"session-unique-id",
  "seq":48,
  "session_active":true,
  "state":"speaking",
  "ttl_ms":4000,
  "text":{"kind":"status","value":"FALANDO"}
}
```

## C. Atualização de conjunto: um clique no futuro, sem falsa atomicidade

**Ação pretendida:** botão `Verificar compatibilidade` (leitura) e, quando a segurança e os testes forem homologados, `Atualizar S3 + WROOM` (alteração com aprovação específica). **Não implementar botão de gravação antes do executor autorizado.**

### Manifesto de pacote único (recomendado GitHub Release/artefatos imutáveis)

```json
{
  "bundle":"botizin-web-001",
  "schema":1,
  "protocol":{"name":"face-link","major":1},
  "devices":[
    {"device_type":"s3","target_slot":"app1","version":"0.0.51","sha256":"<hash de 64 caracteres>","bytes":0},
    {"device_type":"wroom","target_slot":"app1","version":"0.0.44","sha256":"<hash de 64 caracteres>","bytes":0}
  ],
  "requires":{"s3_core_app0":"0.0.31","wroom_core_app0":"0.0.40"},
  "compatibility":"face-link-v1"
}
```

> Exemplo de formato, não manifesto utilizável: hashes/tamanhos são placeholders; versão WROOM 0.0.44 não é afirmada como release existente. Implementação deve fixar URL/commit/identidade e validar autenticidade de publicação (ideal: assinatura de release/manifesto com chave pública no firmware), além de SHA de cada binário.

### Fluxo transacional **compensatório** (não existe flash simultâneo/atômico entre ESP32s)

0. **Planejar sem alterar:** descobrir as duas placas, checar identidade, versões, protocolo, saúde, alimentação, partições e imagens; baixar/verificar manifesto assinado, compatibilidade e hashes. Impedir atualização se falta qualquer placa, backup, autorização ou rollback viável.
1. **Backups privados e pré-condições:** salvar flash/imagens necessárias fora do GitHub, observar espaço; S3 CORE .31 APP0, WROOM CORE .40 APP0 **não são destinos de gravação** neste plano. Firmware alternativo APP1 deve ter fluxo específico para permitir atualização segura da sua APP1: não usar OTA "partição inativa" cegamente se estiver rodando APP1.
2. **Preparar / staging:** instalar ou disponibilizar pacotes candidatos para APP1 de ambas as placas por caminho de manutenção seguro e autorizado, preservando APP0. A capacidade de fazer staging enquanto APP1 está ativa exige retorno controlado à CORE/instalador ou executor USB; não declarar possível só com a API OTA atual.
3. **Validar os dois candidatos antes de comutar:** hash de flash, integridade e partições, identidade, capacidades declaradas. Se qualquer candidato falhar, **não ativar nenhum**.
4. **Ativar por ordem segura:** preferir firmware S3 que anuncia face-link v1 antigo e novo durante transição, depois piloto WROOM; ordem depende da matriz, nunca assumir uma ordem universal. Após cada boot, teste de identidade, `hello`, `face-state`, visor, comunicação, watchdog; congelar o próximo passo em caso de regressão.
5. **Commit funcional:** somente depois de a dupla funcionar, registrar bundle ativo como APROVADO com hashes, tempo, teste e recibo; nunca afirmar que "as duas atualizaram" porque recebemos 202/HTTP200 no envio de arquivo.
6. **Falha em uma placa:** supervisor/coordenador detecta qual etapa falhou, evita atualizações parciais repetidas, tenta retorno **controlado** à última combinação compatível e registra estado `DEGRADADO` se não conseguir. Como APP0 contém CORE em ambas, fallback pode significar perder temporariamente voz/olhos integrados, não voltar automaticamente a versões antigas das APP1. Backups/binários antigos e procedimento de reinstalação serão necessários.
7. **Repetir/retomar:** bundle_id + estado persistido do coordenador + idempotência (não reexecutar gravação concluída). Botão `Retomar diagnóstico` não deve disparar nova gravação.

### Papel do A22

- Melhor **coordenador de atualização** futuro: A22/MCP pode consultar e acompanhar as duas placas, manter histórico mesmo enquanto S3 reinicia. Não é necessário para o **rosto em uso normal**.
- Alternativa quando A22 fora do ar: instalador local autenticado pelo notebook, com **as mesmas validações**. Nunca exigir estar conectado ao ChatGPT para o rosto funcionar.
- Executor de atualizações ainda **não existe** no MCP atual: construir separadamente, com confirmação específica no celular ou outro fator de autorização, trilha de auditoria, proteção contra replay e nenhum shell genérico.
- Somente atualização explicitamente solicitada; sem instalar versões novas por polling automático.

## D. Critérios de aceite que impedem regressões

| Código | Teste automático/físico | Esperado |
|---|---|---|
| LINK-01 | S3/WROOM ligam em ordem invertida, mesmo Wi-Fi LAN | Redescoberta e identidade correta |
| LINK-02 | DHCP muda ambos IPs | Reconexão sem reflash e sem ajuste manual |
| LINK-03 | Dois dispositivos anunciam mesmo hostname | Recusa de identidade ambígua |
| LINK-04 | Wi-Fi convidado/isolamento de clientes | Erro claro e rosto autônomo, sem loop bloqueante |
| PROTO-01 | Face-link v1.0 e v1.1 | JSON backward-compatible, campos extras ignorados |
| PROTO-02 | Firmware S3 .50→.51 sem mudança major | Mesma WROOM funciona; CI e teste físico |
| PROTO-03 | Protocolo major diferente | Negativa explícita, fallback seguro |
| PROTO-04 | Texto desligado/Unicode/grande | Sem exposição indevida, sem travar OLED |
| BUNDLE-01 | Manifesto alterado/hashes errados | Instalação recusada antes de flash |
| BUNDLE-02 | WROOM indisponível | Bundle conjunto não se inicia |
| BUNDLE-03 | S3 atual APP1, CORE APP0 | **Nenhum** fluxo grava APP0 para atualizar LAB |
| BUNDLE-04 | Falha entre primeira e segunda ativação | Estado DEGRADED e instruções de rollback, não sucesso falso |
| BUNDLE-05 | Reinício do A22 durante coordenação | Processo retoma apenas verificação; não grava novamente automaticamente |
| BUNDLE-06 | Usuário não aprova ação | Sem alterações em partições/boot |
| BUNDLE-07 | Dupla reinicia e responde | Estado de bundle ativo confirmado nas duas placas |
| BUNDLE-08 | A22 desligado | Olhos continuam lendo S3 pela LAN normalmente |

## E. Plano de implementação sem desvio de escopo

1. **Antes de F1:** escrever contrato `face-link v1` estável; implementar `hello`/estado simulados e parser WROOM com testes host. Critérios PROTO-01/02/03; reproduzir troca de IP e nomes sem hardware.
2. **Na F1 S3 0.0.50:** incluir endpoints de compatibilidade e estado read-only, manter APP0 CORE .31 protegida e painel web. Não criar endpoints OTA extras sem auditoria.
3. **Na F2 WROOM:** implementar descoberta + validação v1 + OLED; instalar somente candidata APP1 após backup e autorização.
4. **Na F3 CONTROL:** criar primeiro botão **`Verificar compatibilidade`** que só compara a dupla; depois preparar executor A22 com aprovação forte e plano de bundle. Somente depois botão **`Atualizar conjunto`**.
5. **Na F4:** homologar mudanças reais de DHCP e versão .50→.51 com simulação e bancada, incluindo rollback de falha parcial. Registrar matriz de compatibilidade no GitHub para cada release.

## Decisões obrigatórias

- Versões de firmware diferentes **não** implicam incompatibilidade; quem define é a versão do contrato compartilhado e a matriz do pacote.
- Nada de IP fixo, endpoint amarrado ao número da versão do firmware, ou escrever em APP0 para trocar LAB da APP1.
- Atualizar duas placas é uma **transação coordenada com recuperação**, não uma escrita atômica.
- Não fazer migração silenciosa de protocolo maior: publicar adaptador ou bundle compatível aprovado.
- Qualquer gravação/boot/rede exige autorização explícita; nenhuma alteração automática foi autorizada por esta especificação.

**Referências:** `docs/PLANO-ENTREGA-BOTIZIN-050-S3-WROOM-CONTROL-2026-12-03.md`, `docs/ESPECIFICACAO-UI-AUDIO-OLED-BOTIZIN-050-2026-12-03.md`, `docs/A22-HOMOLOGACAO-BOOT-TUNEL-020-2026-12-03.md`, branch `wroom/voice-face-stable-043` e `candidate/ota3-0.0.31-panel-final`.
