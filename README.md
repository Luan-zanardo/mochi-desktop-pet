<div align="center">

<img src="docs/banner.svg" alt="Mochi, o bichinho que mora na sua tela" width="100%">

<br>

<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows11&logoColor=white" alt="Windows 10 e 11">
<img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
<img src="https://img.shields.io/badge/depend%C3%AAncias-zero-FF6B9A?style=for-the-badge" alt="Zero dependências">
<img src="https://img.shields.io/badge/rede-LAN%20(UDP)-8C5BFF?style=for-the-badge" alt="Rede local">
<img src="https://img.shields.io/badge/Jira-integrado-0052CC?style=for-the-badge&logo=jira&logoColor=white" alt="Integração com Jira">
<a href="https://github.com/Luan-zanardo/mochi-desktop-pet/releases/latest"><img src="https://img.shields.io/github/v/release/Luan-zanardo/mochi-desktop-pet?style=for-the-badge&color=FF8FB8&label=vers%C3%A3o" alt="Última versão"></a>

<p><i>🇺🇸 A pixel-art desktop pet for Windows: it walks on your taskbar, comments on what you do, visits your friends' PCs over the LAN and reminds you of your Jira tasks. Pure Python, zero dependencies.</i></p>

<h3>Um pet em pixel art que anda em cima da sua barra de tarefas,<br>comenta o que você faz, visita os PCs dos amigos e, de vez em quando, saca uma bazuca.</h3>

<a href="#-começando">Começando</a> ·
<a href="#-o-que-ele-faz">O que ele faz</a> ·
<a href="#-configurações">Configurações</a> ·
<a href="#-vários-pcs-na-rede">Rede</a> ·
<a href="#-jira">Jira</a> ·
<a href="#-privacidade">Privacidade</a>

<br><br>

<img src="docs/turma.svg" alt="Algumas aparências possíveis: Mochi, Rex, Broto, Pipoca, Lua e Ratão" width="92%">

<sub>Algumas aparências que dá pra montar no editor: cor, orelhas, olhos, acessório, rabo e tamanho.</sub>

</div>

---

## ✨ Destaques

<table>
<tr>
<td width="50%" valign="top">

### 🐾 Vive na sua tela
Anda, senta, dança, dorme quando você some e acorda quando você volta. Dá pra pegar, arrastar e **arremessar**: ele bate nas bordas da tela, sai rolando, fica tonto e, se cair de muito alto, **abre um paraquedas**. Com **mais de um monitor** ele anda por todos, pisando na barra de tarefas de cada um.

</td>
<td width="50%" valign="top">

### 💬 Comenta o que você faz
Percebe o programa em foco (Excel, DBeaver, Power BI, VS Code, Teams…), digitação frenética, mouse chacoalhando, Ctrl+C e a hora do almoço. **Sem ler teclas nem o que você copiou.**

</td>
</tr>
<tr>
<td valign="top">

### 🚀 Loucuras
Bazuca (às vezes no seu mouse), olhos laser, jetpack, festa com confete, OVNI que abduz ele, meteoro, ninja, carrinho e super pulo de paraquedas.

</td>
<td valign="top">

### 🏠 Cada PC tem o seu
Em rede, cada pessoa tem o **seu** bichinho. Leve o seu pra tela do amigo, convide o dele pra cá e veja os dois se abraçarem, apostarem corrida, dançarem e trocarem presentes.

</td>
</tr>
<tr>
<td valign="top">

### 📋 Lembra do Jira
Conta o que vence hoje, o que está atrasado e avisa quando chega tarefa nova. Mostra **só as suas** tarefas.

</td>
<td valign="top">

### 🎨 Do seu jeito
Editor com prévia animada, **ícone na bandeja** que acompanha o visual e uma janela de **Configurações** para ligar e desligar tudo.

</td>
</tr>
</table>

---

## 🚀 Começando

