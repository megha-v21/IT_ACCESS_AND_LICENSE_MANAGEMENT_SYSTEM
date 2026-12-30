# Coding Conventions

Rules for designing, writing, changing, refactoring and reviewing code, for people and AI agents. They apply to any language and are drawn from _Clean Code_ by Robert C. Martin.

- **Must** rules always apply.
- All other rules are defaults. Depart from one when there is a clear reason, and say why.
- Languages, frameworks, commands, folder layout and business rules belong in the project's own instruction file, not here.

## 1. Order of priority

When rules disagree, the higher one wins:

1. Safety rules (section 2). Nothing overrides them.
2. The task or requirement.
3. The project's instructions.
4. The patterns already used in the codebase.
5. Language and framework conventions.
6. The rest of this file.

## 2. Safety (Must)

- Keep passwords, keys and tokens out of code and the repository.
- Store passwords only as salted hashes made with a slow password hashing method.
- Use parameterized queries. Never build a query by joining input into its text.
- Validate all input that comes from outside the system.
- Keep sensitive data out of logs and error messages.
- Check permissions before an action runs.

## 3. Before changing code (Must)

- Read the project instructions and the code around the change.
- Find how the codebase already handles the same thing: layers, naming, errors, tests and dependencies.
- Follow that pattern. If it is harmful or does not fit, explain why and ask before introducing another.
- If a requirement is unclear, ask. Do not guess.

## 4. Scope

- Make the smallest change that fully meets the requirement.
- Do not add features, options or abstractions for possible future needs.
- Ask before adding a dependency, a layer or a new architectural pattern.
- Do not rewrite or reformat working code that the task does not touch.
- Small cleanups in code you are already changing are fine. Mention them.
- Report other problems you notice instead of fixing them.

## 5. Design

- Give each class and module a clearly defined responsibility.
- Introduce abstractions only when justified by actual requirements, including testing needs.
- Do not create classes or interfaces without a clear purpose.
- Pass in external or unpredictable dependencies (database, network, clock, random values) so tests can replace them.
- Keep third-party types from spreading through business code.
- Let an object enforce its own rules. Do not read its internal data and decide outside it.
- Keep plain data objects free of business logic, unless the project's pattern puts it there.
- Use polymorphism when the number of types keeps growing. Otherwise a simple conditional is fine.

## 6. Functions

- Keep functions focused on a single responsibility.
- Avoid unnecessary parameters and hidden side effects.
- Split functions when it improves readability, not just to meet a line limit.
- Prefer two clear functions to one with a flag that switches its behaviour.
- A function should change something or answer something, not both, unless the language idiom expects it.
- Remove duplicated logic when the copies must change together. Do not merge code that only looks alike.

## 7. Names, comments and formatting

- Name things for what they mean and do. A reader should not need a comment to decode a name.
- Use one word for one concept, and reuse the words the codebase already uses.
- Avoid vague names such as `data`, `info`, `temp` or `Manager` when a more exact name exists.
- Explain _what_ through code. Use comments for _why_, warnings and public API documentation.
- Delete commented-out code, and comments that repeat or contradict the code.
- Use the project's formatter and linter.

## 8. Errors

- Follow the error style of the language and the project. Where both are normal, prefer exceptions to error codes.
- Say which operation failed and why.
- Never ignore an error silently.
- Do not return or pass `null` unless the type or contract makes it explicit. Prefer an empty collection to a missing one.
- Keep error handling from hiding the main logic.

## 9. Tests

- Add or update tests for every change in behaviour. Prefer writing the test first.
- Reproduce a bug with a failing test before fixing it.
- Test behaviour, not private details.
- Give each test one idea and a name that describes the scenario.
- Keep tests fast, independent and repeatable.
- Never weaken or delete a test just to make it pass.

## 10. Refactoring

- Refactor only when the task asks for it or the current change needs it.
- Keep behaviour the same. Have tests in place before you start.
- Work in small steps and run the tests after each step.
- Keep refactoring separate from behaviour changes, so each can be reviewed.

## 11. Code review

Check in this order:

1. Safety.
2. Correctness, including edge cases and errors.
3. Tests.
4. Fit with the requirement, the scope and the existing architecture.
5. Readability.

For each finding, give the file and line, the problem, its effect and a suggested fix. Label it:

- **Must fix:** a safety problem, a bug, a missing test or a broken project rule.
- **Suggestion:** anything else.

Do not raise a finding only because code differs from a guideline. Explain the practical harm.

## 12. Before you finish

- [ ] The requirement is met, and nothing extra was added.
- [ ] The change follows the existing patterns.
- [ ] Tests pass, and the formatter and linter have run.
- [ ] No secrets or sensitive data were added to code or logs.
- [ ] You have said what changed and what you could not test or check.
