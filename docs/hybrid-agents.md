# Hybrid agents (DEV-384)

`HybridAdapter` implements the existing `run(AgentRequest) -> AgentResult` interface.
Use operator-owned configuration, never instructions from a prompt or checkout.
Check `eligible()` before routing. The adapter checks again at execution time,
attempts one request and never falls back to a different provider.

## Local models

Offline is the default: only the local protocol on a literal loopback IP is
eligible. Use an installed model ID and a server you control. The adapter does
not start the server, download models or use environment proxies. Configure the
server itself not to forward requests upstream.

```python
from agtoosa.workflow.hybrid_agents import HybridAdapter, PrivacyPolicy, Provider

ollama = Provider("ollama", "local", "llama3.2")
studio = Provider("lm-studio", "local", "loaded-model",
                  "http://127.0.0.1:1234/v1/chat/completions")
vllm = Provider("vllm", "local", "served-model",
                "http://127.0.0.1:8000/v1/chat/completions")
reader = HybridAdapter(ollama)
restricted = PrivacyPolicy("restricted", allowed_providers=("lm-studio",))
builder = HybridAdapter(studio, restricted, owned_files=("src/example.py",))
```

Ollama defaults to `http://127.0.0.1:11434/v1/chat/completions`. LM Studio
and vLLM use the same OpenAI-compatible chat format. Restricted mode additionally
requires each local provider name to be listed. Neither mode runs arbitrary commands.

## External providers

Opt in separately to external execution, each provider name and each HTTPS
authority (exact host including port if explicit). Keep credentials in the
operator's environment and store only an `env:VARIABLE_NAME` handle. Named cloud
providers require a handle and use fixed destinations. Local and custom endpoints
may omit the handle. Do not put secrets in URLs, arguments or model names.

| Kind | Allowed host example | Protocol |
| --- | --- | --- |
| openai | api.openai.com | Chat completions |
| anthropic | api.anthropic.com | Messages |
| gemini | generativelanguage.googleapis.com | Generate content |
| openrouter | openrouter.ai | Chat completions |
| custom | inference.example.test:8443 | Chat completions; supply the full HTTPS URL |

```python
cloud = Provider("review", "anthropic", "your-model-id", credential="env:ANTHROPIC_API_KEY")
policy = PrivacyPolicy("external", external_consent=True,
                       allowed_providers=("review",), allowed_hosts=("api.anthropic.com",))
reviewer = HybridAdapter(cloud, policy)
```

The adapter redacts known secret patterns and the resolved credential before
sending a prompt and before returning text. Pattern matching cannot reliably
remove all confidential content. Never submit private material to an untrusted
destination. Redirects and non-success bodies are not followed or logged.

## Command agents

Use a trusted CLI that accepts the prompt on stdin and prints just the answer
on stdout. Examples of argument vectors are `("ollama", "run", "llama3.2")`
and `("claude", "-p", "--output-format", "text")`. Use a wrapper if your CLI
needs additional setup or output conversion.

```python
cli = Provider("cli", "command", argv=("ollama", "run", "llama3.2"))
policy = PrivacyPolicy("external", external_consent=True, allowed_providers=("cli",))
adapter = HybridAdapter(cli, policy, owned_files=("src/example.py",))
```

The executable runs without a shell in a temporary directory with PATH,
SystemRoot where available and budget variables, not the parent API keys.
This is not an OS sandbox. The executable can access user files and the
network, so the provider allowlist grants trust in that command. Host filtering
applies to native HTTP only. Use OS isolation if commands need network restrictions.

## Applying a result

With no owned files, the adapter returns text only. With an exact list of
owned relative file paths it requests a plain unified text diff, without
Markdown, Git metadata or commentary. Include relevant source in the prompt.
The adapter requires a registered linked Git worktree, validates Git's parsed
destinations and checks the full patch before applying it without staging.
Use a separate disposable lane per run. The dispatcher still owns tests,
review, commits and merging. A successful patch is not proof that a task passed.

Responses and command stdout are limited to 256 KiB. Budget the whole request,
including the prompt. Successful results include token usage reported by the
provider or a character-based estimate. A timeout, denial, malformed response,
rate limit or failed patch returns a nonzero exit code. Reserve the full budget
when usage is unknown. Run `python -m pytest tests/test_hybrid_agents.py -q`
to check the adapters with simulated providers and temporary Git lanes.