> **Mais fácil:** baixe o `.zip` da [última versão](https://github.com/Luan-zanardo/mochi-desktop-pet/releases/latest), extraia e dê dois cliques em `iniciar.bat`.
>
> **Precisa só do Python 3** para Windows (o instalador oficial já traz o tkinter). Não tem `pip install`.

```powershell
git clone https://github.com/Luan-zanardo/mochi-desktop-pet.git
cd mochi-desktop-pet
.\iniciar.bat
```

Ou dê dois cliques em **`iniciar.bat`**. Ele abre sem janela de console e o bichinho cai do céu de paraquedas. 🪂

O **ícone dele** aparece perto do relógio. No Windows 11, os ícones novos ficam escondidos na setinha `^`: arraste o dele para fora para deixá-lo sempre à mão.

| Onde | Clique | Botão direito |
|---|---|---|
| **Ícone da bandeja** | Abre as **Configurações** | Abre o menu completo |
| **No bichinho** | Ele reage e dá um pulinho | Abre o menu completo |
| **Arrastar** | Pega no colo; solte com força para arremessar | — |
| **Duplo clique** | Loucura aleatória | — |
| **4 cliques rápidos** | Ele fica bravo e saca a bazuca | — |

---

## 🧭 O menu

Clique com o botão direito no bichinho (ou no ícone da bandeja):

```
🐾 Mochi — em casa
├─ Fazer algo            ▸  pular, dancinha, girar, sentar, cochilar, carrinho, paraquedas, falar
├─ Loucuras              ▸  bazuca, bazuca no mouse, laser, jetpack, festa, OVNI, meteoro, ninja
├─ Visitas               ▸  levar o meu, convidar o de um amigo, chamar de volta
├─ Brincadeiras em rede  ▸  recado, esconde-esconde, bola, festa geral, reações, foguete
├─ Jira - minhas tarefas ▸  hoje, semana, atrasadas, resumo, ver todas
├─ ▶ Tocar música do YouTube... (tocando: ▸ pausar/continuar, próxima, outra música, parar)
├─ Sumir por um tempo    ▸  5 min · 15 min · 30 min · 1 h · 2 h · até eu chamar
├─ ☑ Ficar paradinho
├─ ☑ Modo silencioso
├─ Parar de dançar          (só quando está dançando com música)
├─ Notificações (N novas)... (só quando há avisos novos)
├─ Abrir a central...
├─ Editar aparência...
└─ Sair
```

### 🙈 Sumir por um tempo
Precisa apresentar algo ou focar? **Sumir por um tempo** esconde o bichinho (com uma nuvenzinha de fumaça) por 5 min, 15 min, 30 min, 1 h, 2 h ou até você chamar. Enquanto isso ele não fala, não aceita visitas e as visitas que estavam aqui voltam pra casa. Quando o tempo acaba, ele volta sozinho caindo do céu. Para trazer antes, use **Aparecer agora** no menu ou na Central.

---

## ⚙️ Central do Mochi

Clique no ícone da bandeja (ou **Abrir a central...** no menu). Tudo vale na hora e fica salvo.

| Página | O que tem |
|---|---|
| **Início** | Integrações ligadas, avisos não lidos, erros e os últimos avisos |
| **Plugins e integrações** | Catálogo com busca e filtro por categoria: ligar, desligar, configurar, contas, o que cada um acessa, limitações e o que você precisa configurar |
| **Notificações** | Ligar/desligar, prioridade mínima, tempo na tela, som, horário silencioso, silenciar por serviço e histórico com filtros |
| **Mascote** | Ficar paradinho · Modo silencioso · Esconder em tela cheia · Aparência · Sumir por um tempo |
| **Animações e jeitinho** | Comentar os programas · Reagir a digitação, mouse e Ctrl+C · Lembretes de horário · Cochilar · Loucuras automáticas (frequência: *de vez em nunca*, *normal* ou *caos total*) |
| **Rede e amigos** | PCs encontrados, ordem das telas, visitas, passeios, brincadeiras |
| **Privacidade** | O que está guardado, revogar acesso de cada plugin, apagar histórico e tudo das integrações |
| **Sistema** | Abrir junto com o Windows, memória e threads, log de erros, sobre |

## 🧩 Plugins

Cada plugin liga e desliga sozinho e **não roda nada em segundo plano quando está desligado**. Dá para controlar em três níveis: **global** (todas as integrações), **plugin** e **conta**.

| Plugin | O que faz | Precisa configurar? |
|---|---|---|
| 🎵 **Spotify (este PC)** | Dança enquanto a música toca no app do Spotify deste PC; para no pause ou no anúncio. Estilo, intensidade, mostrar o nome da música, só quando você está no PC | Não: lê só o título da janela do Spotify |
| ▶️ **Música do YouTube** | Você digita a música no menu do bichinho, ele acha no YouTube e toca **em segundo plano, sem abrir nada na tela**, seguindo o mix do YouTube. Pausar, continuar, próxima e parar. Dança **só enquanto sai som de verdade**: se a música parar, ele para junto. Propagandas não são puladas (veja [o porquê](docs/integracoes.md#música-do-youtube-youtube_musica)) | Não. Precisa do Chrome ou do Edge instalado (o Edge já vem no Windows) |
| 💻 **Sistema do Windows** | Bateria baixa (limite ajustável), carregador, **modo gamer** (some enquanto um jogo está aberto e volta quando fecha) e lembretes de horário | Não |
| 📋 **Jira** | O Jira de sempre, agora como plugin (pode desligar) | Endereço do Jira, e-mail e token de API |
| 📬 Gmail, Outlook, IMAP, agendas, Spotify (conta), GitHub, Discord, Telegram e outros | **Em desenvolvimento.** Aparecem no catálogo com a análise do que cada um exige, sem botão de conectar | Ver [docs/integracoes.md](docs/integracoes.md) |

A dança acompanha o **estado** da reprodução (tocando ou pausado); não sincroniza passos com o áudio.

---

## 🎭 O que ele faz

<details>
<summary><b>👀 O que ele percebe</b></summary>

- **Programa em foco**: DBeaver, Pentaho/Spoon, Apache Hop, Power BI, Excel, VS Code, navegador, YouTube, Teams, e-mail, terminal…
- **Digitação rápida**: só percebe que houve input sem o mouse mexer. **Não lê teclas.**
- **Mouse chacoalhando**: às vezes responde com bazuca.
- **Ctrl+C**: só percebe que a área de transferência mudou. **Não lê o conteúdo.**
- **PC parado** por 2 min: ele dorme e acorda quando você volta.
- **Horário**: almoço, café da tarde, fim do expediente, sextou.
- **Tela cheia** (vídeo, apresentação, jogo): ele se esconde.

</details>

<details>
<summary><b>🪂 Quedas, paraquedas e carrinho</b></summary>

- **Rolando**: arremessado ou caindo do alto, ele gira no ar, rola pelo chão e fica tonto, com estrelinhas.
- **Paraquedas**: abre sozinho quando ele cai de mais ou menos 1/4 da tela. Também aparece quando ele nasce, quando o OVNI devolve ele e no super pulo.
- **Carrinho**: ele tira um carrinho do bolso, buzina ("bi-bi!") e às vezes vai de carro até o PC do vizinho.

</details>

<details>
<summary><b>🎨 Editar a aparência</b></summary>

**Nome**, **cor** (12 sugestões ou qualquer cor), **orelhas** (gatinho, coelho, ursinho, antena), **olhos** (brilhantes, fofos, pontinho, sonolentos), **acessório** (laço, chapéu de festa, coroa, boné, folhinha, florzinha), **rabo**, cor do acessório e das bochechas, barriguinha, contorno e **tamanho**.

A prévia é animada e os olhinhos seguem o mouse. **Surpresa!** sorteia um visual. O ícone da bandeja é redesenhado na hora, e os amigos veem o visual novo quando ele for visitar.

</details>

---

## 🌐 Vários PCs na rede

Instale em cada PC e abra. Os PCs da mesma rede **se acham sozinhos**, e cada um tem o **seu próprio bichinho**. As telas formam um círculo da esquerda para a direita (a ordem dá pra mudar na Central, em **Rede e amigos**). Com vários monitores, o PC vizinho fica depois da borda do último monitor.

Com mais de um PC conectado, a página **Rede e amigos** mostra o **mapa da rede**: cada PC na ordem das telas, com os monitores dele, quem está em casa e quem está visitando quem. Clique num PC para levar o seu bichinho ou convidar o dele.

> Ao copiar a pasta para outro PC, **não** leve o `bitu_config.json` nem o `bichinho.ico`: eles são as configurações e o visual de quem copiou.

<details open>
<summary><b>🏠 Visitas</b></summary>

- **Levar o seu bichinho para o PC de alguém**: ele anda até a borda e aparece na tela do amigo. Também dá pra arremessar ele contra a borda.
- **Convidar o bichinho de um amigo**: ele vem andando até a sua tela. Se não puder, aparece o motivo ("tá ocupado", "já tá passeando"…).
- **Chamar o seu de volta**: clique na **casinha** que aparece no canto ou use o menu.
- A visita fica de 2 a 5 minutos e volta sozinha. Enquanto passeia, ele manda **cartões-postais** para o dono.
- Se o PC onde ele está for desligado, ele volta pra casa em alguns segundos.

**Na sua tela**, passe o mouse em cima de uma visita para ver de quem ela é. O duplo clique **faz carinho**, e o botão direito abre o menu dela.

</details>

<details>
<summary><b>🤝 Brincadeiras entre os bichinhos</b></summary>

Quando tem visita, eles brincam sozinhos de vez em quando. Também dá pra escolher no menu da visita:

| | | | |
|:-:|:-:|:-:|:-:|
| 🤗 Abraço | ✋ Toca aqui! | 💃 Batalha de dança | 🏁 Corrida |
| 🏃 Pega-pega | 💬 Conversinha | 📄 Guerra de bolinha de papel | 🎁 Troca de presentes |

</details>

<details>
<summary><b>🎉 Brincadeiras em rede</b></summary>

- **✉ Recado**: o seu bichinho leva o recado andando, com um envelope na mão, e lê em voz alta quando chega.
- **Esconde-esconde**: ele se esconde num PC aleatório e quem clicar nele primeiro ganha ponto no **placar**.
- **Bola de praia**: quica de uma tela para outra. Clique para chutar.
- **Festa em todos os PCs**, **reações** (coração, café?, bora almoçar?…) e **foguete no PC do vizinho**.

As mensagens têm limite de frequência, então ninguém consegue encher a tela do outro de spam.

</details>

<details>
<summary><b>🔌 Requisitos de rede</b></summary>

- Porta **UDP 47474** liberada. O Windows pergunta na primeira vez; se não perguntar, rode `liberar_firewall.bat` como administrador (ou peça para a TI).
- Se a rede bloquear broadcast (comum em rede corporativa com VLANs), coloque os IPs dos outros PCs em `PEERS_MANUAIS`, no topo do `ajudante.pyw`. Exemplo: `["10.0.0.15", "10.0.0.22"]`.

</details>

---

## 📋 Jira

Botão direito → **Jira - minhas tarefas** → **Conectar ao Jira...** (ou na aba **Jira** das Configurações)

1. **Endereço**: por exemplo, `suaempresa.atlassian.net`.
2. **E-mail** que você usa no Jira.
3. **Token de API**: crie em <https://id.atlassian.com/manage-profile/security/api-tokens>. No Jira Server/Data Center, deixe o e-mail vazio e use um *token de acesso pessoal*.
4. **Testar conexão** → **Salvar**.

Depois disso ele faz um resumo no começo do dia, lembra de vez em quando do que está atrasado ou vence hoje e avisa quando chega tarefa nova ou muda um prazo. Em *Ver todas as tarefas...* aparece uma lista agrupada por prazo; o duplo clique abre a tarefa no navegador.

A busca é sempre `assignee = currentUser() AND statusCategory != Done`, e ele ainda descarta qualquer tarefa que não seja sua.

---

## 🔒 Privacidade

- **Não lê teclas** nem o conteúdo da área de transferência. Só percebe *que* algo aconteceu.
- O **token do Jira** fica no **Gerenciador de Credenciais do Windows** (nunca no `bitu_config.json`), só trafega por HTTPS e só vai para o endereço do seu Jira.
- **Tokens das integrações** ficam criptografados com a proteção do Windows (DPAPI) em `companion_cofre.dat`: só o seu usuário, neste PC, consegue abrir. Nunca vão para o `bitu_config.json` nem para o log.
- O **log** apaga automaticamente qualquer coisa com cara de token ou senha.
- As **tarefas do Jira e os dados das integrações nunca vão para a rede** dos amigos.
- A **Música do YouTube** usa um navegador invisível com um **perfil só do Mochi** (em `%LOCALAPPDATA%\Mochi\youtube`), sem nenhuma conta sua. O Mochi manda para essa janela só os comandos de mídia (pausar, continuar, próxima) e olha no Mixer de volume se ela está tocando (sem gravar nada). A busca só acontece quando você pede.
- Plugins só vêm de dentro do app: **não existe instalação de código de terceiros**.
- Na rede local só trafega o estado dos bichinhos (posição, nome, aparência, visitas, brincadeiras, recados), o nome do PC, o formato dos monitores (só o tamanho e a posição de cada um, para o mapa) e há quanto tempo ele está ocioso. **Não existe comando remoto.**

---

## 🛠️ Para quem quer mexer

```
ajudante.pyw     o programa: bichinho, loucuras, rede, visitas e brincadeiras
aparencia.py     desenho em pixel art e geração do ícone
editor.py        janela de editar aparência
central/         Central do Mochi (janela com navegação lateral e uma página por arquivo)
companion/       integrações: plugins, contas, cofre, eventos, notificações (ver docs/integracoes.md)
painel.py        compatibilidade: aponta para a Central
bandeja.py       ícone perto do relógio (ctypes puro)
jira_bitu.py     cliente do Jira, cofre do token e quadro de tarefas
tests/           testes automáticos (py -m unittest discover -s tests)
docs/            banner e imagens deste README (gerar_banner.py recria)
```

- **Ajustes finos** no topo de `ajudante.pyw`: `ESCALA`, `LOUCURA_MIN/MAX`, `TEMPO_PRA_DORMIR`, `COOLDOWN_COMENTARIO`, `PORTA`, `GRUPO` (só PCs do mesmo grupo se enxergam) e `PEERS_MANUAIS`.
- **Falas**: ficam nas listas `APPS`, `PENSAMENTOS`, `DIGITANDO` etc. Adicione as suas!
- **Nome do PC** que aparece para os amigos: `"nome": "SeuNome"` no `bitu_config.json`.
- **Erros** (se houver) vão para `ajudante.log`, na mesma pasta.

<div align="center">

<br>

Feito com 💖, pixels e um pouco de caos.

</div>
