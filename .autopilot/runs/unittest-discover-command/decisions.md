# Decisions

Every call the team made without asking. **Review** marks the ones a person should confirm.

| ID | By | Decision | Why | Instead of | Review |
|---|---|---|---|---|---|
| D-1 | 📐 Architect | The scan adds -t . only when the tests folder has __init__.py, instead of suggesting one fixed command | Without __init__.py, -t . fails; with it, dropping -t . breaks tests that use relative imports. Both were tried | Always suggesting discover -s tests | **yes** |
