# CLAUDE.md

## 语言偏好
请用中文回复。用户母语是中文，阅读中文更快。代码、命令、技术术语可以保持英文。

## gstack
Use /browse from gstack for all web browsing. Never use mcp__claude-in-chrome__* tools.
Available skills: /office-hours, /plan-ceo-review, /plan-eng-review, /plan-design-review,
/design-consultation, /review, /ship, /land-and-deploy, /canary, /benchmark, /browse,
/qa, /qa-only, /design-review, /setup-browser-cookies, /setup-deploy, /retro, /investigate,
/document-release, /codex, /cso, /autoplan, /careful, /freeze, /guard, /unfreeze, /gstack-upgrade.

## Design System
Always read DESIGN.md before making any visual or UI decisions.
All font choices, colors, spacing, and aesthetic direction are defined there.
Do not deviate without explicit user approval.
In QA mode, flag any code that doesn't match DESIGN.md.

## Deployment
- **Public URL:** `https://aiops.dissidia.tech/`
- **Cloudflare Tunnel:** `com.cloudflared-yupoca24` (LaunchAgent, auto-starts on boot)
- **Ingress:** `aiops.dissidia.tech → localhost:5790` (frontend)
- **Local dev:** Backend `:8741`, Frontend `:5790` — manage with `./scripts/dev.sh start|stop|status|restart`
- **Known issue:** SAIT campus network blocks `dissidia.tech` (category: "grayware"). Use `localhost:5790` for on-campus demos, or phone hotspot to bypass.
- **Tunnel logs:** `/tmp/cloudflared-yupoca24.err`

## Skill routing

When the user's request matches an available skill, ALWAYS invoke it using the Skill
tool as your FIRST action. Do NOT answer directly, do NOT use other tools first.
The skill has specialized workflows that produce better results than ad-hoc answers.

Key routing rules:
- Product ideas, "is this worth building", brainstorming → invoke office-hours
- Bugs, errors, "why is this broken", 500 errors → invoke investigate
- Ship, deploy, push, create PR → invoke ship
- QA, test the site, find bugs → invoke qa
- Code review, check my diff → invoke review
- Update docs after shipping → invoke document-release
- Weekly retro → invoke retro
- Design system, brand → invoke design-consultation
- Visual audit, design polish → invoke design-review
- Architecture review → invoke plan-eng-review

## 项目规则
- SQLite: create_all() 不会添加列到已有表，必须用 ALTER TABLE
- 检查 .env 变量命名约定（DEEPEVAL_JUDGE_* vs DEEPSEEK_*）
- LLM-as-judge: 区分 factual_accuracy 和 harmful_content
- 测试用 python -m pytest tests/ -v --tb=short
