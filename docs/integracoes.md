# Integrações do Mochi: guia técnico

Como o sistema de plugins funciona e como criar um plugin novo. O plano geral e a análise de cada serviço estão em [plano-companion.md](plano-companion.md).

## Peças

| Arquivo | Papel |
|---|---|
| `companion/contrato.py` | Contrato de plugin (`Plugin`, `Planejado`), `Opcao`, `Evento`, categorias, prioridades e estados |
| `companion/plugins.py` | Catálogo fixo (`CATALOGO_MODULOS`), `Gerente` (uma thread por plugin ou por conta, com espera crescente em erro, de 5 s até 300 s) e `Contexto` |
| `companion/eventos.py` | Barramento: qualquer thread publica; a thread da interface consome em `bombear()`. Repetidos com a mesma `chave` em 10 min são descartados |
| `companion/configuracoes.py` | Configurações em 3 níveis (global → plugin → conta) dentro de `bitu_config.json["companion"]`, sem segredos |
| `companion/cofre.py` | Cofre criptografado com DPAPI (`companion_cofre.dat`); chaves `plugin:conta:nome` |
| `companion/notificacoes.py` | Filtros (global, plugin, conta, prioridade mínima, horário silencioso), agrupamento de rajadas e histórico em memória |
| `companion/mascote.py` | Mascot Controller: única porta dos plugins para o mascote (falar, avisar, dançar, modo gamer, silenciar) |
| `companion/servicos/` | Os plugins |
| `central/` | A janela da Central (uma página por arquivo) |

## Fluxo

```
thread do plugin ──trabalhar(ctx)──► ctx.publicar(Evento) ──► fila
                                                               │ (thread da interface, ~30x/s)
                                                    Eventos.bombear()
                                         ┌─────────────────────┴───────────────┐
                              Notificacoes.receber()                 plugin.reagir(ev, mascote, opções)
                          (filtros → balão/aviso + histórico)        (dançar, modo gamer, ...)
```

Plugins nunca mexem no Tk diretamente: a thread deles só publica eventos.

## Estados

`desligado` · `precisa configurar` · `conectando` · `ativo` · `erro` · `em desenvolvimento`. Um plugin em erro não derruba os outros: o `Gerente` registra a mensagem, espera e tenta de novo.

## Regra dos 3 níveis

Um plugin roda quando **as integrações estão ligadas** (global) **e** o plugin está ligado **e** (se tiver contas) a conta está ativa. Ele notifica quando, além disso, as notificações globais, as do plugin e as da conta estão ligadas, a prioridade passa do mínimo e não é horário silencioso. Avisos **críticos** furam o horário silencioso e o modo silencioso.

## Criar um plugin

```python
from companion import contrato as ct

class MeuPlugin(ct.Plugin):
    id = "meu_plugin"
    nome = "Meu plugin"
    categoria = "produtividade"
    descricao = "O que ele faz, em uma linha."
    icone = "🧪"
    permissoes = ["O que ele lê, em linguagem simples"]
    eventos = ["meu_plugin.algo"]
    intervalo = 60          # segundos entre chamadas de trabalhar()
    opcoes = [ct.Opcao("avisar", "Avisar quando acontecer", "bool", True)]

    def trabalhar(self, ctx):          # na thread do plugin
        if algo_aconteceu():
            ctx.publicar(ct.Evento("meu_plugin.algo", self.id, texto="Aconteceu!",
                                   prioridade=ct.NORMAL, chave="id-unico"))
        ctx.estado("Tudo certo")

    def reagir(self, ev, mascote, opcoes):   # na thread da interface
        if ev.tipo == "meu_plugin.algo":
            mascote.comemorar()

PLUGINS = [MeuPlugin]
```

Depois inclua o módulo em `CATALOGO_MODULOS` (`companion/plugins.py`). A lista é fixa de propósito: não existe carregamento de código de terceiros.

- Para segredos use `ctx.guardar_segredo(nome, valor)` e `ctx.segredo(nome)`. Nunca guarde tokens nas opções.
- Com `multi_conta = True` cada conta ganha sua thread e seu `ctx.conta`. Um botão "Adicionar conta" só aparece se o plugin implementar `nova_conta(central, ao_terminar)`.
- Desconectar uma conta chama `revogar_conta(companion, conta_id)`, se existir, e depois apaga tudo de `plugin:conta:` no cofre.

## Plugins prontos

### Spotify (este PC): `spotify_local`
Lê o título da janela do `Spotify.exe` a cada 1,5 s. `Artista - Música` = tocando; `Spotify`, `Spotify Free` ou `Spotify Premium` = pausado; anúncio = trata como parado. **Não precisa de conta nem de configuração.** Limitação: só enxerga o app de desktop deste PC. Celular e navegador ficam para o plugin com conta (fase 3b).

### Sistema do Windows: `sistema`
Bateria via `GetSystemPowerStatus` (a cada 30 s; aviso uma vez por descarga e crítico em 5% ou menos), carregador, jogo em foco (pastas de jogos conhecidas mais a lista "sempre é jogo" e a lista "nunca é jogo") e lembretes `HH:MM texto`, um por linha.

### Jira: `jira`
Adaptador do cliente que já existia (`jira_bitu.py`). Desligar o plugin para as consultas e tira o Jira do menu. O token continua no Gerenciador de Credenciais do Windows.

## Testes

```
py -m unittest discover -s tests
```

Cobrem cofre, eventos, configurações em 3 níveis, várias contas, filtros de notificação, isolamento de erros, espera crescente, threads ligando e desligando, catálogo, Spotify (inclusive uma janela de verdade com o nome `Spotify.exe`), sistema e a integração do Companion.
