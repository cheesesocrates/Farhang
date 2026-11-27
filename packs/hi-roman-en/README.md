# Hindi-English pack

This pack was authored from scratch for Hindi in Latin script mixed with
English. It maps to the shared banking concepts and has no Hinglish intent
training labels (intent_labels is zero). The data is a project contribution.

Hindi spellings use a practical, consistent Latin convention: aa for a
long a where useful (aaj, maang), kh, chh, dh and bh for consonants,
nahi for negation and wapas for return. Inflected forms remain distinct:
for example mila, mili and mile. Seed variants represent spelling
alternatives, not a stemmer. English banking loanwords are tagged EN;
UR is the existing interface label for Hindi tokens in this pack, not a
claim that Hindi is Urdu. Names and brands belong in the gazetteer and
are OTH under the shared LID policy.

The phonetic rules retain the documented substitution order but omit the
Urdu-specific z to j substitution. These are provisional candidate keys,
not linguistic equivalence claims; homographs must remain guarded.
Weights and thresholds are untuned contract defaults. Kal and parson
can refer to either direction; current date rules choose the past and
require context-aware review. Phrase matches are lexical and can be
ambiguous, particularly credential requests and negation.

Sources: pack-author lexical knowledge and original synthetic sample text
in corpus/; the repository's existing LID seed files were consulted for
shared spelling conventions. No external corpus or human messages were
copied. Corpus lines are synthetic, unlabelled, and not benchmark data.
No external licence is asserted for the pack-author contributions.

Build duration has not been recorded in this README: the repository's
measurement rules require numbers in README files to come from the
referee. The handoff contains observed timestamps for integrator review.
The CRF model, variant development set, tuning, graph build and validation
are integration dependencies and are not provided here.
