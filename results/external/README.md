# External benchmarks (public, human-made datasets)

These complement the frozen in-domain benchmark (`benchmark/v1`, human-written Urdish banking
messages). They test whether Farhang generalises beyond its own data. The raw datasets are **not
committed**; the scripts in `benchmark/external/` rebuild every number from the public sources.
Licences: `data/LICENSES.md`. All numbers below were produced on 2026-11-28.

## 1. Spelling normalisation on real Roman Urdu (Dakshina v1.0, Google Research, CC BY-SA 4.0)

Native speakers romanized Urdu Wikipedia sentences. Aligning native-script and romanized words gives,
for each Urdu word, the spellings people actually used. Pairs: *same* = two romanizations of one Urdu
word; *different* = romanizations of two different words that share a phonetic key (hard negatives).

| Protocol | Pack lexicon | Recall | Precision | Unknown surfaces |
|---|---|---|---|---|
| Sentence split (corpus adaptation: learn groups from half the sentences, test on the other half) | before | 0.0524 | 0.8462 | 0.8931 |
| | after adding the fit half's groups | **0.5711** | **0.9587** | **0.4796** |
| Word split (unseen words: no test word in any fit sentence) | before | 0.0379 | 0.7826 | 0.9126 |
| | after adding the word-split fit half | 0.0533 | 0.8000 | 0.8710 |

Reading: Farhang adapts strongly when given text from a new domain (recall x11 at 0.96 precision),
but it does **not** yet infer equivalence for words absent from its lexicon. Normalisation is
lexicon-driven by design (ADR-0003); this is a stated limitation. The committed pack contains the
sentence-split fit half only (`dakshina_by_sentence.json` is the post-adaptation result).

## 2. English banking intent (Banking77, PolyAI, CC BY 4.0; human-written queries)

20 of the 77 labels map one-to-one to Farhang intents (`benchmark/external/banking77.py`); 800 test
queries. Balance, statements, human hand-off and fraud *calls* have no Banking77 counterpart.

| Run | Accuracy | HANDLE precision | HANDLE coverage | Unauthorised-transaction escalation recall |
|---|---|---|---|---|
| Zero-shot (no Banking77 data) | 0.6175 | 0.8251 | 0.5575 | 0.5083 |
| Trained with the mapped Banking77 **train** split (test split never seen) | **0.9513** | **0.974** | 0.8163 | **0.9083** |

## 3. Downstream: abusive-language detection (RUHSOLD, MIT; tweets, 3 annotators)

Same TF-IDF + logistic-regression classifier on raw vs Farhang-normalised text; train -> labelled
validation split (the published test split has no labels). Macro-F1 with bootstrap 95% CI.

| Features | Raw | Normalised |
|---|---|---|
| word 1-2 grams | 0.8425 [0.816, 0.867] | 0.8443 [0.817, 0.869] |
| char 2-5 grams | 0.8700 [0.846, 0.892] | 0.8752 [0.851, 0.898], vocabulary 51,122 -> 42,977 |

Reading: no significant change. Farhang's preprocessing does not hurt an unrelated task and shrinks
the character feature space by 16%, but a classifier with 7k labelled tweets already learns the
spelling variation it needs.
