from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictFloat, StrictInt, StrictStr


class Colecao(BaseModel):
    model_config = ConfigDict(extra="allow")

    group_id: StrictInt
    nome: StrictStr
    sigla: StrictStr
    data_lancamento: date
    responsavel: StrictStr


class Produto(BaseModel):
    model_config = ConfigDict(extra="allow")

    product_id: StrictInt
    group_id: StrictInt
    nome: StrictStr
    tipo_produto: Literal["carta", "selado"]
    raridade: StrictStr | None = None
    numero: StrictStr | None = None
    image_url: StrictStr
    url: StrictStr


class PrecoDiario(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: date
    product_id: StrictInt
    group_id: StrictInt
    acabamento: StrictStr
    market_price: StrictFloat | None = None
    low_price: StrictFloat | None = None
    mid_price: StrictFloat | None = None
    high_price: StrictFloat | None = None
    moeda: StrictStr
    fonte: StrictStr
    chave_raw: StrictStr


class CambioDiario(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: date
    cotacao_compra: StrictFloat
    cotacao_venda: StrictFloat
    data_hora_cotacao: datetime
    boletim: Literal["Fechamento"]
    chave_raw: StrictStr


class CdiDiario(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: date
    taxa_dia: StrictFloat
    chave_raw: StrictStr
