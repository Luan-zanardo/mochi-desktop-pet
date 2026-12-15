"""Jira: adaptador para o cliente que já existia (jira_bitu.py), sem reescrevê-lo.

O trabalho continua sendo feito pelo jira_bitu.Gerente (thread própria + fila), como antes.
Este plugin só coloca o Jira na Central: ligar/desligar, estado e os botões de configurar e ver tarefas.
Por enquanto é uma conta só, porque o jira_bitu guarda um único token no cofre do Windows.
"""
import time

from .. import contrato as ct


class Jira(ct.Plugin):
    id = "jira"
    nome = "Jira"
    categoria = "produtividade"
    descricao = "Resumo do dia, lembretes do que vence e aviso de tarefa nova. Só as tarefas atribuídas a você."
    versao = "1.0"
    icone = "📋"
    autenticacao = ["token"]
    permissoes = ["Ler as tarefas atribuídas a você (assignee = currentUser())", "Ler seu nome de usuário no Jira"]
    multi_conta = False
    precisa_thread = False   # quem trabalha é o jira_bitu.Gerente, que já existia
    eventos = []
    acoes = []
    opcoes = []
    ativo_por_padrao = True  # o Jira já existia: continua ligado para quem já usava
    requisitos = ("Endereço do Jira, seu e-mail e um token de API "
                  "(https://id.atlassian.com/manage-profile/security/api-tokens).")
    limitacoes = "Uma conta só, por enquanto. O token fica no Gerenciador de Credenciais do Windows."
    documentacao = "https://developer.atlassian.com/cloud/jira/platform/rest/v3/"

    def __init__(s):
        super().__init__()
        s._cache = (0.0, False)

    def configurado(s, cfg):
        t, ok = s._cache
        if time.monotonic() - t < 10:
            return ok
        try:
            import jira_bitu as jb
            j = (cfg._carregar() or {}).get("jira") or {}
            ok = bool(j.get("site")) and bool(jb.ler_token())
        except Exception:
            ok = False
        s._cache = (time.monotonic(), ok)
        return ok

    def esquecer_cache(s):
        s._cache = (0.0, False)

    def botoes(s, mascote, cfg):
        b = [("Conectar ao Jira..." if not s.configurado(cfg) else "Configurar conexão...", mascote.abrir_config_jira)]
        if s.configurado(cfg):
            b.append(("Ver minhas tarefas...", mascote.abrir_quadro_jira))
        return b


PLUGINS = [Jira]
