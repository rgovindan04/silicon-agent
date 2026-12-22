# Working on SiliconAgent

Read SiliconAgent.md before architectural decisions. Follow its release roadmap
and the current task scope. The current milestone is developer tooling.
The FIFO contract lives in designs/fifo/spec.md.

- Preserve existing user changes. Prefer small, independently testable changes.
- Write clear documentation and typed Python. Use pathlib for filesystem work.
- Use subprocess argument lists without shell=True. Apply timeouts to external EDA tools.
- Keep RTL, reference models and verification logic independent.
- Never weaken tests to make failing RTL pass.
- Never modify reference RTL or golden models during automated repair.
  Make experimental RTL changes only in isolated workspaces.
- Treat missing required tools and zero executed tests as infrastructure errors.
  GTKWave is optional for headless checks.
- Require no API key for v0.1. Avoid unnecessary dependencies and frameworks.
- Run relevant tests after every meaningful change. Run make check before handoff
  when possible. Report results honestly, including failures and untested paths.
