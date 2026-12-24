# Documentation

| Document | What it answers |
|----------|-----------------|
| [code-navigation.md](code-navigation.md) | **Start here.** Where every file and every calculation lives, bilingual, with clickable paths. |
| [architecture.md](architecture.md) | The shape of the system: layers, data model, request path, security, known limits. |
| [llm-providers.md](llm-providers.md) | Setup for Ollama, Gemini, OpenAI, Anthropic and the offline stub. Free against paid tier, the cost guard, troubleshooting. |
| [deployment.md](deployment.md) | Local → Docker → production, with the pre-deployment checklist the settings validator enforces. |
| [adr/](adr/) | Eight architecture decisions, each with what it rejected and what it costs. |
| [standards/](standards/) | The rules each kind of code follows: async execution, Pydantic, API conventions, guardrails, AI evaluation, API security, agent security. |

### Outside this folder

| Document | What it answers |
|----------|-----------------|
| [../README.md](../README.md) | The measured results and the honest limitations. |
| [../ENGINEERING-GUIDE.md](../ENGINEERING-GUIDE.md) | **The whole system in one file**: what it is (Part I), how it works today (Part II), the measurements and the honest assessment (Part III), interview notes and troubleshooting (Part IV), and the original build plan as an appendix (Part V). Bilingual. |
| [../infra/observability/](../infra/observability/) | The Prometheus scrape config and the provisioned Grafana dashboard behind `make observability-up`. |
| [../SECURITY.md](../SECURITY.md) | How to report a vulnerability, the four scanners that run on every push, the thresholds, and every accepted finding with its reason. |
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | The rules the codebase holds itself to, and which standard to read before writing which code. |

**কোথা থেকে শুরু করবেন:** [code-navigation.md](code-navigation.md) — পুরো
কোডের ম্যাপ, বাংলা আর ইংরেজিতে, প্রতিটা হিসাব কোন ফাইলে সেটা সহ।
