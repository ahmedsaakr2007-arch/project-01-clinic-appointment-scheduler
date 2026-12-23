# Release gate

Every pull request runs the release gate before it can merge, and every push to main is checked against the
live URL afterwards. The gate is defined in `.release-gate.json` (which pages prove the site) and
`.github/workflows/release-gate.yml` (when it runs). The shared check lives in `dev-standards`.

If the live URL fails two independent checks a minute apart after a push, the gate reverts that push on main and
opens an issue. Automatic deployment on merge stays as it is.
