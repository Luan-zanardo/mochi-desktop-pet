# Mochi Companion: diagnóstico e plano

Documento da Fase 1: como o projeto funciona hoje, o que cada integração pedida permite de verdade e em que ordem vamos construir. Nenhum código foi alterado nesta fase.

---

## 1. Diagnóstico do projeto atual

### Tecnologia
- **Python 3 + tkinter**, sem nenhuma dependência externa. Tudo que é Windows (bandeja, janela transparente, cofre de senhas, ociosidade, janela em foco) é feito com `ctypes`.
- Roda com `pythonw` via `iniciar.bat`. Uma instância por usuário (mutex `Local\BituBichinhoDeTela`).

### Arquivos
| Arquivo | Linhas | Papel |
|---|---:|---|
| `ajudante.pyw` | ~4.000 | Tudo do mascote: classe `Pet` (247 métodos), efeitos, rede UDP (`Net`), visitas (`Visitante`), menus, sentidos, loucuras |
| `aparencia.py` | 300 | Desenho em pixel art e geração do `.ico` |
| `editor.py` | 210 | Janela de editar aparência |
| `painel.py` | 250 | Janela de Configurações (5 abas), aberta pelo clique na bandeja |
| `bandeja.py` | 120 | Ícone perto do relógio (Shell_NotifyIcon via ctypes) |
| `jira_bitu.py` | 620 | Cliente do Jira, cofre do token, resumos, `Gerente` (thread + fila), janelas |

### Como o mascote funciona
- **Janela**: uma janela tkinter transparente do tamanho da tela, sempre no topo. Os cliques passam direto, exceto em cima do bichinho.
- **Laço**: `tick()` roda 30 vezes por segundo e chama `update()` e `render()`. `update()` chama `sense()` (percebe o PC), `net_tick()` (rede), `jira_tick()` (Jira) e roda o roteiro atual.
- **Animações**: são *roteiros* (geradores Python: `sc_dancinha`, `sc_bazooka`, `sc_dormir`…) executados um passo por quadro com `self.run(...)`. Falas com `self.say(...)`, avisos com `Toast` e `Banner`.
- **Menu do botão direito**: `popup_menu()` com submenus `menu_acoes`, `menu_loucuras`, `menu_visitas`, `menu_brincadeiras`, `menu_jira`, `menu_sumir`, `menu_rede`.
- **Bandeja**: `bandeja.Bandeja` só anota os cliques; o laço principal executa (`processar()`). Clique esquerdo abre `painel.Painel`; botão direito abre o menu.
- **Configurações**: `bitu_config.json` (aparência, escala, opções liga/desliga em `"opcoes"`, Jira sem o token, placar). As opções são `tk.BooleanVar` que salvam sozinhas (`iniciar_opcoes` / `mudou_opcao`).
- **Segredos**: o token do Jira fica no Gerenciador de Credenciais do Windows (`CredWriteW`), nunca no JSON.
- **Integração externa existente (Jira)**: é o modelo que vamos generalizar. Uma thread busca os dados e devolve por uma fila, e o mascote só lê a fila no `tick()`. Assim, uma API lenta ou fora do ar nunca trava a animação.

### Pontos de integração (onde o novo sistema se encaixa)
1. **`tick()`**: um único `companion.bombear()` por quadro, que entrega ao mascote os eventos que chegaram das threads.
2. **Ações do mascote**: `run(sc_*)`, `say()`, `Toast`, `muted`, `sumir()`. O *Mascot Controller* vai ser uma camada fina em cima disso, sem mexer nos roteiros.
3. **`sense()`**: já detecta a janela em foco, o que serve para o evento "abriu um jogo".
4. **Bandeja e `painel.py`**: viram a porta de entrada da nova Central.
5. **`jira_bitu.Gerente`**: vira o primeiro plugin, sem reescrever o cliente.

### Problemas a resolver no caminho
- `ajudante.pyw` é um arquivo enorme. O novo sistema vai todo para um pacote separado (`companion/`), e o mascote só ganha alguns pontos de contato.
- O menu do botão direito cresceu. Vamos deixá-lo só com ações rápidas e mover o resto para a Central.

---

## 2. Viabilidade de cada integração

