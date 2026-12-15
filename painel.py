"""Compatibilidade: a antiga janela de Configurações virou a Central (pasta central/).

Quem chamava `painel.Painel(root, pet, icone, aba)` continua funcionando; as abas antigas
("geral", "comportamento", "rede", "jira", "sobre") abrem a página equivalente da Central.
"""
from central import Central as Painel  # noqa: F401
