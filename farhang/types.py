"""Versioned data contracts shared by every Farhang component.

The document leaves RuntimePaths, NumberRules and ModelBundle undefined.
RuntimePaths contains resolved repository directories. NumberRules mirrors
numbers.yaml: digit words map directly to values, multipliers include short
and long scale words, currency_markers identify PKR expressions, and
relative_days stores day offsets where "kal" is intentionally configurable
because it can mean yesterday or tomorrow by context. ModelBundle is the
startup-loaded collection of optional inference objects and metadata.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.2"

Lid = Literal["UR", "EN", "OTH"]
GoldLid = Literal["UR", "EN", "OTH", "IGN"]
PiiType = Literal["CNIC", "PHONE", "IBAN", "CARD", "EMAIL"]
TokenKind = Literal[
    "word",
    "number",
    "amount",
    "url",
    "hashtag",
    "mention",
    "laughter",
    "emoji",
    "placeholder",
    "punct",
    "arabic_script",
]
LidSource = Literal["rule", "override", "crf", "encoder"]
NormMethod = Literal[
    "lookup", "inference", "slang", "lower", "passthrough", "unknown_variant"
]
EdgeSource = Literal["seed", "cluster", "human"]
Urgency = Literal["CRITICAL", "HIGH", "NORMAL"]
Route = Literal["HANDLE", "LLM", "HUMAN_PRIORITY"]
RouteReason = Literal[
    "critical", "confident_template", "low_confidence", "no_template", "out_of_scope"
]
EntityType = Literal[
    "bank", "wallet", "telco", "card_brand", "product", "place", "amount", "date"
]


class Prepared(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    original: str
    text: str
    offset_map: tuple[int, ...]


class MaskedSpan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    placeholder: str
    type: PiiType
    start: int
    end: int


class PrivacyResult(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", arbitrary_types_allowed=True
    )
    masked_text: str
    spans: tuple[MaskedSpan, ...]
    offset_map: tuple[int, ...]
    vault: Mapping[str, str] = Field(default_factory=dict, repr=False, exclude=True)


class Token(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    idx: int
    text: str
    start: int
    end: int
    kind: TokenKind


class LidTag(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    idx: int
    lid: Lid
    p: float
    source: LidSource
    rule: str | None = None


class NormToken(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    idx: int
    text: str
    lid: Lid
    norm: str
    cluster: str | None = None
    score: float = 1.0
    method: NormMethod
    start: int | None = None  # v1.2: char offset into the original text (set by the pipeline)
    end: int | None = None


class EntityMatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str | None
    type: EntityType
    surface: str
    token_idxs: tuple[int, ...]
    span: tuple[int, int]
    value: float | str | None = None
    currency: str | None = None
    method: Literal["exact", "fuzzy", "rule"]
    score: float


class ConceptHit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    concept: str
    phrase: str
    token_idxs: tuple[int, ...]
    weight: float
    source: EdgeSource


class IntentFeatures(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    normalised_text: str
    concepts: tuple[ConceptHit, ...]
    entities: tuple[EntityMatch, ...]
    lid_mix: dict[Lid, float]
    pack: str


class IntentScore(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    intent: str
    confidence: float


class IntentResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    top: IntentScore
    alternatives: tuple[IntentScore, ...]
    clf_scores: dict[str, float]
    rule_scores: dict[str, float]
    urgency: Urgency
    urgency_reasons: tuple[str, ...]
    signature_matches: tuple[tuple[str, str, float], ...]


class LLMPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    truncated: bool = False
    intents: tuple[tuple[str, float], ...]
    entities: tuple[EntityMatch, ...]
    concepts: tuple[str, ...]
    pack: str
    instructions_ref: str


class RouteDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    route: Route
    reason: RouteReason
    action: str | None = None
    llm_payload: LLMPayload | None = None


class StageTimings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ingest: float
    privacy: float
    tokenize: float
    lid: float
    normalise: float
    entities: float
    concepts: float
    intent: float
    route: float
    total: float


class ExplanationStep(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    frm: str
    to: str
    kind: Literal["VARIANT_OF", "EXPRESSES", "SIGNALS", "ALIAS_OF", "RULE"]
    weight: float


class UnderstandResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    pack_version: str
    masked_text: str
    normalised_text: str
    spans: tuple[MaskedSpan, ...]
    tokens: tuple[NormToken, ...]
    lid_tags: tuple[LidTag, ...]
    entities: tuple[EntityMatch, ...]
    concepts: tuple[ConceptHit, ...]
    intent: IntentResult
    route: RouteDecision
    timing_ms: StageTimings
    explanation: tuple[ExplanationStep, ...] | None = None
    review_flags: tuple[Literal["low_confidence", "unknown_variant"], ...] = ()
    token_spans: tuple[tuple[int, int], ...] = ()  # v1.1: (start, end) in original text, one per token


class OverlayEdge(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ts: datetime
    pack: str
    edge: Literal["VARIANT_OF", "EXPRESSES", "LID_OVERRIDE"]
    frm: str
    to: str
    source: Literal["human"] = "human"
    reviewer: str
    message_id: str | None = None


@runtime_checkable
class GraphStore(Protocol):
    def canonical_of(self, surface: str) -> tuple[str, float, EdgeSource] | None: ...

    def surfaces_of(self, cluster_id: str) -> list[tuple[str, int, EdgeSource]]: ...

    def concepts_of(self, canonical_or_phrase: str) -> list[tuple[str, float, EdgeSource]]: ...

    def phrases(self) -> Sequence[tuple[tuple[str, ...], str]]: ...

    def clusters_by_key(self, key: str) -> list[str]: ...

    def lid_override(self, surface: str) -> Lid | None: ...

    def add_edge(self, edge: OverlayEdge) -> None: ...

    def stats(self) -> dict[str, int]: ...


class NumberRules(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    digits: dict[str, int] = Field(default_factory=dict)
    multipliers: dict[str, int] = Field(default_factory=dict)
    currency_markers: tuple[str, ...] = ()
    relative_days: dict[str, int] = Field(default_factory=dict)


class PhoneticRules(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_repeat: int = 2
    substitutions: tuple[tuple[str, str], ...]
    keep_first_letter: bool = True


class Pack(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", arbitrary_types_allowed=True
    )

    id: str
    version: str
    languages: tuple[str, ...]
    scripts: tuple[str, ...]
    phonetic: PhoneticRules
    thresholds: dict[str, float]
    weights: tuple[float, float, float, float]
    slang_map: dict[str, str]
    homographs: frozenset[str]
    lid_model_path: str
    graph: GraphStore
    gazetteer: Mapping[str, tuple[str, EntityType]]
    numbers: NumberRules
    tuned: bool
    intent_labels: int
    laughter_patterns: tuple[str, ...] = ()  # WP-00 addition: regexes from pack.yaml for LID rules


class RuntimePaths(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    root: Path
    state: Path
    models: Path
    packs: Path
    results: Path
    config: Path


class IntentDef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    default_urgency: Urgency
    action_template: str
    signature_required: tuple[frozenset[str], ...]
    signature_optional: frozenset[str] = frozenset()


class AppConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    concepts: dict[str, dict[str, str]]
    fraud_concepts: frozenset[str]
    fraud_pairs: tuple[frozenset[str], ...]
    high_concepts: frozenset[str]
    intents: dict[str, IntentDef]
    combine_alpha: float
    tau: float
    target_precision: float
    max_payload_chars: int
    llm_system_prompt_id: str
    paths: RuntimePaths


@runtime_checkable
class IntentClassifier(Protocol):
    def predict_logits(self, features: IntentFeatures) -> dict[str, float]: ...


class ModelBundle(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", arbitrary_types_allowed=True
    )

    intent_clf: IntentClassifier | None = None
    temperature: float = 1.0
    lid_taggers: Mapping[str, Any] = Field(default_factory=dict)
    meta: dict[str, str] = Field(default_factory=dict)


class ReviewItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    pack: str
    masked_text: str
    normalised_text: str
    flagged_tokens: tuple[NormToken, ...]
    top3: tuple[IntentScore, ...]
    status: Literal["open", "resolved", "dismissed"]
    created_at: datetime


class Correction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    surface: str
    canonical: str
    create_canonical: bool = False
    confirm_homograph: bool = False
    lid: Lid | None = None


class Feedback(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    reviewer: str
    correct_intent: str | None = None
    corrections: tuple[Correction, ...] = ()


class ResultRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    ts: datetime
    pack: str
    region: str | None
    intent: str
    confidence: float
    urgency: Urgency
    route: Route
    concepts: tuple[str, ...]
    unknown_surfaces: int
    source: Literal["live", "replay"] = "live"


@runtime_checkable
class ResultSink(Protocol):
    def write(self, result: UnderstandResult, region: str | None) -> None: ...