Legenda: ✅ dá para fazer bem · ⚠️ dá, com limitações · ❌ não existe forma oficial

| Integração | Viável | Como | O que você precisa configurar | Limitações reais |
|---|:-:|---|---|---|
| **Spotify (API)** | ⚠️ | Web API, OAuth com PKCE (sem senha secreta), consulta `currently-playing` a cada ~5 s só quando a integração está ligada | Criar um app em developer.spotify.com e informar o **Client ID**. Redirect: `http://127.0.0.1:<porta>/callback` (o Spotify não aceita `localhost`) | Apps em modo de desenvolvimento só funcionam para poucos usuários cadastrados no painel do Spotify. Não existe push: é consulta periódica. Funciona com a música tocando **no celular**, porque o estado é da conta |
| **Spotify (no PC)** | ✅ | Lê o título da janela do app Spotify ("Artista - Música" quando toca). Sem conta, sem internet | Nada | Só o Spotify deste PC. Não sabe o dispositivo nem a capa do álbum |
| **Gmail** | ⚠️ | Gmail API com consulta incremental (`history.list` a cada 1 a 2 min) | Projeto no Google Cloud com a Gmail API ativa, tela de consentimento e **OAuth Client (Desktop)** | Ler e-mail é escopo *restrito*. Em modo "Teste" o Google **expira o login a cada 7 dias**, e publicar exige verificação do Google. Push via Pub/Sub precisa de um servidor, o que não serve para um app de desktop. Alternativa: **IMAP** com senha de app |
| **IMAP (qualquer e-mail)** | ✅ | `imaplib`, que já vem no Python | Servidor e **senha de app** (Gmail e Yahoo) | Outlook.com e Microsoft 365 não aceitam mais senha no IMAP. Para eles, use o plugin Outlook |
| **Outlook / Microsoft 365** | ✅ | Microsoft Graph com consulta incremental (*delta*). Login pelo **código de dispositivo** (sem senha no app) | Registrar um app no Entra ID (portal Azure): contas pessoais e corporativas, cliente público, permissões `Mail.Read`, `Calendars.Read`, `offline_access` | Webhooks do Graph exigem um endereço HTTPS público, então no desktop usamos *delta*. Contas de empresa podem exigir autorização do administrador |
| **Google Agenda** | ✅ | Calendar API (`events.list` com `syncToken`) | O mesmo projeto do Google | Mesmo aviso dos 7 dias enquanto o app estiver em modo "Teste" |
| **Agenda do Outlook** | ✅ | Graph `calendarView` | O mesmo app do Entra ID | — |
| **Notificações do Windows / WhatsApp** | ⚠️ | API oficial `UserNotificationListener`, com permissão do usuário | — | Exige que o app tenha **identidade de pacote** (MSIX ou "pacote com local externo", assinado). Um script Python solto não consegue. Precisa de uma etapa de empacotamento só para isso. Ler o banco de dados interno de notificações do Windows ou do WhatsApp **não** será feito |
| **WhatsApp Business** | ⚠️ | WhatsApp Business Platform (Cloud API) | Conta Meta Business, número verificado e um **servidor com webhook** | Serve só para números Business, não para o WhatsApp pessoal |
| **Discord** | ⚠️ | Bot oficial (seus próprios servidores) ou notificações do Windows | Criar um bot no Discord Developer Portal | **Não existe API para a sua conta pessoal.** Automatizar conta pessoal ("self-bot") é proibido e pode dar banimento. Menções e DMs da sua conta só chegam pelo caminho das notificações do Windows |
| **Telegram** | ✅ | Bot API com *long polling* | Criar um bot com o @BotFather e colar o token | O bot só vê conversas e grupos em que foi adicionado |
| **GitHub** | ✅ | API de notificações (respeita o intervalo `X-Poll-Interval`), status de Actions | Token pessoal com escopo `notifications` (ou login por dispositivo) | — |
| **GitLab** | ✅ | API de To-Dos e pipelines | Token pessoal (`read_api`) | — |
| **Home Assistant** | ✅ | API REST/WebSocket local | URL e token de longa duração | — |
| **Philips Hue** | ✅ | API local da ponte Hue | Apertar o botão da ponte para parear | — |
| **Notion, Trello, Todoist, Asana** | ✅ | APIs oficiais com token | Token de cada serviço | Notion: só as páginas compartilhadas com a integração |
| **Google Drive, OneDrive, Dropbox** | ✅ | APIs oficiais | OAuth de cada serviço | — |
| **Steam** | ⚠️ | Web API (status de amigos) e detecção local do jogo aberto | Chave da Steam Web API | Perfis privados não aparecem |
| **Epic Games** | ❌ | Sem API pública para usuários | — | Alternativa: detectar o jogo aberto no PC |
| **YouTube / YouTube Music** | ⚠️ | YouTube Data API (inscrições, uploads) | Projeto no Google | Não existe API de "o que está tocando". Alternativa: a sessão de mídia do Windows |
| **Teams, Zoom, Google Meet** | ⚠️ | Reuniões via agenda (Graph e Google). Teams via Graph | As contas da agenda | "Estou em chamada agora" não tem API simples. Usamos o horário da reunião na agenda e o app aberto em primeiro plano |
| **OpenAI, Gemini, Claude** | ✅ | APIs oficiais | Chave de API (paga) | O conteúdo enviado sai do seu PC. Resumir e-mails com IA só com autorização explícita, por conta |
| **Ollama** | ✅ | API local (`localhost:11434`) | Ollama instalado | Tudo fica no seu PC |

