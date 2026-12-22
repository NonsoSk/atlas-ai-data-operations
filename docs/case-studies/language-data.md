# Can a verified recording leave the project?

A reviewer can confirm that a segment is correctly marked and still lack permission to send it to a client. Atlas tests those decisions separately with a generated WAV tone, fictional speakers and local client accounts. The Ehugbo collection has zero speakers in this exercise.

## Follow the recording

A contributor registered the fictional English alias `Fictional tone explicit_export` and consent version 2 with the purpose “Include the synthetic tone in this project's client release.” The sample contained a generated tone with the transcript and translation `[tone]`. The contributor marked 125–400 ms and requested two reviews. Every sample from the same registered speaker inherits the speaker’s split. Project and alias put this speaker in **validation**. [Generated tone](../../fixtures/media/signal.wav) · [Collection implementation](../../atlas/language_collection.py)

| Decision point | Observed result in the disposable run |
|---|---|
| Two reviewers disagree | QA verified the segment and an expert returned it. The sample moved from *in review* to *disputed*. |
| Resolve disagreement | The original expert’s adjudication received 403. A different expert verified the segment. |
| Freeze a release | A separate, internal-only speaker’s verified sample received 409. The affirmative grant allowed sample **4** into local package **2**, with the purpose, version and original audio bytes. |
| Change or withdraw permission | Changing either consent version or purpose blocked the package. After withdrawal, audio and package reads both returned 409. One remediation record linked the speaker and affected release. |

![Language review workspace displaying a synthetic tone with a marked time interval](../assets/language-review.webp)

The browser capture shows a separate demonstration, sample 3 in the test split with a 0–100 ms segment. The table follows sample 4 from the command-line audit.

The application can stop subsequent downloads. A human operator still has to contact recipients and manage copies already delivered. Recording a participant would also require informed, purpose-specific consent, a withdrawal contact, a distinct speaker identity, evidence of a verifier’s competence in the language and dialect, and independent review of the transcript and translation. In an invented-language qualification test, only the matching dialect appointment allowed verification. There is no authentic Ehugbo corpus or trained Ehugbo language model here. [Reproduced workflow and sample](../assets/evidence/language-workflow.json) · [Download eligibility](../../atlas/language_consent.py)

## What did the English model learn?

A separate text-only classifier uses character n-grams and logistic regression to choose among four service intents. Its 168 scripted utterances have 42 fictional speaker IDs. The 120/24/24 train, validation and test split holds out speakers and normalized utterances. The model classified **22/24** test phrases correctly but only **8/16** separately authored audit paraphrases. For example, it treated “Do not retain my participation data.” as order tracking. Those errors matter if someone relies on intent routing to recognize a withdrawal. Explicit withdrawal in the collection workflow uses the recorded action. [Results and misclassifications](../assets/evidence/language-workflow.json) · [Prototype corpus and model](../../atlas/research/language.py)

## Reproduce the evidence

From the repository root with the project's Python environment active, run the disposable consent workflow and inspect the fixture's exported fields and post-withdrawal checks. The last command evaluates the saved English model.

```sh
run=$(mktemp -d)
python -m scripts.independent.language_validation --output "$run/language.json"
python -m atlas.research train-intent --output "$run/intent" --models "$run/models"
python -m atlas.research evaluate-intent --models "$run/models"
```

[Independent fixture](../../scripts/independent/language_validation.py) · [All case studies](index.md)
