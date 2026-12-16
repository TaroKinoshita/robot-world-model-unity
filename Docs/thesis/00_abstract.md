# Abstract

*Draft, 2026-11-15; shortened and real-robot sentence added 2026-12-17. About 250 words.*

Learned world models predict what a robot's action will do to the scene, but most describe the action only by the end-effector's path. This thesis asks how much of the robot a world model should see.

We compare four action representations in a 2 × 2 design, crossing scope (end-effector only vs. full body) with format (numeric vs. camera-aligned image). The models are otherwise identical and trained from scratch. We test them on three simulated UR5e tasks that differ in how much the outcome depends on the arm configuration: pushing a cube past an obstacle, placing an apple into a shelf compartment with a protective stop on contact, and pushing a tall box with the forearm. Each task contains matched pairs: trajectories with the same end-effector path but different inverse-kinematics solutions. Hypotheses and decision rules were committed before the data were generated, and each test split was used once.

The full-body models distinguish matched pairs in all three tasks and both formats (balanced accuracy 0.62–1.00, against 0.5 for end-effector models). Where the arm does not touch the object, the end-effector models predict its final position as well or better; where the arm pushes the object, the full-body models are 8–11 mm more accurate. Image actions were weaker than numeric ones in two tasks, which exploratory analyses trace to late fusion and a learned branch bias. In an exploratory check on a real UR5e, all models were 11–20 mm from the real outcome, about as close as the simulator itself.

A world model should see as much of the robot as the outcome depends on.