**Consequência prática:** nenhuma integração com conta funciona sem você registrar um app no serviço (Spotify, Google e Microsoft) ou gerar um token. O app vai ter um **assistente de configuração** em cada plugin explicando passo a passo e pedindo só o que for necessário. Sem isso, o plugin aparece como "precisa de configuração", nunca como conectado de mentira.

---

## 3. Arquitetura proposta

Tudo novo fica em um pacote separado. O mascote não conhece os serviços: ele só recebe eventos.

```
companion/
  __init__.py          Companion: liga tudo e expõe bombear() para o tick()
  contrato.py          Contrato do plugin: id, nome, categoria, versão, ícone, autenticação,
                       permissões, multi-conta, eventos, ações, configurações, estado
  plugins.py           Plugin Manager: catálogo, ligar/desligar, isolamento de falhas
  contas.py            Account Manager: N contas por plugin, nome, estado, última sincronização,
                       opções e permissões por conta
  auth.py              Authentication Manager: OAuth 2.0 com PKCE (loopback 127.0.0.1),
                       código de dispositivo, renovação e revogação de tokens
  cofre.py             Armazenamento seguro: Gerenciador de Credenciais + DPAPI do Windows
                       (tokens grandes criptografados para o seu usuário). Nada em JSON ou log
  eventos.py           Event Manager: fila thread-safe, deduplicação, entrega no tick()
  notificacoes.py      Notification Manager: prioridades, agrupamento, histórico, lidas,
                       silenciar por serviço e conta, horários silenciosos
  automacoes.py        Automation Manager: QUANDO (evento) + SE (condições) → FAÇA (ações),
                       com histórico de execuções
  configuracoes.py     Settings Manager: 3 níveis (global → plugin → conta), salvo em JSON
  mascote.py           Mascot Controller: dançar, alerta, comemorar, falar, silenciar, sumir.
                       Traduz ações em chamadas ao Pet que já existe
  servicos/            Integration Services, um arquivo por serviço:
    sistema.py           bateria, jogo aberto, horário, ociosidade (sem conta)
    spotify_local.py     Spotify deste PC (sem conta)
    spotify.py           Spotify Web API
    jira.py              adaptador do jira_bitu.py atual
    outlook.py           Graph: e-mail e agenda
    google.py            Gmail e Google Agenda
    imap.py              IMAP genérico
    github.py, telegram.py, ...  (Fase 5)
central/
  janela.py            Nova Central: navegação lateral (Início, Plugins, Contas,
                       Notificações, Automações, Configurações, Privacidade, Sistema)
  paginas/*.py         Uma página por seção; cada plugin desenha a sua página de configurações
tests/
  test_*.py            unittest (já vem no Python), com servidores falsos locais
```

