# Data Contracts (v1.2)

> **v1.2 (2026-11-28, Integrator):** `NormToken.start/end: int | None = None` added (original-text offsets, set by the pipeline after normalisation; accepted change request 20261128-1200-WP-E7-normtoken-offsets). Backward compatible.

> **v1.1 (2026-11-28, Integrator):** `UnderstandResult.token_spans: tuple[tuple[int,int], ...] = ()` added (original-text offsets per token, needed by the API `span` field); `ReviewQueue.dismiss()/set_status()` and `insights.load_records(path)` added; `Pack.laughter_patterns` (optional) and WP-00 definitions of `RuntimePaths`, `NumberRules`, `ModelBundle` documented in `farhang/types.py`. All additions are backward compatible.

> **The most important document for parallel work.** Every stage WP implements exactly these types and signatures. WP-00 transcribes this file into `farhang/types.py` (and the stub modules) **before** any stage WP starts. Changes need a change request to the Integrator and bump `CONTRACT_VERSION`.

Conventions:
- Python 3.11, `from __future__ import annotations`.
- All contract types are **pydantic v2** models with `model_config = ConfigDict(frozen=True, extra="forbid")`, unless noted.
- Offsets are character offsets into the **original** request text, half-open `[start, end)`.
- Probabilities and scores are `float` in `[0, 1]`.
- Ids: concept ids `UPPER_SNAKE`; intent ids `lower_snake`; entity ids `<type>:<slug>` (`wallet:easypaisa`); cluster ids `<LID>:<canonical>` (`UR:nahi`); pack ids `<lang>-<script>-<lang>` (`ur-roman-en`).

---

## 1. Enumerations

```python
CONTRACT_VERSION = "1.2"

Lid       = Literal["UR", "EN", "OTH"]
GoldLid   = Literal["UR", "EN", "OTH", "IGN"]           # benchmark only
PiiType   = Literal["CNIC", "PHONE", "IBAN", "CARD", "EMAIL"]
TokenKind = Literal["word", "number", "amount", "url", "hashtag", "mention",
                    "laughter", "emoji", "placeholder", "punct", "arabic_script"]
LidSource = Literal["rule", "override", "crf", "encoder"]
NormMethod = Literal["lookup", "inference", "slang", "lower", "passthrough", "unknown_variant"]
EdgeSource = Literal["seed", "cluster", "human"]
Urgency   = Literal["CRITICAL", "HIGH", "NORMAL"]
Route     = Literal["HANDLE", "LLM", "HUMAN_PRIORITY"]
RouteReason = Literal["critical", "confident_template", "low_confidence",
                      "no_template", "out_of_scope"]
EntityType = Literal["bank", "wallet", "telco", "card_brand", "product", "place",
                     "amount", "date"]
```

## 2. Stage types

