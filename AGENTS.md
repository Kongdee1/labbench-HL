# AGENTS.md

## Project

LabBench-HL is a research platform for autonomous heuristic learning in laboratory robotics.

## Core Principles

- Code is the model.
- Coding agents optimize programs through experiments.
- No human demonstrations in the core research track.
- No task-specific neural networks in the core heuristic track.
- Reliability and generalization take priority over code compression.
- Simulation and physical hardware must share explicit interfaces.

## Experimental Integrity

- Never modify evaluation criteria to improve reported results.
- Never access hidden evaluation seeds.
- Never hard-code evaluation cases.
- Never use privileged simulator state in sensor-only policies.
- Never claim successful experiments that were not executed.
- Keep baseline, development, validation, and final evaluation results separate.
- Freeze and hash policies before held-out evaluation.
- Record dependencies, configurations, random seeds, and code versions.

## Repository Boundaries

The environment, task definitions, benchmark, and safety systems are controlled research infrastructure.

Policy discovery agents may modify only explicitly authorized policy and skill files.

Infrastructure changes require separate review and must invalidate incompatible previous benchmark results.

Reference policies must not be exposed to clean-room discovery agents.

## Engineering

- Prefer simple, readable, modular Python.
- Use explicit units and coordinate conventions.
- Avoid unnecessary frameworks.
- Add regression tests for bug fixes.
- Keep CPU compatibility where practical.
- Document assumptions and approximations.
- Use Git commits to preserve meaningful experimental iterations.

## Physical Safety

- Generated policies must not bypass motion limits, current limits, collision checks, emergency stops, or instrument interlocks.
- Physical hardware execution requires explicit authorization.
- Start physical experiments with safe test materials.
- Do not introduce biological samples or hazardous reagents without validated procedures and appropriate facilities.

## Reporting

For every experiment, record:

- Hypothesis.
- Policy version and hash.
- Experimental configuration.
- Development budget.
- Observed metrics.
- Failure cases.
- Changes from previous versions.
- Remaining limitations.

At the end of each session, report what was implemented, what was actually tested, what remains uncertain, and the next concrete task.
