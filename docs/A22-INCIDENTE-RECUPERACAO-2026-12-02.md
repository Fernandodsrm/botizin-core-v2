# BOTIZIN — Incidente A22 / descoberta ESP32 — 02/12/2026

**Estado:** causa imediata confirmada nos logs; causa do conflito de processos ainda a validar.  
**Natureza:** auditoria de código + capturas do A22 + consultas MCP somente-leitura.  
**Escopo:** A22/Termux/PRoot/MCP/tunnel-client/descoberta LAN. Nenhum firmware ou serviço foi alterado ao registrar isto.  
**Regra:** não criar um terceiro supervisor, não reconfigurar IPs fixos nem apagar processos sem identificar proprietário.

## Resposta à pergunta principal

**A troca do IP da S3/WROOM não causou diretamente a falha do túnel MCP.** O túnel falou com `127.0.0.1:8765`, um endereço de loopback **do próprio A22**, independente de `192.168.0.x` atribuído às placas. Uma reinicialização do roteador pode ser um gatilho compartilhado de reconexões, falhas de ordem de inicialização e mudança de DHCP, mas a causalidade exata do gatilho inicial não foi demonstrada.

## Evidência observada

| Fato | Origem | Conclusão permitida |
|---|---|---|
| `oauth discovery ... connect: connection refused` em `127.0.0.1:8765` | `tunnel-boot.log`, 02/12 18:54 UTC | MCP não aceitava conexões **naquele instante** |
| `startup catalog failed; control-plane polling disabled` | mesmo log | túnel entrou em estado de falha; não continuou servindo normalmente |
| `127.0.0.1:8765` respondeu mais tarde Uvicorn HTTP 404 em `/` e `/mcp` | teste posterior do A22 | porta voltou; **404 não prova falha do MCP**: `servidor.py` usa caminho `/mcp/<identificador>` |
| `127.0.0.1:18080/readyz` = 503, porta ocupada, `tunnel` contado como zero processos pelo supervisor | diagnóstico MCP `consultar_status_a22` | supervisão detectou falha mas não localizou um processo elegível para reinício |
| O usuário mostrou laços shell `while true` para `servidor.py` e `tunnel-client`, além de termos código de supervisor Linux v2 | captura 17:26 + `supervisor_linux.py` | **forte hipótese de iniciadores legados concorrentes**; confirmar o proprietário de cada PID antes de desativar |
| Novo túnel com porta de saúde alternativa `18081` permitiu ferramenta ChatGPT consultar placas, enquanto `18080/readyz` seguia 503 | chamadas MCP | conexão externa possível, porém a instância principal continuou sem homologação de saúde |
| S3 CORE .31 passou a `192.168.0.20` e WROOM .40 a `192.168.0.21`; ambas responderam | `consultar_status_ambas` | mecanismo MCP de descoberta **sob demanda** lidou com IPs novos |
| `dispositivos.json` ficou antigo | `diagnostico_supervisor` | mapeador periódico não executou; **não é evidência de placa offline** |

## Mecanismos que já existem e devem ser preservados

1. `tools/a22/supervisor_termux.py` — mantém SSH 8022 e supervisiona o processo Linux PRoot; lock contra múltiplas instâncias do próprio watchdog.
2. `tools/a22/supervisor_linux.py` — inicia MCP 8765 antes do tunnel-client; observa `/readyz` em 18080; grace 90 s e cooldown 120 s; bloqueia parada de PIDs não reconhecidos.
3. `tools/a22/mapear_rede.py` — tenta IP anterior e mDNS, depois procura na rede privada local, verificando assinatura e IP anunciado.
4. `tools/a22/diagnostico_supervisor.py` — diagnóstico periódico somente-leitura, diferenciado `503` de saúde `200`.
5. `tools/a22_command_center/instalar_descoberta_ip_v1.py` — descoberta sob demanda no MCP, que localizou ambas as placas mesmo com mapa periódico antigo.
6. `tools/a22/test_supervisors.py` e `tools/a22/test_diagnostico_supervisor.py` — testes de regressão offline existentes.

## Falha de recuperação localizada no código

No `supervisor_linux.py`, a identificação dos processos de túnel exige comando iniciado com o **caminho absoluto exato** `/root/botizin-tunnel/tunnel-client` e perfil `--profile botizin-a22`. Nas capturas há um laço antigo que chama `./tunnel-client`. Isso **pode explicar** por que o processo não é reconhecido, embora ocupe 18080; ainda não há confirmação do PID proprietário da porta.

