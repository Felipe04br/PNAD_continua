from pnad_continua.cli import main
from pnad_continua.cnae import CNAE_MACRO, CNAE_MICRO


def test_tabelas_preservam_zeros_a_esquerda():
    assert CNAE_MACRO["01"].startswith("AGRICULTURA")
    assert CNAE_MICRO["01101"] == "Cultivo de arroz"


def test_cli(capsys):
    assert main([]) == 0
    assert "extrair" in capsys.readouterr().out
    assert main(["inexistente"]) == 2
