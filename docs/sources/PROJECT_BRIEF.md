# LabBench-HL: Autonomous Heuristic Learning for Laboratory Robotics

## 1. Project Mission

Develop an open-source benchmark and research platform for autonomous heuristic learning in laboratory robotics.

The system should discover compact, generalizable, non-neural control programs through iterative experimentation in randomized physical simulation environments, without human demonstration trajectories or task-specific neural network training.

The long-term objective is to develop a machine-native laboratory architecture integrating robotic manipulation, liquid handling, modular instruments, reusable physical skills, experiment scheduling, and autonomous scientific experimentation.

Do not attempt to implement the entire long-term system immediately.

## 2. Research References

Inspect the following repositories and documentation before implementation:

### Heuristic Learning

- https://github.com/Trinkle23897/beating-neural-nets
- https://trinkle23897.github.io/beating-neural-nets/
- https://github.com/Tesla-SHT/awesome-solved-jepa
- https://github.com/HaochenZhao/myjepa
- https://github.com/ziangit/5kb-robot
- https://github.com/hrm-666/heuristic-piper
- https://github.com/PzMNo1/solved-jepa-4plus1-hl

### Robotics and Simulation

- https://github.com/google-deepmind/mujoco
- https://github.com/google-deepmind/mujoco_menagerie
- https://github.com/ARISE-Initiative/robosuite
- https://github.com/Farama-Foundation/Metaworld
- https://github.com/haosulab/ManiSkill
- https://github.com/real-stanford/diffusion_policy
- https://github.com/Genesis-Embodied-AI/Genesis
- https://github.com/NVIDIA/warp

### Laboratory Automation

- https://github.com/PyLabRobot/pylabrobot
- https://github.com/Opentrons/opentrons
- https://github.com/Bioprotocols/labop
- https://sila-standard.com/
- https://github.com/google/or-tools
- https://github.com/bdring/FluidNC
- https://github.com/TheRobotStudio/SO-ARM100

Verify repository availability, licenses, commit hashes, dependencies, actual implementations, and reproducibility.

Create docs/REFERENCES.md describing what should be learned from each repository.

Do not blindly copy or merge repositories. Do not expose reference policy implementations to clean-room policy discovery agents.

## 3. Research Questions

1. Can coding agents autonomously discover reliable laboratory manipulation policies without demonstrations or neural policy training?
2. Can explicit programs generalize to unseen objects, physical properties, instruments, and task configurations?
3. Can reusable heuristic skills reduce the cost of discovering policies for new tasks?
4. Can simulation-discovered policies transfer to physical laboratory robots?
5. Can machine-native labware and instrument design reduce control complexity and policy discovery cost?

## 4. Technical Architecture

Use Python as the primary research language.

Use MuJoCo for rigid-body dynamics, contacts, friction, joint dynamics, and simulated cameras.

Implement simplified liquid handling through volume conservation, container geometry, pressure-flow relationships, and experimentally calibrated error models.

Use discrete-event simulation for instrument states and laboratory scheduling.

Maintain a unified environment API shared by simulated and physical hardware backends.

Target Apple Silicon CPU compatibility for initial development. GPU acceleration must be optional.

## 5. Benchmark Tasks

Define the following long-term tasks:

- T01: Pick, Sort and Place
- T02: Precision Insertion and Docking
- T03: Adaptive Liquid Transfer
- T04: Mixing and Stirring
- T05: Articulated Object Manipulation
- T06: Laboratory Reconfiguration
- T07: Concentration Construction
- T08: Autonomous Experiment

Initially implement T01 only.

T01 should involve a robotic XYZ manipulator with a parallel gripper, randomized laboratory objects, and destination racks or docking locations.

The task must require actual physical manipulation, rather than teleporting objects or directly setting their positions.

Subsequent milestones will introduce insertion, liquid transfer, shared skills, and task composition.

## 6. Heuristic Learning Methodology

Code is the model.

The coding agent is the optimizer.

The environment is the source of experimental feedback.

Implement the following research loop:

1. Inspect task specifications and allowed interfaces.
2. Generate an initial policy.
3. Execute randomized simulation rollouts.
4. Collect observations, failures, trajectories, videos, and metrics.
5. Analyze failure mechanisms.
6. Formulate testable hypotheses.
7. Modify the policy implementation.
8. Run regression tests.
9. Repeat until the development budget is exhausted.
10. Freeze the final policy and evaluate independently.

Do not use human demonstration trajectories, pretrained neural perception models, neural control policies, or gradient-based neural network training in the core heuristic learning track.

