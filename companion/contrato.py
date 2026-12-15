"""Contrato dos plugins: o que cada integração declara e os métodos que pode implementar.

Um plugin nunca mexe no mascote nem na interface diretamente:
- o trabalho pesado roda em `trabalhar(ctx)`, numa thread só dele;
- ele avisa o que aconteceu com `ctx.publicar(Evento(...))`;
- a reação padrão (dançar, avisar...) fica em `reagir(evento, mascote, opcoes)`, que roda na thread
  da interface e só fala com o Mascot Controller.
"""

CATEGORIAS = [
    ("comunicacao", "Comunicação"),
    ("emails", "E-mails"),
    ("produtividade", "Produtividade"),
    ("calendarios", "Calendários"),
    ("musica", "Música e entretenimento"),
    ("desenvolvimento", "Desenvolvimento"),
    ("arquivos", "Arquivos e armazenamento"),
    ("jogos", "Jogos"),
    ("ia", "Inteligência artificial"),
    ("casa", "Casa inteligente"),
    ("sistema", "Sistema operacional"),
    ("automacao", "Automação"),
]
NOME_CATEGORIA = dict(CATEGORIAS)

# prioridades das notificações (menor número = mais urgente)
CRITICA, IMPORTANTE, NORMAL, INFORMATIVA = 1, 2, 3, 4
NOME_PRIORIDADE = {CRITICA: "Crítica", IMPORTANTE: "Importante", NORMAL: "Normal", INFORMATIVA: "Informativa"}

# estados de um plugin ou de uma conta
DESLIGADO = "desligado"
PRECISA_CONFIGURAR = "precisa_configurar"
CONECTANDO = "conectando"
ATIVO = "ativo"
ERRO = "erro"
PLANEJADO = "planejado"
NOME_ESTADO = {DESLIGADO: "Desligado", PRECISA_CONFIGURAR: "Precisa configurar", CONECTANDO: "Conectando…",
               ATIVO: "Ativo", ERRO: "Com erro", PLANEJADO: "Em desenvolvimento"}


class Opcao:
    """Uma configuração própria do plugin, desenhada automaticamente na página dele.

    tipo: "bool", "int" (com minimo/maximo), "escolha" (escolhas = [(valor, rótulo)]) ou "texto".
    por_conta=True: cada conta pode ter o seu valor (senão vale para o plugin inteiro).
    """

    def __init__(s, chave, rotulo, tipo="bool", padrao=None, dica="", minimo=None, maximo=None,
                 escolhas=None, por_conta=False, unidade="", linhas=1):
        s.chave, s.rotulo, s.tipo, s.padrao, s.dica = chave, rotulo, tipo, padrao, dica
        s.linhas = linhas  # para "texto": quantas linhas a caixa tem na tela
        s.minimo, s.maximo, s.escolhas, s.por_conta, s.unidade = minimo, maximo, escolhas or [], por_conta, unidade

    def validar(s, valor):
        """Devolve o valor convertido e dentro dos limites (ou o padrão, se não der)."""
        try:
            if s.tipo == "bool":
                return bool(valor)
            if s.tipo == "int":
                v = int(valor)
                if s.minimo is not None:
                    v = max(s.minimo, v)
                if s.maximo is not None:
                    v = min(s.maximo, v)
                return v
            if s.tipo == "escolha":
                return valor if valor in [e[0] for e in s.escolhas] else s.padrao
            return str(valor)[:2000]
        except (TypeError, ValueError):
            return s.padrao


class Evento:
    """Algo que aconteceu numa integração. `tipo` usa pontos: "musica.tocando", "sistema.bateria_baixa"."""

    def __init__(s, tipo, plugin, dados=None, conta=None, prioridade=INFORMATIVA, texto=None, chave=None):
        s.tipo, s.plugin, s.dados, s.conta = tipo, plugin, dict(dados or {}), conta
        s.prioridade = prioridade
        s.texto = texto          # se tiver texto, é candidato a notificação
        s.chave = chave          # eventos com a mesma chave em pouco tempo são ignorados (duplicados)
        s.ts = None              # preenchido pelo Event Manager

    def __repr__(s):
        return f"Evento({s.tipo!r}, {s.plugin!r}, {s.dados!r})"


class Plugin:
    """Classe base. Cada integração herda daqui e preenche os atributos abaixo."""

    id = ""                      # identificador único, sem espaços
    nome = ""
    categoria = "automacao"
    descricao = ""
    versao = "1.0"
    icone = "🔌"                 # emoji (a interface é tkinter, sem imagens externas)
    autenticacao = []            # ex.: ["nenhuma"], ["oauth2_pkce"], ["token"], ["codigo_dispositivo"]
    permissoes = []              # o que o plugin acessa, em português claro (mostrado ao usuário)
    multi_conta = False          # aceita várias contas?
    eventos = []                 # [(tipo, descrição)]
    acoes = []                   # [(id, descrição)]: ações que automações podem pedir
    opcoes = []                  # [Opcao, ...]
    intervalo = 30               # segundos entre rodadas de trabalhar() (respeitar limites do serviço)
    precisa_thread = True        # False: o plugin não tem trabalho em segundo plano
    requisitos = ""              # o que o usuário precisa configurar fora do app (texto)
    limitacoes = ""              # o que o serviço não permite (texto honesto)
    documentacao = ""            # link da documentação oficial

    def __init__(s):
        s.estado_msg = ""        # detalhe do estado (ex.: "Spotify fechado", mensagem de erro)

    # ----- chamados na thread do plugin -----
    def iniciar(s, ctx):
        """Uma vez, antes da primeira rodada (thread do plugin)."""

    def trabalhar(s, ctx):
        """Uma rodada de trabalho. Chamado a cada `intervalo` segundos. Pode publicar eventos."""

    def parar(s, ctx):
        """Ao desligar (thread do plugin)."""

    # ----- chamados na thread da interface -----
    def reagir(s, evento, mascote, opcoes):
        """Reação padrão a um evento deste plugin (dançar, avisar...)."""

    def configurado(s, cfg):
        """True se o plugin tem tudo que precisa para rodar (ex.: Client ID preenchido)."""
        return True

    def botoes(s, mascote, cfg):
        """Botões extras da página do plugin: [(rótulo, função sem argumentos)]. Thread da interface."""
        return []


class Planejado(Plugin):
    """Integração que ainda não foi implementada: aparece no catálogo só com a análise de viabilidade,
    sem nenhum botão de conectar (nada de conexão de mentira)."""
    planejado = True
    precisa_thread = False
    fase = ""
