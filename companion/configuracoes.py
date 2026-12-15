"""Settings Manager e Account Manager: configurações em 3 níveis (global → plugin → conta).

Tudo fica na seção "companion" do bitu_config.json, junto com as configurações antigas do mascote,
que não são tocadas. Segredos NUNCA ficam aqui: eles vão para o cofre (cofre.py).

    "companion": {
      "global":  {"ligado": true, "notificacoes": true, ...},
      "plugins": {"spotify_local": {"ativo": true, "notificar": true, "opcoes": {...}}},
      "contas":  {"gmail": [{"id": "a1b2c3", "nome": "Pessoal", "identificacao": "eu@...", ...}]}
    }

Regra dos 3 níveis: uma coisa só acontece se estiver ligada no nível global E no plugin E na conta.
"""
import copy
import secrets
import time

GLOBAL_PADRAO = {
    "ligado": True,              # liga/desliga todas as integrações de uma vez
    "notificacoes": True,        # liga/desliga todas as notificações
    "prioridade_minima": 3,      # só mostra notificações com prioridade <= isto (1 crítica ... 4 informativa)
    "duracao": 7,                # segundos que o aviso fica na tela
    "animacoes": True,           # o mascote reage às notificações (pulinho, alerta)
    "som": False,                # bipe do Windows nas notificações importantes
    "silencio_inicio": "",       # horário silencioso, "22:00"
    "silencio_fim": "",          # "07:00"
    "historico": True,           # guardar histórico de notificações (só nesta sessão)
}
CONTA_PADRAO = {"ativa": True, "notificar": True, "opcoes": {}, "permissoes": []}


