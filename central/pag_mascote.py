"""Páginas do mascote: as mesmas opções da janela antiga de Configurações, agora em páginas próprias."""
import tkinter as tk
from tkinter import ttk

from . import base as b
from .mapa import MapaRede


class Mascote(b.Pagina):
    def construir(s):
        f, p = s.f, s.pet
        b.titulo(f, "Mascote", "Como ele se comporta na sua tela.")
        b.secao(f, "No dia a dia")
        b.check(f, "Ficar paradinho", p.op["parado"], dica_txt="Ele não anda nem faz loucuras sozinho; só acompanha "
                                                              "o mouse com o olhar.")
        b.check(f, "Modo silencioso", p.op["silencioso"],
                dica_txt="Não fala nada sozinho. Das notificações, só as críticas aparecem.")
        b.check(f, "Esconder quando um programa estiver em tela cheia", p.op["tela_cheia"],
                dica_txt="Vídeos, apresentações e jogos ficam livres dele.")
        b.secao(f, "Aparência e tamanho")
        ttk.Label(f, text="Nome, cor, orelhas, olhos, acessório, rabo e tamanho ficam no editor.",
                  style="P.TLabel").pack(anchor="w")
        ttk.Button(f, text="Abrir o editor de aparência...", command=p.abrir_editor).pack(anchor="w", pady=(8, 0))
        b.secao(f, "Esconder por um tempo")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w")
        for rot, mins in (("15 min", 15), ("30 min", 30), ("1 hora", 60), ("Até eu chamar", None)):
            ttk.Button(lin, text=rot, command=lambda m=mins: p.sumir(m)).pack(side="left", padx=(0, 6))
        b.dica(f, "Também no botão direito do mascote e no cabeçalho desta janela.", 0)


class Animacoes(b.Pagina):
    def construir(s):
        f, p = s.f, s.pet
        b.titulo(f, "Animações e jeitinho", "O que ele faz sozinho e quando comenta as coisas.")
        b.secao(f, "Comentários")
        b.check(f, "Comentar os programas que você usa", p.op["comentar_apps"],
                dica_txt="Excel, DBeaver, Power BI, navegador...")
        b.check(f, "Reagir à digitação rápida, ao mouse chacoalhando e ao Ctrl+C", p.op["comentar_atividade"],
                dica_txt="Ele só percebe que algo aconteceu: nunca lê teclas nem o que foi copiado.")
        b.check(f, "Comentários de horário", p.op["comentar_horario"],
                dica_txt="Almoço, café da tarde, fim do expediente, sextou.")
        b.secao(f, "Comportamentos espontâneos")
        b.check(f, "Tirar um cochilo quando o PC fica parado", p.op["dormir"])
        b.check(f, "Loucuras automáticas", p.op["loucuras"],
                dica_txt="Bazuca, OVNI, meteoro, ninja... (pelo menu sempre dá).")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", padx=(24, 0), pady=(4, 0))
        ttk.Label(lin, text="Frequência:", style="P.TLabel").pack(side="left", padx=(0, 8))
        for val, rot in (("pouca", "De vez em nunca"), ("normal", "Normal"), ("muita", "Caos total")):
            ttk.Radiobutton(lin, text=rot, value=val, variable=p.op["frequencia"],
                            style="P.TRadiobutton").pack(side="left", padx=(0, 10))
        b.secao(f, "Reações às integrações")
        ttk.Label(f, text="Dançar com música, modo gamer e alertas ficam nas páginas de cada plugin.",
                  style="P.TLabel").pack(anchor="w")
        lin = ttk.Frame(f, style="P.TFrame")
        lin.pack(anchor="w", pady=(8, 0))
        if s.comp:
            for pid, rot in (("spotify_local", "🎵 Dança com o Spotify"), ("sistema", "💻 Modo gamer e bateria")):
                if pid in s.comp.catalogo:
                    ttk.Button(lin, text=rot, command=lambda x=pid: s.c.ir("plugin", x)).pack(side="left", padx=(0, 6))
            ttk.Button(lin, text="🔔 Reagir a notificações",
                       command=lambda: s.c.ir("notificacoes")).pack(side="left", padx=(0, 6))


class Rede(b.Pagina):
    def construir(s):
        f, p = s.f, s.pet
        b.titulo(f, "Rede e amigos", "Bichinhos de outros PCs da mesma rede local.")
        s.l_rede = ttk.Label(f, text="", style="P.TLabel", wraplength=560, justify="left")
        s.l_rede.pack(anchor="w", pady=(4, 0))
        s.caixa_mapa = ttk.Frame(f, style="P.TFrame")
        b.secao(s.caixa_mapa, "Mapa da rede")
        s.mapa = MapaRede(s.caixa_mapa, p)
        s.mapa.pack(anchor="w")
        b.dica(s.caixa_mapa, "Na ordem das telas: andando pra um lado o bichinho passa para o PC vizinho, e o "
                             "último e o primeiro se ligam. Clique num PC para levar o seu ou convidar o dele.", 0)
        s.ordem = ttk.Frame(f, style="P.TFrame")
        s.ordem.pack(anchor="w", pady=(6, 0))
        ttk.Button(s.ordem, text="◀ Mover meu PC pra esquerda", command=lambda: p.mover_posicao(-1)).pack(side="left")
        ttk.Button(s.ordem, text="Mover meu PC pra direita ▶", command=lambda: p.mover_posicao(1)).pack(
            side="left", padx=(6, 0))
        b.secao(f, "Visitas")
        b.check(f, "Aceitar visitas e convites", p.op["visitas"],
                dica_txt="Os bichinhos dos amigos podem vir passear na sua tela.")
        b.check(f, "Passear sozinho pelos PCs dos amigos", p.op["passear"])
        b.check(f, "Brincar sozinho com as visitas", p.op["brincar_visitas"],
                dica_txt="Abraço, corrida, dança, pega-pega...")
        b.secao(f, "Brincadeiras")
        b.check(f, "Receber festa, foguetes, bolas e reações dos amigos", p.op["efeitos_amigos"])
        b.dica(f, "Recados e esconde-esconde ficam no menu do botão direito → Brincadeiras em rede.", 0)
        b.secao(f, "O que vai pela rede")
        b.dica(f, "Só o estado dos bichinhos (posição, nome, aparência, visitas, brincadeiras, recados), o nome do "
                  "PC, o formato dos monitores (para o mapa) e há quanto tempo ele está ocioso. Nada das integrações (e-mails, Jira, música) vai para a rede.",
               0)

    def atualizar(s):
        p = s.pet
        if not p.net:
            txt = "Rede desligada (a porta UDP está ocupada ou bloqueada)."
        else:
            n = len(p.anel())
            telas = len(p.telas)
            txt = (f"Este PC: {p.nome_pc}  ·  porta UDP {p.net.porta}"
                   + (f"  ·  {telas} monitores (o bichinho anda por todos)" if telas > 1 else "") + "\n"
                   + (f"{n} PCs conectados." if n > 1 else
                      "Nenhum outro PC encontrado ainda. O mapa aparece quando outro PC com o Mochi entrar na rede."))
        s.l_rede.configure(text=txt)
        if p.net and len(p.anel()) > 1:
            if not s.caixa_mapa.winfo_ismapped():
                s.caixa_mapa.pack(anchor="w", fill="x", after=s.l_rede)
                s.ordem.pack(anchor="w", pady=(6, 0), after=s.caixa_mapa)
            s.mapa.atualizar()
        else:
            s.caixa_mapa.pack_forget()
            s.ordem.pack_forget()
