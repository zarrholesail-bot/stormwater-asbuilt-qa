# Stormwater As-Built QA

A dependency-free Python demo of a survey-to-review workflow. A pipe can show a plausible slope even when its invert was assigned to the wrong pipe. This checker compares entered elevations against independent field shots keyed by **pipe ID, structure ID, and endpoint** before calling a row a pass.

## Run it

From the repository folder, with Python 3.10 or newer:

```sh
python stormwater_qa.py
python -m unittest -v
```

The demo writes `out/qa_review_report.csv`. On Windows, use `py` instead of `python` if needed. To choose input and output paths, run `python stormwater_qa.py synthetic_site.json -o review.csv`. Exit codes: **0** all rows passed; **1** report written with holds; **2** input/output error.

| Demo pipe | Entered slope | Result | Why |
| --- | ---: | --- | --- |
| P-1 | 1.000% | PASS | Both inverts match their field shots. |
| P-2 | 1.200% | HOLD | The slope looks plausible, but the entered inverts don’t match the pipe-specific shots. |
| P-3 | −1.062% | HOLD | The downstream invert is higher than the upstream invert. |
| P-4 | 0.600% | HOLD | The downstream field shot is missing. |

## What gets checked

The script computes slope as `100 × (upstream invert − downstream invert) / horizontal pipe length`, all in feet. It holds invalid lengths, missing or duplicate IDs/evidence, non-measured shots, and mismatched inverts. The report shows the shot IDs and gives a reason for each hold. It requires a crew note for traceability; it does not interpret free text or silently assign a shot to a pipe.

The 0.02 ft tolerance is illustrative, not a code requirement. The demo does not validate minimum design slope, cover, or jurisdictional compliance. Everything in the example is fictional. A pass is not approval, a certified survey, or a substitute for qualified review.