Classical computer vision, geometry, search, optimization, state machines, symbolic reasoning, control theory, system identification, and numerical parameter fitting are allowed.

## 7. Observation and Action Interfaces

Provide separate experimental tracks:

- Oracle-state track for debugging and engineering baselines.
- Sensor-only track for research evaluation.

The sensor-only track may access RGB images, joint positions, actuator feedback, and explicitly declared physical sensors.

It must not access hidden simulator object states, segmentation masks, true physical parameters, or success flags.

Define actions using physically realizable motor or end-effector commands.

Maintain identical observation and action contracts between simulation and real hardware wherever practical.

## 8. Randomization

Implement configurable randomization of:

- Object positions and orientations.
- Object dimensions and shapes.
- Mass and friction.
- Camera calibration and lighting.
- Sensor noise.
- Mechanical tolerances.
- Liquid properties and initial volumes.
- Instrument availability and module positions.

Separate development, validation, and held-out evaluation distributions.

Distinguish interpolation, extrapolation, unseen-object generalization, and unseen-task composition.

## 9. Evaluation Integrity

The evaluator must be independent of the policy.

Policies must not modify the simulator, task definitions, randomization distributions, evaluation criteria, or safety constraints.

Never hard-code solutions for evaluation seeds.

Keep final evaluation seeds inaccessible to policy discovery agents.

Freeze policy source code before final evaluation and record its SHA-256 hash.

Count all task-specific perception, planning, control logic, lookup tables, and fitted constants in policy size.

Report external dependencies separately.

Prioritize reliability and generalization before code compression.

A 5 KB policy is a stretch objective, not a mandatory requirement.

## 10. Metrics

Measure:

- Task success rate and confidence intervals.
- Position and orientation errors.
- Collision and safety violations.
- Execution time.
- Environment interaction count.
- Policy source size.
- Runtime memory and latency.
- Coding agent token consumption where available.
- Total discovery wall-clock time.
- Generalization to unseen distributions.
- Failure recovery performance.

Compare against deterministic human-designed baselines.

Later compare independent heuristic policies, reusable compositional skills, and neural policy baselines under matched conditions.

## 11. Physical Hardware

Design the software around a future modular desktop XYZ laboratory robot.

Initial hardware should support:

- Three-axis motion.
- Parallel gripping.
- Optional wrist rotation.
- Liquid dispensing and aspiration.
- RGB camera.
- Position feedback.
- Pressure and weight sensors.
- Modular labware docking.
- Independent emergency stop and motion limits.

Never allow generated policies to bypass hardware safety constraints.

Physical execution must require explicit operator authorization until safety and calibration are validated.

Do not claim sim-to-real transfer until physical experiments have been completed.

## 12. Repository Requirements

Create a clean, modular, documented repository containing:

- AGENTS.md
- README.md
- pyproject.toml
- docs/PROJECT_SPEC.md
- docs/ROADMAP.md
- docs/REFERENCES.md
- docs/BENCHMARK.md
- docs/HARDWARE_SPEC.md
- assets/
- labbench/
- policies/
- discovery/
- benchmark/
- configs/
- scripts/
- tests/
- experiments/
- results/

Use Git for version control.

Store experiment configurations, policy hashes, random seeds, results, and software versions.

Use reproducible commands and automated tests.

## 13. Immediate Assignment: Milestone M0 and M1

For the current session:

1. Inspect the reference projects.
2. Document their relevant architectures and limitations.
3. Establish the repository structure.
4. Write the project specification and development roadmap.
5. Define observation, action, task, and evaluation interfaces.
6. Implement a minimal MuJoCo laboratory workcell.
7. Implement an XYZ robot with a parallel gripper.
8. Create basic laboratory objects and a sample rack.
9. Provide an interactive visualization.
10. Implement reproducible reset and stepping.
11. Add automated smoke tests.
12. Verify that objects interact through actual physics.

Do not implement a complete task policy yet.

Do not develop a web frontend, full laboratory operating system, complex CFD simulator, or unnecessary infrastructure.

## 14. Completion Criteria

The initial milestone is complete when:

- The project installs successfully.
- The simulator launches locally.
- The robot can move through physically valid actions.
- Objects respond to contacts and gravity.
- RGB observations can be generated.
- Randomized scenes can be reproduced from seeds.
- Automated tests pass.
- All commands are documented.
- Remaining limitations and design decisions are explicitly reported.

Work incrementally. Verify each component before proceeding.

Do not report unexecuted tests as successful.

At the end of the session, provide a concise summary of implemented files, executed tests, known limitations, and the exact next milestone.