```python
class Prepared(BaseModel):          # stage 0
    original: str                   # raw request text (in memory only; never serialised to logs)
    text: str                       # NFC-normalised
    offset_map: tuple[int, ...]     # index in `text` -> index in `original`; len == len(text)+1

class MaskedSpan(BaseModel):        # stage 1 (public part)
    placeholder: str                # "<CNIC_1>"
    type: PiiType
    start: int                      # in original
    end: int

class PrivacyResult(BaseModel):     # stage 1
    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)
    masked_text: str
    spans: tuple[MaskedSpan, ...]
    offset_map: tuple[int, ...]     # index in masked_text -> index in original
    vault: Mapping[str, str] = Field(default_factory=dict, repr=False, exclude=True)
    # vault MUST be excluded from repr, model_dump, model_dump_json. Tested.

class Token(BaseModel):             # tokenizer
    idx: int                        # 0-based position
    text: str                       # exact substring of masked_text
    start: int                      # in original
    end: int
    kind: TokenKind

class LidTag(BaseModel):            # stage 2
    idx: int
    lid: Lid
    p: float
    source: LidSource
    rule: str | None = None         # e.g. "amount", "url", "placeholder", "laughter"

class NormToken(BaseModel):         # stage 3
    idx: int
    text: str                       # surface as tokenized
    lid: Lid
    norm: str                       # normalised form (== text for passthrough)
    cluster: str | None = None      # only for UR tokens resolved to a cluster
    score: float = 1.0
    method: NormMethod

class EntityMatch(BaseModel):       # stage 4
    id: str | None                  # "wallet:easypaisa"; None for amount/date
    type: EntityType
    surface: str
    token_idxs: tuple[int, ...]
    span: tuple[int, int]           # in original
    value: float | str | None = None   # 5000.0 for amounts; ISO date for dates
    currency: str | None = None     # "PKR" default for amounts (BR-07)
    method: Literal["exact", "fuzzy", "rule"]
    score: float

class ConceptHit(BaseModel):        # stage 5
    concept: str                    # "DEBITED"
    phrase: str                     # canonical phrase or word that expressed it
    token_idxs: tuple[int, ...]
    weight: float
    source: EdgeSource

class IntentFeatures(BaseModel):    # stage 6 input (built by pipeline)
    normalised_text: str            # masked, normalised
    concepts: tuple[ConceptHit, ...]
    entities: tuple[EntityMatch, ...]
    lid_mix: dict[Lid, float]       # share of tokens per label
    pack: str

class IntentScore(BaseModel):
    intent: str
    confidence: float               # calibrated, combined

class IntentResult(BaseModel):      # stage 6
    top: IntentScore
    alternatives: tuple[IntentScore, ...]   # next 2 (top-3 total), descending
    clf_scores: dict[str, float]    # calibrated classifier probs
    rule_scores: dict[str, float]   # concept-signature scores
    urgency: Urgency
    urgency_reasons: tuple[str, ...]        # e.g. ("concept:FRAUD_SIGNAL",) or ("intent_default",)
    signature_matches: tuple[tuple[str, str, float], ...]  # (concept_set, intent, weight)

class LLMPayload(BaseModel):        # stage 7
    text: str                       # masked normalised text, possibly truncated
    truncated: bool = False
    intents: tuple[tuple[str, float], ...]  # top-3
    entities: tuple[EntityMatch, ...]
    concepts: tuple[str, ...]
    pack: str                       # "ur-roman-en@1.0"
    instructions_ref: str

class RouteDecision(BaseModel):     # stage 7
    route: Route
    reason: RouteReason
    action: str | None = None       # filled template when HANDLE
    llm_payload: LLMPayload | None = None
    # invariants: HANDLE => action not None and llm_payload None
    #             LLM => llm_payload not None and action None
    #             HUMAN_PRIORITY => both None

class StageTimings(BaseModel):
    ingest: float; privacy: float; tokenize: float; lid: float; normalise: float
    entities: float; concepts: float; intent: float; route: float; total: float

class ExplanationStep(BaseModel):
    frm: str                        # surface / canonical / concept set
    to: str                         # canonical / concept / intent
    kind: Literal["VARIANT_OF", "EXPRESSES", "SIGNALS", "ALIAS_OF", "RULE"]
    weight: float

class UnderstandResult(BaseModel):  # pipeline output (API maps it 1:1 to the response)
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
```

## 3. Stage function signatures

Every stage is a module-level pure function. `pack: Pack` and `cfg: AppConfig` are read-only objects loaded at startup.