Se `/readyz` é 503 e a porta 18080 está ocupada, mas `pids("tunnel")` é vazio, o supervisor entra no ramo `TUNNEL: ambiguous process/occupied port; no unsafe restart`. Essa proteção impede parada insegura, **mas também impede recuperação autônoma nesse estado**.

Além disso, `mapear_rede.py` só é chamado em `supervisor_linux.py` quando `mcp and health==200`: uma pane do túnel externo paralisa a descoberta **local** periódica. O MCP faz uma segunda descoberta sob demanda, independente desse fluxo.

Os logs de `address already in use` em 8765 também sugerem concorrência de iniciadores, porém não comprovam qual PID lançou cada instância.

## Plano mínimo — corrigir o existente, não criar outro sistema

**P0: proveniência dos iniciadores.** Inventariar exclusivamente por leitura PIDs, cmdline, PPID e dono das portas 8765/18080/18081; cruzar com os dois laços `while true` vistos na captura e com o supervisor v2. Não encerrar nada sem identificar processo e risco para acesso SSH. Uma vez confirmado, manter um **único dono** de cada serviço, preferencialmente o supervisor já existente.

**P1: recuperação do túnel.** Corrigir a identificação segura de processos sob PRoot, incluindo inicializações por caminho relativo apenas quando o diretório executável for validado. Garantir que falha de OAuth/startup resulte em tentativa limitada de recuperação após disponibilidade real do MCP. Não usar `pkill -f` genérico nem matar processo de origem desconhecida.

**P2: desacoplar descoberta LAN.** Permitir a atualização de `dispositivos.json` quando o MCP/rede local estiverem disponíveis, independentemente de `health==200`. Manter limites de taxa, verificação de identidade e proibição de varredura em VPN/rede pública.

**P3: observabilidade existente.** No `diagnostico_supervisor.py`, registrar códigos distintos para: MCP sem HTTP; túnel 503; 18080 ocupada sem processo identificado; processos MCP/túnel duplicados; mapa LAN desatualizado mas consulta direta funciona. Sem gravar chaves, tokens, URL privada de MCP ou logs brutos no GitHub.

**P4: regressão controlada.** Testes offline para 8765 indisponível no boot, 503 persistente com porta 18080 ocupada, detecção de processo relativo/autenticado, IP alternado de S3/WROOM e falha do túnel sem parar mapeamento LAN. Depois, teste físico de retorno de rede com captura do diagnóstico *antes e depois*. Aceite: recuperação sem intervenção manual, por duas interrupções consecutivas, sem perder SSH.

## O que NÃO fazer

- Não atribuir toda falha a DHCP/IP sem evidência. `127.0.0.1` não muda com o roteador.
- Não definir reserva de IP como remédio do `tunnel-client`. Reserva pode ajudar encaminhamentos locais estáticos, mas não corrige `/readyz=503`.
- Não trocar porta 8022/8765/18080 como primeira ação.
- Não remover o watchdog existente nem instalar outro sobre ele.
- Não declarar que a automação funciona apenas porque serviços respondem quando reiniciados todos de uma vez.
- Não executar reparos automáticos na WROOM/S3; permanecer em leitura.

## Critério para encerramento

(A) serviço MCP 8765 funcional; (B) um único processo dono do túnel principal e `/readyz` HTTP 200; (C) mapa S3/WROOM atualizado mesmo após mudança de DHCP e sem depender do túnel; (D) SSH 8022 sempre preservado; (E) confirmação externa por chamadas MCP, sem comandos manuais no A35; (F) reinicialização parcial e retorno da rede repetidos com evidência. A homologação deve comparar estado ao vivo com código/commit **efetivamente instalado** no A22; ler apenas o GitHub não prova que os mesmos arquivos estão sendo executados.

## Vínculos de código

- `tools/a22/supervisor_linux.py`
- `tools/a22/supervisor_termux.py`
- `tools/a22/mapear_rede.py`
- `tools/a22/diagnostico_supervisor.py`
- `tools/a22_command_center/instalar_descoberta_ip_v1.py`
- `tools/a22/test_supervisors.py`

**Status do incidente:** aberto. O diagnóstico é suficiente para delimitar um pequeno reparo, **não** para autorizar limpeza de processos ou implantação automática ainda.
