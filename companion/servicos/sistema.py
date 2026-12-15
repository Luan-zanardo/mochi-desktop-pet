"""Sistema: bateria, carregador, jogos abertos e lembretes de horário. Tudo local, sem conta.

- Bateria: GetSystemPowerStatus (a cada 30 s). Avisa uma vez por descarga quando passa do limite.
- Jogos: olha o programa em primeiro plano a cada 3 s. Conta como jogo se o .exe estiver numa pasta
  de jogos conhecida (Steam, Epic, Riot, Xbox, GOG, EA, Ubisoft, Battle.net) ou na sua lista.
- Lembretes: linhas "HH:MM texto" que você escreve; cada um avisa uma vez por dia.
"""
import datetime
import os
import time

from .. import contrato as ct
from . import _win

PASTAS_DE_JOGOS = ["\\steamapps\\common\\", "\\epic games\\", "\\riot games\\", "\\xboxgames\\",
                   "\\gog galaxy\\games\\", "\\gog games\\", "\\ea games\\", "\\electronic arts\\",
                   "\\ubisoft game launcher\\games\\", "\\battle.net\\", "\\blizzard\\"]
NAO_SAO_JOGOS = {"steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe", "riotclientservices.exe",
                 "riotclientux.exe", "battle.net.exe", "galaxyclient.exe", "eadesktop.exe", "upc.exe"}


def e_jogo(caminho, extras=(), ignorar=()):
    if not caminho:
        return False
    exe = os.path.basename(caminho).lower()
    if exe in ignorar or exe in NAO_SAO_JOGOS:
        return False
    if exe in extras:
        return True
    c = caminho.lower()
    return any(p in c for p in PASTAS_DE_JOGOS)


def lista_exes(texto):
    itens = [x.strip().lower() for x in (texto or "").replace(";", ",").replace("\n", ",").split(",")]
    return {i if i.endswith(".exe") else i + ".exe" for i in itens if i}


def ler_lembretes(texto):
    """'09:30 Daily\n14:00 Tomar água' -> [(570, 'Daily'), (840, 'Tomar água')]. Linhas inválidas são ignoradas."""
    saida = []
    for linha in (texto or "").splitlines():
        linha = linha.strip()
        if len(linha) < 5 or linha[2] != ":":
            continue
        try:
            h, m = int(linha[:2]), int(linha[3:5])
        except ValueError:
            continue
        if 0 <= h < 24 and 0 <= m < 60:
            saida.append((h * 60 + m, linha[5:].strip() or "Lembrete!"))
    return saida


