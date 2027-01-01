# shortextract · Gemini CLI context

Read [AGENTS.md](AGENTS.md) first: it contains the golden rules, the 5-step workflow
(`context.py --mode sources` → read contact sheets → write `analysis.md` →
`context.py --mode pack`) and the command reference.

For the full manual read [docs/AGENT_GUIDE.md](docs/AGENT_GUIDE.md) and the canonical
skill in [.agents/skills/shortextract/SKILL.md](.agents/skills/shortextract/SKILL.md).

Quick command (Windows virtualenv; use `.venv/bin/python` on macOS/Linux):

```bash
.venv/Scripts/python.exe context.py "<url>" --mode sources
.venv/Scripts/python.exe context.py <id> --mode pack --to en fr
.venv/Scripts/python.exe context.py --list
```