```python
# farhang/ingest.py
def prepare(text: str) -> Prepared

# farhang/privacy.py
PRIVACY_VERSION: str
def mask(prepared: Prepared) -> PrivacyResult

# farhang/tokenizer.py
TOKENIZER_VERSION: str
def tokenize(masked_text: str, offset_map: Sequence[int]) -> list[Token]
def tokenize_plain(text: str) -> list[str]     # convenience for data tools: strings only, identity offsets

# farhang/lid/__init__.py
def tag(tokens: Sequence[Token], pack: Pack) -> list[LidTag]
# farhang/lid/rules.py
def rule_tag(token: Token, pack: Pack) -> LidTag | None   # None => send to tagger

# farhang/normalise/__init__.py
def normalise(tokens: Sequence[Token], tags: Sequence[LidTag], pack: Pack) -> list[NormToken]
# farhang/normalise/phonetic.py
def phonetic_key(surface: str, rules: PhoneticRules) -> str
# farhang/normalise/variants.py
def score_pair(a: str, b: str, pack: Pack) -> float
def candidates(surface: str, pack: Pack, k: int = 5) -> list[tuple[str, float]]  # (cluster_id, score)

# farhang/entities.py
def resolve(tokens: Sequence[NormToken], pack: Pack, now: datetime) -> list[EntityMatch]

# farhang/concepts.py
def extract(tokens: Sequence[NormToken], pack: Pack, cfg: AppConfig) -> list[ConceptHit]

# farhang/intent/__init__.py
def predict(features: IntentFeatures, cfg: AppConfig, models: ModelBundle) -> IntentResult
# farhang/intent/rules.py
def rule_scores(concepts: Sequence[ConceptHit], cfg: AppConfig) -> dict[str, float]
def urgency(top_intent: str, concepts: Sequence[ConceptHit], cfg: AppConfig) -> tuple[Urgency, tuple[str, ...]]
# farhang/intent/classifier.py
class IntentClassifier(Protocol):
    def predict_logits(self, features: IntentFeatures) -> dict[str, float]: ...
# farhang/intent/calibrate.py
def apply_temperature(logits: Mapping[str, float], t: float) -> dict[str, float]
def fit_temperature(logits: Sequence[Mapping[str, float]], gold: Sequence[str]) -> float

# farhang/router.py
def route(result: IntentResult, normalised_text: str, entities: Sequence[EntityMatch],
          concepts: Sequence[ConceptHit], pack_version: str, cfg: AppConfig) -> RouteDecision

# farhang/pipeline.py  (Integrator)
class Pipeline:
    def __init__(self, cfg: AppConfig, packs: Mapping[str, Pack], models: ModelBundle,
                 sink: ResultSink | None = None): ...
    def understand(self, text: str, pack: str, *, region: str | None = None,
                   explain: bool = False, now: datetime | None = None) -> UnderstandResult
```

## 4. Pack, graph and config interfaces

```python
# farhang/packs.py
class PhoneticRules(BaseModel):
    max_repeat: int = 2
    substitutions: tuple[tuple[str, str], ...]     # ordered
    keep_first_letter: bool = True

class Pack(BaseModel):              # frozen metadata + handle to graph
    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)
    id: str; version: str; languages: tuple[str, ...]; scripts: tuple[str, ...]
    phonetic: PhoneticRules
    thresholds: dict[str, float]    # edge_threshold, split_threshold, attach_threshold, fuzzy_entity
    weights: tuple[float, float, float, float]     # w1..w4
    slang_map: dict[str, str]
    homographs: frozenset[str]
    lid_model_path: str
    graph: GraphStore
    gazetteer: Mapping[str, tuple[str, EntityType]]   # normalised surface -> (entity id, type)
    numbers: NumberRules
    tuned: bool
    intent_labels: int              # number of intent training labels in this language (0 for zero-label)

def load_pack(path: Path, cfg: AppConfig) -> Pack        # raises PackError("file:line: field: problem")
def load_all(root: Path, cfg: AppConfig) -> dict[str, Pack]
def validate(path: Path, cfg: AppConfig) -> list[str]    # all errors, empty == valid

# farhang/graph/store.py
class GraphStore(Protocol):
    def canonical_of(self, surface: str) -> tuple[str, float, EdgeSource] | None   # (cluster_id, weight, source)
    def surfaces_of(self, cluster_id: str) -> list[tuple[str, int, EdgeSource]]
    def concepts_of(self, canonical_or_phrase: str) -> list[tuple[str, float, EdgeSource]]
    def phrases(self) -> Sequence[tuple[tuple[str, ...], str]]   # (token tuple, phrase), longest first
    def clusters_by_key(self, key: str) -> list[str]
    def lid_override(self, surface: str) -> Lid | None
    def add_edge(self, edge: OverlayEdge) -> None        # in-memory only; caller persists first
    def stats(self) -> dict[str, int]

class OverlayEdge(BaseModel):
    ts: datetime; pack: str
    edge: Literal["VARIANT_OF", "EXPRESSES", "LID_OVERRIDE"]
    frm: str; to: str
    source: Literal["human"] = "human"
    reviewer: str; message_id: str | None = None

# farhang/graph/queries.py
def explain_surface(store: GraphStore, surface: str, cfg: AppConfig, pack: Pack) -> dict  # UC-07 JSON
def path_for(result: UnderstandResult, cfg: AppConfig) -> list[ExplanationStep]

# farhang/config.py
class IntentDef(BaseModel):
    id: str; default_urgency: Urgency; action_template: str   # "" => never HANDLE
    signature_required: tuple[frozenset[str], ...]  # alternatives; each a required concept set
    signature_optional: frozenset[str] = frozenset()

class AppConfig(BaseModel):
    concepts: dict[str, dict[str, str]]            # id -> {gloss_en, gloss_ur}
    fraud_concepts: frozenset[str]
    fraud_pairs: tuple[frozenset[str], ...]
    high_concepts: frozenset[str]
    intents: dict[str, IntentDef]
    combine_alpha: float
    tau: float
    target_precision: float
    max_payload_chars: int
    llm_system_prompt_id: str
    paths: RuntimePaths                            # state/, models/, packs/, results/

def load_config(root: Path) -> AppConfig
```