class Config:
    def __init__(s, carregar, salvar, catalogo=None):
        """carregar()/salvar(dict): as funções do mascote que leem e gravam o bitu_config.json inteiro."""
        s._carregar, s._salvar = carregar, salvar
        s.catalogo = catalogo or {}  # id -> classe do plugin (para saber os padrões das opções)
        c = (carregar() or {}).get("companion") or {}
        s.dados = {
            "global": {**GLOBAL_PADRAO, **(c.get("global") or {})},
            "plugins": dict(c.get("plugins") or {}),
            "contas": dict(c.get("contas") or {}),
        }
        s.estado_contas = {}     # (plugin, conta) -> {"estado": ..., "msg": ..., "sync": ts}  (só em memória)
        s.ao_mudar = []          # funções chamadas depois de cada mudança salva

    # ---------- gravação ----------
    def salvar(s):
        cfg = s._carregar() or {}
        cfg["companion"] = copy.deepcopy(s.dados)
        s._salvar(cfg)
        for f in list(s.ao_mudar):
            f()

    # ---------- nível global ----------
    def g(s, chave):
        return s.dados["global"].get(chave, GLOBAL_PADRAO.get(chave))

    def set_g(s, chave, valor):
        s.dados["global"][chave] = valor
        s.salvar()

    # ---------- nível plugin ----------
    def _padrao_ativo(s, pid):
        return bool(getattr(s.catalogo.get(pid), "ativo_por_padrao", False))

    def _p(s, pid):
        return s.dados["plugins"].setdefault(pid, {"ativo": s._padrao_ativo(pid), "notificar": True, "opcoes": {}})

    def plugin_ativo(s, pid):
        return bool(s.dados["plugins"].get(pid, {}).get("ativo", s._padrao_ativo(pid)))

    def set_plugin_ativo(s, pid, ativo):
        s._p(pid)["ativo"] = bool(ativo)
        s.salvar()

    def plugin_notifica(s, pid):
        return bool(s.dados["plugins"].get(pid, {}).get("notificar", True))

    def set_plugin_notifica(s, pid, v):
        s._p(pid)["notificar"] = bool(v)
        s.salvar()

    def _opcao_def(s, pid, chave):
        cls = s.catalogo.get(pid)
        for o in (getattr(cls, "opcoes", None) or []):
            if o.chave == chave:
                return o
        return None

    def opcao(s, pid, chave, conta=None):
        """Valor efetivo: o da conta (se a opção for por conta e a conta tiver), senão o do plugin,
        senão o padrão declarado pelo plugin."""
        od = s._opcao_def(pid, chave)
        if conta is not None:
            c = s.conta(pid, conta)
            if c and chave in c.get("opcoes", {}):
                return od.validar(c["opcoes"][chave]) if od else c["opcoes"][chave]
        ops = s.dados["plugins"].get(pid, {}).get("opcoes", {})
        if chave in ops:
            return od.validar(ops[chave]) if od else ops[chave]
        return od.padrao if od else None

    def set_opcao(s, pid, chave, valor, conta=None):
        od = s._opcao_def(pid, chave)
        if od:
            valor = od.validar(valor)
        if conta is not None:
            c = s.conta(pid, conta)
            if c is None:
                raise KeyError(conta)
            c.setdefault("opcoes", {})[chave] = valor
        else:
            s._p(pid).setdefault("opcoes", {})[chave] = valor
        s.salvar()

    # ---------- nível conta (Account Manager) ----------
    def contas(s, pid):
        return s.dados["contas"].get(pid, [])

    def conta(s, pid, cid):
        return next((c for c in s.contas(pid) if c["id"] == cid), None)

    def adicionar_conta(s, pid, nome, identificacao=""):
        """Sem limite artificial de contas. Devolve o id novo."""
        cid = secrets.token_hex(4)
        while s.conta(pid, cid):
            cid = secrets.token_hex(4)
        c = {"id": cid, "nome": (nome or "Conta").strip()[:60], "identificacao": identificacao[:200],
             "criada": time.time(), "ultima_sync": None, **copy.deepcopy(CONTA_PADRAO)}
        s.dados["contas"].setdefault(pid, []).append(c)
        s.salvar()
        return cid

    def renomear_conta(s, pid, cid, nome):
        c = s.conta(pid, cid)
        if c:
            c["nome"] = (nome or c["nome"]).strip()[:60]
            s.salvar()

    def set_conta(s, pid, cid, chave, valor):
        """chave: "ativa", "notificar", "identificacao", "ultima_sync" ou "permissoes"."""
        c = s.conta(pid, cid)
        if c is None:
            raise KeyError(cid)
        c[chave] = valor
        s.salvar()

    def remover_conta(s, pid, cid, cofre=None):
        """Desconecta: apaga a conta da configuração e TODOS os segredos dela no cofre."""
        lst = s.dados["contas"].get(pid, [])
        s.dados["contas"][pid] = [c for c in lst if c["id"] != cid]
        s.estado_contas.pop((pid, cid), None)
        s.salvar()  # isto para a thread da conta (e espera ela terminar) antes de apagar os segredos
        if cofre is not None:
            cofre.apagar_prefixo(f"{pid}:{cid}:")

    # ---------- regra dos 3 níveis ----------
    def deve_rodar(s, pid, cid=None):
        if not s.g("ligado") or not s.plugin_ativo(pid):
            return False
        if cid is not None:
            c = s.conta(pid, cid)
            return bool(c and c.get("ativa", True))
        return True

    def deve_notificar(s, pid, cid=None):
        if not (s.g("notificacoes") and s.plugin_notifica(pid) and s.deve_rodar(pid, cid)):
            return False
        if cid is not None:
            c = s.conta(pid, cid)
            return bool(c and c.get("notificar", True))
        return True

    # ---------- privacidade ----------
    def apagar_plugin(s, pid, cofre=None):
        """Revoga tudo de um plugin: desliga, apaga contas, opções e segredos."""
        s.dados["plugins"].pop(pid, None)
        s.dados["contas"].pop(pid, None)
        for k in [k for k in s.estado_contas if k[0] == pid]:
            s.estado_contas.pop(k, None)
        s.salvar()
        if cofre is not None:
            cofre.apagar_prefixo(f"{pid}:")
