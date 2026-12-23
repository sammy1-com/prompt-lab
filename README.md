# prompt-lab

Prompts change behaviour silently when you edit them or swap the model; this gives them unit tests and an HTML report.

![prompt-lab](docs/screenshot.jpg)

The screenshot is a run against the fake server in `tests/fake_server.py` (sample data, one case fails on purpose).

## Run it
```
pip install pyyaml            # only for YAML test files, JSON needs nothing
python -m promptlab run examples/tests.yaml --out report.html --repeat 3 --temperature 0.2
pytest
```

Talks to any OpenAI-compatible `/chat/completions` endpoint (default Ollama at localhost:11434/v1). Exit code is 1 if any case fails. A case passes only if every repeat passes.
Tested against the local fake server only. It has not been run against a real Ollama, vLLM or hosted model.
