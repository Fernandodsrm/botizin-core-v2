# Face-Link v1 — primeira entrega de código

Este diretório contém **implementação de referência executável no A22/Windows** para **consulta**, validação de identidade da S3, negociação de protocolo, texto curto e rejeição de mensagens antigas. Não substitui a implementação C++ nas ESP32. Não inicia OTA, não reinicia dispositivos, não grava flash e não cria comandos de controle.

O objetivo é impedir regressões quando o firmware S3 mudar `0.0.50 → 0.0.51`, mas continuar usando `face-link major=1`.

No A22 ou Windows (quando o firmware S3 implementar as rotas Face-Link), execute o **diagnóstico somente leitura**:

```bash
python tools/face_link/preflight.py --host botizin-s3.local
```

Retorna JSON com estado, versão, compatibilidade e sem texto de conversa. Um código de saída diferente de zero significa indisponibilidade ou incompatibilidade — não reinicia e não grava nada.

Execute testes no Python 3.11+:

```bash
python -m unittest discover -s tools/face_link/tests -v
```

A API esperada (AINDA NÃO implementada na S3 real) é `GET /botizin/v1/hello` e `GET /botizin/v1/face-state`. mDNS `botizin-s3.local` depende de resolução multicast no sistema/rede; na WROOM a lógica de descoberta terá implementação própria. Os limites e textos estão definidos no contrato [Face-Link](../../docs/CONTRATO-S3-WROOM-COMPATIBILIDADE-ATUALIZACAO-2026-12-03.md).

**Status de entrega:** código de validação/referência + testes. **Ainda pendentes:** endpoints reais S3, implementação WROOM, autenticação para qualquer operação com efeito, integração física, atualização coordenada de firmware.

**Segurança:** mDNS e uma resposta JSON com identidade alegada não são autenticação criptográfica. Este módulo é só de leitura e não pode autorizar flashes ou ações. Qualquer texto de usuário deve ser efêmero e explicitamente habilitado antes de ser exposto pela S3.
