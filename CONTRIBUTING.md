# Contributing to shiptext

Thank you for your interest in contributing to shiptext.

This document explains how to set up a development environment, make changes, run the test suite, and prepare a contribution. The goal is to keep the project reliable, understandable, and straightforward to maintain.

## Getting started

shiptext requires Python 3.11 or newer.

Clone the repository:

```bash
git clone https://github.com/the-koroche/shiptext.git
cd shiptext
```

Create and activate a virtual environment.

On Linux and macOS:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the project in editable mode with its test dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

Editable installation makes the local source code available to the `shiptext` command without reinstalling the package after every source change.

## Running tests

Run the complete test suite from the repository root:

```bash
python -m pytest -q
```

Run an individual test file when working on a specific area. For example:

```bash
python -m pytest tests/test_resize_continuation.py -q
```

Contributions should include tests for new behavior and for bug fixes whenever the behavior can be tested automatically. Update existing tests when an intentional behavior change makes their expectations obsolete. Do not remove coverage merely to make a test suite pass.

The GitHub Actions workflow runs the test suite on Python 3.11, 3.12, 3.13, 3.14, and 3.15. A contribution should pass the same test suite.

## Development guidelines

### Keep changes focused

- Prefer small, cohesive changes over unrelated refactoring.
- Avoid adding dependencies unless they provide a clear benefit that justifies their maintenance cost.
- Prefer the Python standard library when it provides a suitable solution.
- Keep the implementation practical and maintainable; avoid adding abstractions that do not solve a real problem.
- Preserve cross-platform behavior where the affected feature is intended to support multiple platforms.
- Handle invalid input and exceptional conditions deliberately, with useful error messages where appropriate.

### Keep interfaces consistent

When changing a user-facing interface, consider all relevant ways users interact with the feature:

- command-line options;
- TOML configuration;
- the JSON control socket;
- keyboard controls and runtime interaction;
- documented examples.

Configuration names, accepted values, validation, defaults, and behavior should remain consistent across the interfaces that expose a setting. Follow the existing naming conventions documented in [CONFIGURATION.md](CONFIGURATION.md).

Do not add aliases or alternate configuration paths without a clear compatibility or usability reason.

### Tests should describe behavior

Tests should verify observable behavior rather than depend unnecessarily on private implementation details. Follow the style of the surrounding code; the repository does not currently enforce a separate formatter or linter.

- Cover normal use and relevant boundary cases.
- Include invalid-input cases when validation is part of the feature.
- Keep tests deterministic and independent of execution order.
- Use clear test names that describe the expected behavior.
- Update tests alongside intentional behavior changes.

## Documentation guidelines

Documentation is part of the user-facing interface. It should let someone understand and use the current version of shiptext without needing to know its development history.

### Describe current behavior directly

Use absolute, self-contained descriptions of what the application does now.

Avoid wording that depends on an earlier implementation or an assumed point in the project's history, such as:

- "preserves the previous behavior";
- "works as before";
- "no longer uses the old approach";
- "keeps the existing behavior".

A new user cannot be expected to know what the previous behavior was.

Instead, describe the actual result and relevant conditions.

For example:

| Avoid | Prefer |
| --- | --- |
| "Disabling this option preserves the previous resize behavior." | "When this option is disabled, existing ships keep their current target coordinates after the viewport is resized." |
| "The setting no longer changes existing ships." | "Changing this setting affects newly spawned ships; ships already in the scene retain their stored movement and appearance properties." |
| "The application works as before." | State the behavior users can observe, including any relevant conditions. |

These examples illustrate the writing principle. Always verify technical descriptions against the implementation before documenting them.

Historical wording is appropriate when the document is explicitly about history, such as a changelog entry or a migration note. For example, a changelog may explain that a previous behavior caused a crash and that the current release fixes it.

### Keep each document focused

Use the repository's documentation files according to their purpose:

- **README.md** is the project introduction and user starting point. Explain what shiptext does, its main features, requirements, installation, basic usage, useful examples, and where to find detailed references.
- **CONFIGURATION.md** is the detailed reference for configuration and control interfaces. Document supported options, names, types, defaults, accepted values, validation, and runtime behavior.
- **CONTRIBUTING.md** explains how to develop, test, document, and submit changes.
- **CHANGELOG.md**, when present, records notable changes between releases. It may describe what changed relative to an earlier release.

Avoid duplicating large sections between documents. Link to the document that owns the detailed explanation instead.

### Keep examples accurate

- Use option names, configuration keys, defaults, and values supported by the current code.
- Prefer complete, copyable examples.
- Include required context, such as the TOML section containing a setting.
- Make clear whether an example is a shell command, TOML, JSON, or another format.
- Do not present illustrative or pseudocode snippets as working commands.
- When behavior depends on a platform or terminal capability, state that condition.

### Keep documentation synchronized

When a change affects user-visible behavior or an exposed interface, review the relevant documentation in the same contribution.

Update README.md when the change affects the project overview, getting started instructions, or common usage examples.

Update CONFIGURATION.md when the change affects an option, default, accepted value, validation rule, configuration format, control command, or documented runtime behavior.

Update CONTRIBUTING.md when the contribution process or development conventions change.

Update the changelog when the project maintains release notes and the change is notable for users.

Do not change documentation just to restate internal implementation details that do not affect users or contributors.

## Pull requests

Before opening a pull request:

1. Make sure the change has a clear purpose and stays within its intended scope.
2. Run the relevant tests, preferably the complete test suite.
3. Review the diff for accidental changes, debug code, and unrelated formatting.
4. Update affected documentation and examples.
5. Check that the pull request description accurately explains the change.

A pull request should include:

- a concise summary of what changed;
- the reason for the change or the problem it addresses;
- relevant test coverage and the commands used to run it;
- any user-visible behavior changes, limitations, or compatibility considerations.

For bug fixes, describe the conditions under which the bug occurred and the expected result after the fix. For new features, explain how users can access or configure the feature.

Keep pull requests focused. If a change introduces an unresolved design question or a larger refactoring, discuss the approach before expanding its scope.

## Reporting bugs and proposing features

When reporting a bug, include enough information to reproduce it:

- operating system and Python version;
- terminal emulator, when relevant;
- the command or configuration used;
- steps to reproduce the issue;
- expected and actual behavior;
- relevant error output or a traceback.

Remove personal information and other sensitive data from logs before posting them.

For feature proposals, explain the use case and the problem the feature would solve. A concise proposal is more useful than prescribing a complex implementation before the design has been discussed.

## License

By submitting a contribution, you agree that it may be distributed under the project's [MIT License](LICENSE).
