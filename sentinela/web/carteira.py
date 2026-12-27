"""Cadastro da carteira pela tela local (Fase 7): a única parte da interface que grava.

A regra do custo médio e a validação são as do `DatabaseManager`, as mesmas do `app.py`. Aqui ficam
a leitura do que foi digitado, em português, e a chave que impede o mesmo formulário de valer duas
vezes. Só a tabela `carteira_real` muda.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs

from sentinela.api import leitura
from sentinela.domain import ticker as ticker_b3

# Com ponto de milhar, o primeiro grupo não começa por zero: `0.500` não é 500.
INTEIRO = re.compile(r"\d{1,9}|[1-9]\d{0,2}(\.\d{3}){1,2}")
COM_VIRGULA = re.compile(r"(\d{1,9}|[1-9]\d{0,2}(\.\d{3}){1,2}),\d{1,4}")
SEM_VIRGULA = re.compile(r"\d{1,9}(\.\d{1,2})?")
LIMITE_DO_PEDIDO = 4096


class EntradaInvalida(ValueError):
    """O que foi digitado não serve; a mensagem vai para a tela."""


class NaoGravado(RuntimeError):
    """O banco recusou a gravação."""


def campos(corpo: bytes) -> dict[str, str]:
    """Os campos de um formulário comum; repetido vale o primeiro."""
    try:
        lidos = parse_qs(corpo.decode("utf-8"), max_num_fields=10)
    except ValueError as erro:
        raise EntradaInvalida("formulário ilegível") from erro
    return {nome: valores[0].strip() for nome, valores in lidos.items()}


def quantidade(texto: str) -> int:
    if not INTEIRO.fullmatch(texto) or not (n := int(texto.replace(".", ""))):
        raise EntradaInvalida("a quantidade deve ser um número inteiro maior que zero")
    return n


def preco(texto: str) -> float:
    """`32,50`, `1.234,56` ou `32.50`; `1.234` é ambíguo e recusado."""
    texto = texto.removeprefix("R$").strip()
    if COM_VIRGULA.fullmatch(texto):
        valor = float(texto.replace(".", "").replace(",", "."))
    elif SEM_VIRGULA.fullmatch(texto):
        valor = float(texto)
    else:
        raise EntradaInvalida("o preço deve ser um valor em reais, como 32,50")
    if valor <= 0:
        raise EntradaInvalida("o preço deve ser maior que zero")
    return valor


class Cadastro:
    """Grava no banco dado, um pedido por vez, cada formulário uma vez só."""

    def __init__(self, banco: Path):
        self._banco = banco
        self._trava = Lock()
        self._usadas: set[str] = set()

    @staticmethod
    def nova_chave() -> str:
        return secrets.token_urlsafe(16)

    def _gerente(self):
        from database import DatabaseManager

        # O `DatabaseManager` criaria um banco vazio: sem o arquivo, a leitura já acusa.
        with leitura.abrir(self._banco):
            pass
        return DatabaseManager(db_path=str(self._banco))

    def _conferir(self, chave: str) -> None:
        if not chave:
            raise EntradaInvalida("formulário incompleto; abra a página de novo")
        if chave in self._usadas:
            raise EntradaInvalida(
                "este formulário já tinha sido registrado; confira a posição na tabela"
            )

    def registrar(self, ticker: str, qtd: str, valor: str, chave: str) -> str:
        """Soma uma entrada à posição e devolve o ticker; chave repetida não soma de novo."""
        codigo = ticker_b3.normalizar(ticker)
        if codigo is None:
            raise EntradaInvalida("o ticker deve ter o formato da B3, como PETR4")
        n, p = quantidade(qtd), preco(valor)
        with self._trava:
            self._conferir(chave)
            if not self._gerente().adicionar_posicao(codigo, n, p):
                raise NaoGravado("a entrada não foi gravada: o banco recusou")
            self._usadas.add(chave)
        return codigo

    def reduzir(self, ticker: str, qtd: str, chave: str) -> bool:
        """Tira parte da posição, sem mudar o preço médio; `True` se ela zerou e saiu da carteira.

        Mais do que a posição tem é recusado: o `DatabaseManager` apagaria a linha em silêncio.
        """
        n = quantidade(qtd)
        with self._trava:
            self._conferir(chave)
            gerente = self._gerente()
            posicao = next(
                (p for p in gerente.listar_carteira() if p["ticker"] == ticker), None
            )
            if posicao is None:
                raise EntradaInvalida(f"{ticker} não está na carteira")
            if n > posicao["quantidade"]:
                raise EntradaInvalida(
                    f"a posição tem {posicao['quantidade']}; não dá para tirar {n}"
                )
            # Na redução o preço não entra na conta, mas a validação exige um positivo.
            if not gerente.adicionar_posicao(ticker, -n, 1.0):
                raise NaoGravado("a saída não foi gravada: o banco recusou")
            self._usadas.add(chave)
        return n == posicao["quantidade"]

    def remover(self, ticker: str, confirmo: str) -> None:
        """Apaga a posição inteira; sem a confirmação marcada, recusa: não há como desfazer."""
        if confirmo != "sim":
            raise EntradaInvalida("marque a confirmação para apagar a posição inteira")
        with self._trava:
            gerente = self._gerente()
            if ticker not in {p["ticker"] for p in gerente.listar_carteira()}:
                raise EntradaInvalida(f"{ticker} não está na carteira")
            if not gerente.remover_posicao(ticker):
                raise NaoGravado("a posição não foi removida: o banco recusou")
