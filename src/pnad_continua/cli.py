"""Ponto de entrada único: pnad <comando> [opções]."""
import subprocess
import sys

from pnad_continua.rotulos import RAIZ

AJUDA = """uso: pnad <comando> [opções]

comandos:
  extrair     baixa os microdados e extrai tudo e gera data/pnad.duckdb
  analise     imprime as tabelas e salva os gráficos
  relatorio   gera o relatório Excel
  dashboard   abre o dashboard no navegador

Use "pnad <comando> --help" para ver as opções."""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(AJUDA)
        return 0
    comando, resto = argv[0], argv[1:]
    if comando == "dashboard":
        app = RAIZ / "apps" / "dashboard.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app), *resto])
    # importa só o necessário para o comando escolhido
    if comando == "extrair":
        from pnad_continua.extracao import main as executar
    elif comando == "analise":
        from pnad_continua.analise import main as executar
    elif comando == "relatorio":
        from pnad_continua.relatorio import main as executar
    else:
        print(f"Comando desconhecido: {comando}\n\n{AJUDA}", file=sys.stderr)
        return 2
    from pnad_continua.banco import BancoIndisponivel

    try:
        executar(resto)
    except BancoIndisponivel as erro:
        print(erro, file=sys.stderr)
        return 1
    return 0