## 5. Learning and insights interfaces

```python
# farhang/learning.py
class ReviewItem(BaseModel):
    message_id: str; pack: str; masked_text: str; normalised_text: str
    flagged_tokens: tuple[NormToken, ...]; top3: tuple[IntentScore, ...]
    status: Literal["open", "resolved", "dismissed"]; created_at: datetime

class Correction(BaseModel):
    surface: str; canonical: str
    create_canonical: bool = False
    confirm_homograph: bool = False
    lid: Lid | None = None          # set => LID_OVERRIDE instead of VARIANT_OF

class Feedback(BaseModel):
    message_id: str; reviewer: str
    correct_intent: str | None = None
    corrections: tuple[Correction, ...] = ()

class ReviewQueue:                   # in-memory, capped 1000, thread-safe
    def offer(self, result: UnderstandResult) -> bool
    def list(self, pack: str, status: str = "open") -> list[ReviewItem]
    def get(self, message_id: str) -> ReviewItem | None

def apply_feedback(fb: Feedback, queue: ReviewQueue, packs: Mapping[str, Pack],
                   cfg: AppConfig) -> list[OverlayEdge]   # persists then applies; raises on homograph w/o confirm

# farhang/insights.py
class ResultRecord(BaseModel):       # NO text fields by contract
    message_id: str; ts: datetime; pack: str; region: str | None
    intent: str; confidence: float; urgency: Urgency; route: Route
    concepts: tuple[str, ...]; unknown_surfaces: int
    source: Literal["live", "replay"] = "live"

class ResultSink(Protocol):
    def write(self, result: UnderstandResult, region: str | None) -> None

def aggregate(records: Iterable[ResultRecord], frm: datetime, to: datetime,
              region: str | None) -> dict
```

## 6. Invariants every implementer must preserve

| # | Invariant | Checked by |
|---|---|---|
| I-1 | `len(tags) == len(tokens)` and `tags[i].idx == tokens[i].idx` | pipeline assertion + `tests/pipeline/test_invariants.py` |
| I-2 | `NormToken.cluster is not None` ⇒ `lid == "UR"` | same |
| I-3 | `lid != "UR"` ⇒ `method ∈ {lower, slang, passthrough}` | same |
| I-4 | Placeholder tokens: `kind == "placeholder"`, `lid == "OTH"`, `source == "rule"` | same |
| I-5 | `RouteDecision` route/action/payload invariants (see type) | `tests/router/` |
| I-6 | `urgency == "CRITICAL"` ⇒ `route == "HUMAN_PRIORITY"` | `tests/router/` + property test |
| I-7 | No contract object except `Prepared.original` and `PrivacyResult.vault` holds raw PII; neither is ever serialised | `tests/privacy/test_no_leak.py` |
| I-8 | `IntentResult.top.confidence ≥ alternatives[i].confidence` | `tests/intent/` |
| I-9 | All `concept` ids appear in `cfg.concepts`; all intent ids in `cfg.intents` | pack validator + `tests/concepts/` |
| I-10 | Token `text` equals `masked_text[...]` at its masked position (via tokenizer) | `tests/tokenizer/` |
