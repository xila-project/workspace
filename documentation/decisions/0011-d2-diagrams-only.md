# 0011. D2 diagrams only

- Status: Accepted
- Date: 2026-11-24
- Source: Recorded (https://github.com/xila-project/website/issues/132, https://github.com/xila-project/website/pull/165)
- Crates: all
- Review trigger: a second Xila site needs diagrams, or the D2 layout rules change

## Context

Every Xila website diagram must match the square black-and-white site design. The first site used Mermaid. Mermaid rendered client-side, did not match the design, and its shapes carried no meaning. website#132 records the choice of option B.

## Decision

Every diagram of every Xila website is D2. The build renders it at build time to inline SVG with `astro-d2`. D2.js runs as WebAssembly, so the build needs no `d2` binary. The stylesheet maps every colour, stroke and font of a diagram to the theme variables, so one render serves the light and the dark theme. Diagrams may be redesigned, not just translated. Mermaid was removed in website#165. The authoring rules are in the website `AGENTS.md` "Diagrams" section. They allow plain chains or one top-to-bottom flow under the content width. Labels stay short. Returned values use `class: optional`.

## Impact on the design priorities

- RAM: no device cost. Diagrams are static SVG at build time; the page loads no diagram script.
- Flash memory: no device cost.
- CPU time: no client-side rendering; the render happens at build time.
- Security and stability: no client-side diagram parser on untrusted input.
- Maintainability: one diagram language and one shared shape vocabulary (`src/diagrams/xila.d2`) for every Xila site.

## Alternatives that were rejected

- Mermaid: rejected because it rendered client-side, did not match the design, and its shapes carried no meaning (website#132).

## Consequences

- New diagrams are D2 blocks wrapped in a `diagram` div. Mermaid is not reintroduced.
- The website `AGENTS.md` "Diagrams" section holds the rules and the lessons.

## References

- [docs: choose a diagram format that matches the site design](https://github.com/xila-project/website/issues/132).
- [docs(diagrams): convert the libraries diagrams to D2](https://github.com/xila-project/website/pull/155).
- [build: remove Mermaid](https://github.com/xila-project/website/pull/165).
- [website AGENTS.md (section "Diagrams")](https://github.com/xila-project/website/blob/main/AGENTS.md).
