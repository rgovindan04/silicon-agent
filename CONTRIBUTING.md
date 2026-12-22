# Contributing

Read [the specification](SiliconAgent.md) and [setup guide](docs/setup.md).
Keep each change focused on a single observable behavior. Include a test for
the behavior and describe how to reproduce it.

Run `make format` and `make check`. Include the commands and outcomes with
your change. For simulation results, record the simulator, parameters and seed.
A simulation pass only covers the cases run.

Edit dependency declarations in pyproject.toml, then run `uv lock` and
`make setup`. Include uv.lock with dependency changes. Keep credentials,
generated reports, build products and local environments out of Git.