### Regras de projeto
- **Cada plugin roda na sua thread** e conversa com o resto só por eventos. Se um plugin travar ou der erro, aparece "erro" na Central e os outros seguem normais.
- **Custo zero quando desligado**: nenhum plugin ativo significa nenhuma thread e nenhuma consulta.
- **Consultas espaçadas**: cada plugin declara o seu intervalo mínimo e respeita os limites do serviço (`Retry-After`, `X-Poll-Interval`). Se a internet cair, ele espera cada vez mais antes de tentar de novo.
- **Plugins só de dentro do projeto**: o catálogo é uma lista fixa de módulos do pacote `companion.servicos`. Nada de carregar código de pastas aleatórias (proteção contra execução arbitrária). Plugins de terceiros ficam para depois, com permissões declaradas.
- **Ações sensíveis** (responder e-mail, criar evento, mandar conteúdo para IA) sempre pedem confirmação na hora.

### O que muda nos arquivos atuais
| Arquivo | Mudança |
|---|---|
| `ajudante.pyw` | Cria o `Companion`, chama `bombear()` no `tick()`, ganha uns poucos métodos para o Mascot Controller (por exemplo, um modo "dançando" que entra e sai sozinho). O menu do botão direito fica só com ações rápidas. **Nada de loucuras, rede ou visitas é removido** |
| `painel.py` | As abas atuais viram páginas da nova Central (Mascote, Animações, Rede). A janela antiga é substituída pela Central, com o mesmo conteúdo |
| `bandeja.py` | Clique esquerdo abre a Central e o botão direito ganha um menu curto da bandeja. A correção do travamento continua |
| `jira_bitu.py` | Não muda. Ganha um adaptador para funcionar como plugin |
| `bitu_config.json` | Ganha as seções `plugins`, `contas` (sem segredos), `notificacoes` e `automacoes`. As configurações antigas são migradas automaticamente |

---

## 4. Etapas

| Fase | Entrega | Precisa de algo seu? |
|---|---|---|
| ✅ **2. Infraestrutura** | Pacote `companion/`, contrato de plugin, contas, cofre, eventos, configurações em 3 níveis, Central com navegação lateral, Jira migrado para plugin, testes | Não |
| ✅ **3a. Plugins sem conta** | Sistema (bateria abaixo de X%, jogo aberto → modo gamer, horários) e **Spotify deste PC → dança** | Não |
| **3b. Plugins com conta** | Spotify (API, inclusive no celular), Outlook/M365 (e-mail e agenda), Gmail e Google Agenda, IMAP | Registrar os apps nos serviços (o assistente explica) |
| **4. Notificações e automações** | Central de notificações com prioridades, histórico e silenciar; editor visual de regras QUANDO / SE / FAÇA | Não |
| **5. Expansão** | GitHub, GitLab, Telegram, Discord (bot), Home Assistant, Notion, Todoist, Ollama e IA | Tokens de cada serviço |
| **5b. WhatsApp e notificações do Windows** | Empacotamento com identidade (pacote com local externo, assinado) e o listener de notificações | Instalar um certificado de assinatura local |
| **6. Testes** | Múltiplas contas, expiração de token, queda de internet, API fora do ar, memória, compatibilidade com tudo que já existe | Testar com as suas contas reais |

Cada fase termina com testes automáticos rodando e o mascote antigo funcionando igual.

**Andamento (15/12/2026):** fases 2 e 3a entregues. Centro de notificações (prioridades, horário silencioso, silenciar por serviço, histórico) adiantado da fase 4. Detalhes técnicos em [integracoes.md](integracoes.md).

### Fontes consultadas
- Spotify, Redirect URIs: https://developer.spotify.com/documentation/web-api/concepts/redirect_uri
- Google, OAuth em produção e modo de teste: https://developers.google.com/identity/protocols/oauth2/production-readiness/overview
- Microsoft, listener de notificações: https://learn.microsoft.com/windows/apps/develop/notifications/app-notifications/notification-listener
- Microsoft, identidade para apps não empacotados: https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/grant-identity-to-nonpackaged-apps
- Microsoft Graph, notificações por webhook: https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks
- Microsoft Graph, visão geral das notificações: https://learn.microsoft.com/en-us/graph/change-notifications-overview

Os limites do modo de desenvolvimento do Spotify mudaram em 2026, e as fontes encontradas não concordam sobre os números. Isso será conferido no painel do Spotify na Fase 3b.