class Sistema(ct.Plugin):
    id = "sistema"
    nome = "Sistema do Windows"
    categoria = "sistema"
    descricao = "Bateria fraca, carregador, modo gamer quando você abre um jogo e lembretes por horário."
    versao = "1.0"
    icone = "💻"
    autenticacao = ["nenhuma"]
    permissoes = ["Ler o nível da bateria", "Ver qual programa está em primeiro plano (só o caminho do .exe)"]
    ativo_por_padrao = True  # só lê coisas locais, custa quase nada
    intervalo = 3
    eventos = [("sistema.bateria_baixa", "Bateria abaixo do limite"),
               ("sistema.carregador", "Ligou ou tirou da tomada"),
               ("sistema.jogo_aberto", "Abriu um jogo"),
               ("sistema.jogo_fechado", "Saiu do jogo"),
               ("sistema.lembrete", "Chegou a hora de um lembrete")]
    acoes = []
    opcoes = [
        ct.Opcao("bateria", "Avisar quando a bateria estiver fraca", "bool", True),
        ct.Opcao("bateria_limite", "Avisar abaixo de", "int", 15, minimo=5, maximo=50, unidade="%"),
        ct.Opcao("carregador", "Avisar quando ligar ou tirar da tomada", "bool", False),
        ct.Opcao("gamer", "Modo gamer: esconder e silenciar o mascote durante jogos", "bool", True,
                 dica="Ele volta sozinho quando você sai do jogo."),
        ct.Opcao("jogos_extras", "Outros jogos (nomes dos .exe, separados por vírgula)", "texto", "",
                 dica="Ex.: minecraft.exe, javaw.exe"),
        ct.Opcao("jogos_ignorar", "Não contar como jogo", "texto", "", dica="Ex.: um launcher que você deixa aberto"),
        ct.Opcao("lembretes", "Lembretes por horário (um por linha: HH:MM texto)", "texto", "",
                 dica="Ex.: 09:30 Daily do time", linhas=4),
    ]
    limitacoes = "A detecção de jogos é pelo local do .exe. Jogos fora dessas pastas: adicione na lista."

    def __init__(s, bateria=None, em_foco=None, agora=None):
        super().__init__()
        s._bateria = bateria or _win.bateria
        s._em_foco = em_foco or _win.programa_em_foco
        s._agora = agora or datetime.datetime.now

    def trabalhar(s, ctx):
        m = ctx.memoria
        partes = []
        # ----- bateria (a cada 30 s) -----
        if time.monotonic() >= m.get("prox_bateria", 0):
            m["prox_bateria"] = time.monotonic() + 30
            b = s._bateria()
            m["bat"] = b
            if b and b["tem_bateria"]:
                pct, tomada = b["porcento"], b["na_tomada"]
                if "tomada" in m and m["tomada"] != tomada and ctx.opcao("carregador"):
                    ctx.publicar(ct.Evento("sistema.carregador", s.id, {"na_tomada": tomada},
                                           texto="Carregador ligado. Obrigado!" if tomada else "Tirou da tomada.",
                                           prioridade=ct.INFORMATIVA))
                m["tomada"] = tomada
                limite = ctx.opcao("bateria_limite")
                if pct is not None:
                    if tomada or pct > limite + 5:
                        m["avisou_bat"] = False
                    elif pct <= limite and not m.get("avisou_bat") and ctx.opcao("bateria"):
                        m["avisou_bat"] = True
                        critica = pct <= 5
                        ctx.publicar(ct.Evento("sistema.bateria_baixa", s.id, {"porcento": pct},
                                               texto=f"Bateria em {pct}%! Liga na tomada.",
                                               prioridade=ct.CRITICA if critica else ct.IMPORTANTE))
        b = m.get("bat")
        if b and b["tem_bateria"] and b["porcento"] is not None:
            partes.append(f"Bateria {b['porcento']}%{' (na tomada)' if b['na_tomada'] else ''}")
        # ----- jogos -----
        caminho, _ = s._em_foco()
        jogo = e_jogo(caminho, lista_exes(ctx.opcao("jogos_extras")), lista_exes(ctx.opcao("jogos_ignorar")))
        atual = m.get("jogo")
        if jogo:
            exe = os.path.basename(caminho)
            if atual != exe:
                ctx.publicar(ct.Evento("sistema.jogo_aberto", s.id, {"exe": exe}))
                m["jogo"] = exe
            partes.append(f"Jogando: {exe}")
        elif atual and caminho:  # trocou para outro programa que não é jogo
            ctx.publicar(ct.Evento("sistema.jogo_fechado", s.id, {"exe": atual}))
            m["jogo"] = None
        # ----- lembretes -----
        agora = s._agora()
        hm, hoje = agora.hour * 60 + agora.minute, agora.date().isoformat()
        feitos = m.setdefault("lembretes_feitos", set())
        for minuto, texto in ler_lembretes(ctx.opcao("lembretes")):
            chave = f"{hoje} {minuto} {texto}"
            if minuto <= hm < minuto + 5 and chave not in feitos:
                feitos.add(chave)
                ctx.publicar(ct.Evento("sistema.lembrete", s.id, {"texto": texto}, texto=f"⏰ {texto}",
                                       prioridade=ct.NORMAL))
        ctx.estado(" · ".join(partes) or "Tudo tranquilo")

    def parar(s, ctx):
        if ctx.memoria.get("jogo"):  # desligou no meio do jogo: devolve o mascote
            ctx.publicar(ct.Evento("sistema.jogo_fechado", s.id, {"exe": ctx.memoria["jogo"]}))

    def reagir(s, ev, mascote, op):
        if ev.tipo == "sistema.jogo_aberto" and op.get("gamer"):
            mascote.modo_gamer(True, ev.dados.get("exe", ""))
        elif ev.tipo == "sistema.jogo_fechado":
            mascote.modo_gamer(False)


PLUGINS = [Sistema]
