# Working on SiliconAgent

Read SiliconAgent.md before architectural decisions. Follow its release roadmap
and the current task scope. Phase 0 developer tooling is complete.
The user directs architecture and reviews results. Codex owns implementation,
testing, debugging and documentation. Deliver incremental, tested changes and
explain decisions with evidence. Leave coding exercises to explicit requests.
Use designs/fifo/spec.md as the FIFO contract. Keep the five-cycle smoke test
and FIFO-001 reproducible before extending the verification workflow.

- Preserve existing user changes. Prefer small, independently testable changes.
- Write clear documentation and typed Python. Use pathlib for filesystem work.
- Use subprocess argument lists without shell=True. Apply timeouts to external EDA tools.
- Keep RTL, reference models and verification logic independent.
- Never weaken tests to make failing RTL pass.
- Never modify reference RTL or golden models during automated repair.
  Make experimental RTL changes only in isolated workspaces.
- Treat missing required tools and zero executed tests as infrastructure errors.
  GTKWave and Surfer are optional for headless checks.
- Require no API key for v0.1. Avoid unnecessary dependencies and frameworks.
- Run relevant tests after every meaningful change. Run make check before handoff
  when possible. Report results honestly, including failures and untested paths.
