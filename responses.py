"""Contrat de sortie et comptage des appels Responses, sans journaliser les messages."""

import json
import re
import time
from typing import Literal, Optional, Union

import openai
from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    field_validator,
    model_validator,
)

MODEL = "gpt-6-luna"
MAX_OUTPUT = 2048
MAX_STEPS = 7
MAX_REPAIRS = 1  # budget par question, partagé entre les étapes
Nutrient = Literal["sucres", "fibres", "proteines", "sel", "calories", "graisses"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    @field_validator("*")
    @classmethod
    def nonempty(cls, v):
        if isinstance(v, str) and not v.strip():
            raise ValueError("Texte vide")
        return v


class Answer(Contract):
    answer: str
    status: Literal["answer", "unknown", "clarify"]
    citations: list[str]

    @field_validator("citations")
    @classmethod
    def identifiers(cls, ids):
        if any(not re.fullmatch(r"[GP][0-9]+", i) for i in ids):
            raise ValueError("Identifiant invalide")
        return ids


class SearchArgs(Contract):
    query: str


class ProductArgs(Contract):
    id: str


class PortionArgs(ProductArgs):
    grams: float

    @field_validator("grams")
    @classmethod
    def amount(cls, grams):
        if not 0 < grams <= 2000:
            raise ValueError("Portion invalide")
        return grams


class CompareArgs(Contract):
    ids: list[str]
    nutrient: Nutrient

    @field_validator("ids")
    @classmethod
    def products(cls, ids):
        if len(set(ids)) < 2 or any(not x.strip() for x in ids):
            raise ValueError("Deux produits distincts sont nécessaires")
        return ids


class FilterArgs(Contract):
    categorie: Optional[str] = None
    max_sucres: Optional[float] = None
    min_fibres: Optional[float] = None
    min_proteines: Optional[float] = None
    term: Optional[str] = None
    limit: Optional[int] = None
    sort: Optional[
        Literal[
            "sucres",
            "fibres",
            "proteines",
            "sel",
            "calories",
            "graisses",
            "glucides",
            "satures",
        ]
    ] = None

    @field_validator("term", mode="before")
    @classmethod
    def empty_term(cls, v):
        return None if v == "" else v

    @model_validator(mode="after")
    def bounds(self):
        if self.limit is not None and not 1 <= self.limit <= 100:
            raise ValueError("Limite invalide")
        if any(
            v is not None and not 0 <= v <= 100
            for v in (self.max_sucres, self.min_fibres, self.min_proteines)
        ):
            raise ValueError("Critère invalide")
        return self


class Search(Contract):
    tool: Literal["search"]
    args: SearchArgs


class Compare(Contract):
    tool: Literal["compare"]
    args: CompareArgs


class Portion(Contract):
    tool: Literal["portion"]
    args: PortionArgs


class Alternatives(Contract):
    tool: Literal["alternatives"]
    args: ProductArgs


class Filter(Contract):
    tool: Literal["filter"]
    args: FilterArgs


class Decision(Contract):
    result: Union[Answer, Search, Compare, Portion, Alternatives, Filter]


def response_format(agent):
    # La racine doit être un objet. L'union des décisions est donc imbriquée.
    schema = (Decision if agent else Answer).model_json_schema()
    for obj in [schema, *schema.get("$defs", {}).values()]:
        obj["required"] = list(obj["properties"])
        for prop in obj["properties"].values():
            prop.pop("default", None)
            if "const" in prop:
                prop["enum"] = [prop.pop("const")]
    return {
        "type": "json_schema",
        "name": "decision" if agent else "answer",
        "strict": True,
        "schema": schema,
    }


class TechnicalError(RuntimeError):
    def __init__(self, kind, stats=None):
        super().__init__(kind)
        self.kind = kind
        self.stats = stats or {}


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Clé JSON dupliquée")
    return obj


def invalid_number(_):
    raise ValueError("Nombre non JSON")


def parse_output(raw, agent=False, structured=False):
    """Accepte uniquement le message entier, éventuellement entouré d'une seule clôture Markdown."""
    if not isinstance(raw, str):
        raise TechnicalError("parsing")
    raw = raw.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.I | re.S)
    try:
        data = json.loads(
            fence.group(1) if fence else raw,
            object_pairs_hook=unique_object,
            parse_constant=invalid_number,
        )
        # Rejeter aussi les substituts Unicode isolés, impossibles à écrire en UTF-8.
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise TechnicalError("parsing") from None
    try:
        if agent:
            result = Decision.model_validate(
                data if structured else {"result": data}
            ).result
        else:
            result = Answer.model_validate(data)
        return result.model_dump(exclude_none=True)
    except ValidationError:
        raise TechnicalError("schema") from None


