"""Mapa da rede: os PCs na ordem das telas, com os monitores de cada um e onde estão os bichinhos."""
import tkinter as tk

from . import base as b

LARG, ALT = 176, 178      # tamanho de cada PC no mapa
TELA_L, TELA_A = 140, 70  # área onde os monitores são desenhados


class MapaRede(tk.Canvas):
    def __init__(s, pai, pet, largura=620):
        super().__init__(pai, bg=b.CARTAO, highlightthickness=0, width=largura, height=ALT + 20)
        s.pet = pet
        s.largura = largura
        s._assin = None
        s._areas = []  # (x0, y0, x1, y1, pc) para o clique
        s.bind("<Button-1>", s._clique)
        s.configure(cursor="hand2")

    def atualizar(s):
        dados = s.pet.mapa_rede() if s.pet.net else []
        assin = repr(dados)
        if assin == s._assin:
            return
        s._assin = assin
        s.delete("all")
        s._areas = []
        por_linha = max(1, (s.largura + 24) // (LARG + 24))
        linhas = (len(dados) + por_linha - 1) // por_linha
        s.configure(height=max(1, linhas) * (ALT + 26))
        for i, pc in enumerate(dados):
            lin, col = divmod(i, por_linha)
            x, y = col * (LARG + 24), lin * (ALT + 26)
            s._pc(x, y, pc)
            if i < len(dados) - 1 and col < por_linha - 1:  # seta até o vizinho da direita
                s.create_text(x + LARG + 12, y + 50, text="⇄", fill=b.CINZA, font=("Segoe UI", 13))

    def _pc(s, x, y, pc):
        eu = pc["eu"]
        s.create_rectangle(x, y, x + LARG, y + ALT, fill=b.LILAS if eu else "#FFFFFF",
                           outline=b.ROXO if eu else b.BORDA, width=2 if eu else 1)
        # monitores em escala
        telas = pc["telas"]
        x0 = min(t[0] for t in telas)
        y0 = min(t[1] for t in telas)
        x1 = max(t[2] for t in telas)
        y1 = max(t[3] for t in telas)
        esc = min(TELA_L / max(1, x1 - x0), TELA_A / max(1, y1 - y0))
        ox = x + (LARG - (x1 - x0) * esc) / 2
        oy = y + 14 + (TELA_A - (y1 - y0) * esc) / 2
        for t in telas:
            s.create_rectangle(ox + (t[0] - x0) * esc + 1, oy + (t[1] - y0) * esc + 1,
                               ox + (t[2] - x0) * esc - 1, oy + (t[3] - y0) * esc - 1,
                               fill="#2D2A3E", outline="#8E89A8")
        base_y = oy + (y1 - y0) * esc - 4
        meio = x + LARG / 2
        bichos = []
        if pc["em_casa"]:
            bichos.append("🙈" if pc["escondido"] else "🐾")
        bichos += ["🐾"] * min(4, len(pc["visitas"]))
        for k, emo in enumerate(bichos):
            s.create_text(meio + (k - (len(bichos) - 1) / 2) * 18, base_y, text=emo, anchor="s",
                          font=("Segoe UI Emoji", 11), fill="#FF8FAB" if k == 0 and pc["em_casa"] else "#FFFFFF")
        if len(telas) > 1:
            s.create_text(x + LARG - 6, y + 6, text=f"{len(telas)} telas", anchor="ne", fill=b.CINZA,
                          font=("Segoe UI", 7))
        # textos
        ty = y + TELA_A + 24
        s.create_text(meio, ty, text=pc["nome"] + ("  (você)" if eu else ""), font=("Segoe UI", 9, "bold"),
                      fill=b.ROXO_ESCURO, width=LARG - 10)
        if pc["escondido"]:
            est = f"{pc['pnome']} está escondido"
        elif pc["em_casa"]:
            est = f"{pc['pnome']} está em casa"
        else:
            est = f"{pc['pnome']} saiu para passear"
        s.create_text(meio, ty + 18, text=est, font=("Segoe UI", 8), fill=b.CINZA, width=LARG - 10)
        if pc["visitas"]:
            vis = ", ".join(pc["visitas"][:3]) + ("..." if len(pc["visitas"]) > 3 else "")
            s.create_text(meio, ty + 36, text=f"Visitas: {vis}", font=("Segoe UI", 8), fill=b.VERDE,
                          width=LARG - 10)
        if not pc["aceita"]:
            s.create_text(meio, ty + 54, text="não aceita visitas agora", font=("Segoe UI", 7), fill=b.CINZA)
        s._areas.append((x, y, x + LARG, y + ALT, pc))

    def _clique(s, e):
        pc = next((a[4] for a in s._areas if a[0] <= e.x <= a[2] and a[1] <= e.y <= a[3]), None)
        if not pc:
            return
        p = s.pet
        m = tk.Menu(s, tearoff=0)
        if pc["eu"]:
            if not p.present:
                m.add_command(label=f"Chamar o {p.nome} de volta", command=p.chamar)
            else:
                m.add_command(label="Este é o seu PC", state="disabled")
        else:
            vivos = p.vivos()
            if pc["id"] not in vivos:
                return
            if p.present and pc["aceita"]:
                m.add_command(label=f"Levar o {p.nome} pro PC do {pc['nome']}", command=lambda: p.levar_para(pc["id"]))
            if pc["em_casa"] and pc["id"] not in p.visitantes:
                m.add_command(label=f"Convidar o {pc['pnome']} pra cá", command=lambda: p.convidar(pc["id"]))
            if not p.present and p.onde == pc["id"]:
                m.add_command(label=f"Chamar o {p.nome} de volta", command=p.chamar)
            if m.index("end") is None:
                m.add_command(label="Nada para fazer com este PC agora", state="disabled")
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
