"""Seleção de palavras em português por tema.

Fluxo: lista temática curada (palavras reais, no singular) -> validação na API gratuita
Dicionário Aberto (https://api.dicionario-aberto.net) com cache local em SQLite.
Se a API estiver fora do ar, as palavras curadas são usadas diretamente (fallback offline).
No tema "geral" também são sorteadas algumas palavras da API (/random), quando disponível.
"""
import asyncio
import random
import time
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx

from . import config
from .db import Store
from .generator import conflicts, normalize

API = "https://api.dicionario-aberto.net"

_RAW: Dict[str, Tuple[str, str]] = {
    "geral": ("Conhecimentos gerais",
              "escola livro amigo família música dinheiro tempo trabalho viagem cozinha janela cadeira relógio chave "
              "jardim estrada cidade jogo festa sonho coração natureza história ciência arte cultura esporte futebol "
              "praia montanha chuva vento planeta casa carro avião bicicleta ponte telefone camisa sapato mercado "
              "hospital biblioteca professor aluno caderno lápis caneta mesa porta parede teto tapete espelho"),
    "matematica": ("Matemática",
                   "soma subtração multiplicação divisão fração decimal equação ângulo triângulo círculo quadrado "
                   "retângulo perímetro área volume raiz potência expoente número primo ímpar média mediana moda "
                   "gráfico reta plano vértice aresta diâmetro raio paralelo seno cosseno tangente função variável "
                   "incógnita porcentagem proporção razão algarismo dezena centena milhar fatorial geometria álgebra "
                   "aritmética"),
    "animais": ("Animais",
                "cachorro gato cavalo elefante girafa leão tigre zebra macaco golfinho baleia tubarão águia coruja "
                "papagaio pinguim tartaruga jacaré cobra sapo borboleta formiga abelha aranha coelho esquilo raposa "
                "lobo urso hipopótamo rinoceronte camelo canguru panda onça tatu preguiça capivara tucano arara "
                "gavião ovelha porco galinha pato"),
    "geografia": ("Geografia",
                  "continente oceano país capital cidade estado montanha planalto planície deserto floresta lago mar "
                  "ilha península arquipélago litoral clima relevo latitude longitude equador trópico meridiano "
                  "bússola mapa fronteira vulcão cordilheira cachoeira nascente bacia cerrado pantanal caatinga "
                  "pampa população território"),
    "tecnologia": ("Tecnologia",
                   "computador teclado mouse monitor internet software hardware programa algoritmo código dados rede "
                   "servidor navegador aplicativo celular tela bateria processador memória arquivo pasta senha "
                   "antivírus nuvem robô sensor satélite impressora câmera telefone download backup pixel byte "
                   "linguagem sistema"),
    "alimentos": ("Frutas e alimentos",
                  "abacaxi banana laranja maçã uva melancia morango limão manga mamão pêra caju goiaba acerola "
                  "abacate coco tomate cenoura batata cebola alho feijão arroz macarrão pão queijo leite farinha "
                  "açúcar chocolate sorvete bolo mandioca tapioca"),
    "corpo": ("Corpo humano",
              "cabeça braço perna dedo joelho cotovelo ombro pescoço coração pulmão fígado estômago cérebro osso "
              "músculo pele olho nariz boca orelha dente língua sangue cabelo unha tornozelo costela coluna"),
}
THEMES: Dict[str, Dict] = {k: {"label": v[0], "words": v[1].split()} for k, v in _RAW.items()}

_down_until = 0.0  # circuit breaker: após falha de rede, não tenta a API por 60 s


def _api_available() -> bool:
    return config.dictionary_api_enabled() and time.time() >= _down_until


def _trip():
    global _down_until
    _down_until = time.time() + 60


async def validate_word(word: str, store: Store, client: httpx.AsyncClient) -> Optional[bool]:
    """True/False se a API soube responder; None se indisponível (desconhecido)."""
    key = word.lower()
    cached = store.cache_get(key)
    if cached is not None:
        return cached
    if not _api_available():
        return None
    try:
        r = await client.get(f"{API}/word/{quote(key)}")
        if r.status_code == 200:
            data = r.json()
            valid = isinstance(data, list) and len(data) > 0
            store.cache_set(key, valid)
            return valid
        return None
    except Exception:
        _trip()
        return None


async def fetch_random(client: httpx.AsyncClient, n: int) -> List[str]:
    if not _api_available():
        return []
    out: List[str] = []
    try:
        for _ in range(n):
            r = await client.get(f"{API}/random")
            if r.status_code != 200:
                break
            data = r.json()
            w = data.get("word") if isinstance(data, dict) else None
            if isinstance(w, str):
                out.append(w.lower())
    except Exception:
        _trip()
    return out


async def pick_words(theme: str, count: int, max_len: int, store: Store, rng: random.Random,
                     min_len: int = 4) -> Tuple[List[str], str]:
    """Retorna (palavras normalizadas em A-Z, origem). Origem: 'api', 'cache' ou 'offline'."""
    spec = THEMES.get(theme) or THEMES["geral"]
    pool = list(spec["words"])
    rng.shuffle(pool)
    used_api = False
    async with httpx.AsyncClient(timeout=3.5) as client:
        if theme == "geral":
            extra = await fetch_random(client, max(2, count // 4))
            used_api = bool(extra)
            pool = [w for w in extra if len(w) >= 5] + pool
        cands, seen = [], set()
        for w in pool:
            n = normalize(w)
            if min_len <= len(n) <= max_len and n not in seen:
                seen.add(n)
                cands.append((w, n))
        chosen: List[str] = []
        statuses: List[Optional[bool]] = []
        i = 0
        while len(chosen) < count and i < len(cands):
            batch = cands[i:i + (count - len(chosen)) + 3]
            i += len(batch)
            res = await asyncio.gather(*(validate_word(w, store, client) for w, _ in batch))
            for (w, n), ok in zip(batch, res):
                if ok is False or len(chosen) >= count or conflicts(n, chosen):
                    continue
                chosen.append(n)
                statuses.append(ok)
    if any(s is True for s in statuses) or used_api:
        source = "api"
    else:
        source = "offline"
    return chosen, source
