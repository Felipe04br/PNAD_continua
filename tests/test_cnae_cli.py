import argparse

import pytest

from pnad_continua.cli import main
from pnad_continua.cnae import CNAE_MACRO, CNAE_MICRO
from pnad_continua.extracao import codigo_uf


def test_tabelas_preservam_zeros_a_esquerda():
    assert CNAE_MACRO["01"].startswith("AGRICULTURA")
    assert CNAE_MICRO["01101"] == "Cultivo de arroz"


def test_cli(capsys):
    assert main([]) == 0
    assert "extrair" in capsys.readouterr().out
    assert main(["inexistente"]) == 2


def test_uf_aceita_sigla_ou_codigo():
    assert [codigo_uf(v) for v in ("BA", "sp", "29")] == ["29", "35", "29"]
    assert codigo_uf("br") == "BR"
    with pytest.raises(argparse.ArgumentTypeError):
        codigo_uf("XX")
