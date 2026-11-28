# Data Licenses

| Dataset | Used for | License | Source |
|---|---|---|---|
| COMI-LINGUA | Hinglish pack LID training and evaluation (`data/lid/`) | CC BY-SA 4.0 | https://github.com/lingo-iitgn/COMI-LINGUA |
| Dakshina v1.0 (romanized Urdu) | Urdish lexicon extension (`packs/ur-roman-en/seed_lexicon.tsv`, fit half) and external normalisation benchmark (`benchmark/external/`, eval half; data not committed) | CC BY-SA 4.0 | https://github.com/google-research-datasets/dakshina |
| Banking77 | External English banking intent check (`benchmark/external/`; data not committed) | CC BY 4.0 | https://huggingface.co/datasets/PolyAI/banking77 |
| Roman Urdu Hate Speech (RUHSOLD) | External downstream check: classifier on raw vs Farhang-normalised text (`benchmark/external/`; data not committed) | MIT | https://huggingface.co/datasets/community-datasets/roman_urdu_hate_speech |

The COMI-LINGUA dataset is a Hindi-English code-mixed corpus with token-level language identification labels, published by the Lingo Lab at IIT Gandhinagar. The splits under `data/lid/splits/` are derived from this dataset: filtered to Latin-script sentences, with labels mapped to UR/EN/OTH.