def api_error(exc):
    if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return "authentication" if exc.status_code == 401 else "permission"
    if isinstance(exc, openai.APIConnectionError):
        return "network"
    code = getattr(exc, "code", None)
    if code in (
        "insufficient_quota",
        "billing_hard_limit_reached",
        "billing_not_active",
        "quota_exceeded",
    ):
        return "quota"
    if isinstance(exc, openai.RateLimitError):
        return "rate_limit"
    if isinstance(exc, openai.BadRequestError):
        msg = str(exc).lower()
        if (
            ("json_schema" in msg or "structured outputs" in msg)
            and any(
                s in msg
                for s in (
                    "not supported",
                    "does not support",
                    "unsupported response format",
                )
            )
            and "invalid schema" not in msg
        ):
            return "unsupported_format"
        return "bad_request"
    if isinstance(exc, openai.InternalServerError):
        return "server"
    return "api"


def record_usage(event, usage):
    if usage is None:
        return
    details = getattr(usage, "input_tokens_details", None)
    event.update(
        tokens=usage.total_tokens,
        input_tokens=getattr(usage, "input_tokens", None),
        output_tokens=getattr(usage, "output_tokens", None),
        cached_tokens=getattr(details, "cached_tokens", None),
        cache_write_tokens=getattr(details, "cache_write_tokens", None),
    )


def estimate_usd(event):
    """Tarif standard public en USD. Le relevé du compte fait foi."""
    inp, out = event.get("input_tokens"), event.get("output_tokens")
    if inp is None or out is None:
        return None
    cached = event.get("cached_tokens") or 0
    writes = event.get("cache_write_tokens") or 0
    if cached + writes > inp:
        return None
    cost_in = (inp - cached - writes) * 0.10 + cached * 0.01 + writes * 0.125
    return (
        cost_in * (2 if inp > 272000 else 1) + out * (0.75 if inp > 272000 else 0.50)
    ) / 1e6


class Calls:
    def __init__(self, client, mode):
        self.client = client
        self.mode = mode
        self.events = []
        self.repairs = 0

    def stats(self):
        costs = [estimate_usd(x) for x in self.events]
        return dict(
            tokens=sum(x.get("tokens") or 0 for x in self.events),
            usage_complete=all(x.get("tokens") is not None for x in self.events),
            estimated_usd=round(sum(costs), 10) if None not in costs else None,
            attempts=self.events,
        )

    def call(self, messages, agent, step):
        prompt = list(messages)
        while True:
            strict = self.mode != "json"
            fmt = response_format(agent) if strict else {"type": "json_object"}
            event = {"step": step, "format": fmt["type"]}
            self.events.append(event)
            start = time.perf_counter()
            try:
                request = list(prompt)
                if strict and agent:
                    request.append(
                        {
                            "role": "user",
                            "content": "Place l'unique réponse finale ou appel d'outil dans le champ JSON result. Utilise null pour les filtres inutilisés.",
                        }
                    )
                response = self.client.responses.create(
                    model=MODEL,
                    input=request,
                    text={"format": fmt},
                    max_output_tokens=MAX_OUTPUT,
                    store=False,
                )
                record_usage(event, response.usage)
                if response.status != "completed":
                    raise TechnicalError("incomplete")
                if any(
                    getattr(part, "type", None) == "refusal"
                    for item in getattr(response, "output", [])
                    for part in getattr(item, "content", None) or []
                ):
                    raise TechnicalError("refusal")
                result = parse_output(response.output_text, agent, strict)
                event["outcome"] = "ok"
                return result
            except openai.OpenAIError as exc:
                event["outcome"] = kind = api_error(exc)
                if (
                    kind == "unsupported_format"
                    and self.mode == "auto"
                    and len(self.events) == 1
                ):
                    self.mode = "json"
                    continue
                raise TechnicalError(kind) from None
            except TechnicalError as exc:
                event["outcome"] = exc.kind
                if exc.kind not in ("parsing", "schema") or self.repairs >= MAX_REPAIRS:
                    raise
                self.repairs += 1
                prompt.append(
                    {
                        "role": "user",
                        "content": "Réémets exactement un objet JSON valide conforme au contrat, sans Markdown, texte additionnel ni deuxième objet. Les citations sont des identifiants sans crochets.",
                    }
                )
            finally:
                event["latency"] = time.perf_counter() - start
