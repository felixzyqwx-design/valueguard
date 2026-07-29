# Local classifier integration

`ideology_cli.py` is an optional adapter for a two-stage local inference
pipeline:

1. a BERT-compatible sequence classifier performs binary risk detection;
2. only violating text is forwarded to an LLM for category classification;
3. candidate categories are loaded from the `label_1` column in the training
   metadata;
4. credentials are read from environment variables only.

To enable `task1` mode, place a compatible Transformers model under
`models/bert_value_binary` and its category metadata at `data/train.csv`.
These artifacts are intentionally excluded from the repository because model
weights and datasets have separate provenance and licensing requirements.
