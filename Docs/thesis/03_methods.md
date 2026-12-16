# 3 Methods

*Draft v2, 2026-12-09 (replaces the 2026-11-13 draft). Structure follows `Docs/thesis/OUTLINE_en.md`; citation style APA. Sources for every number: `Docs/encoder_fix/protocol.md` (addenda 1–16), `Docs/THESIS_HANDOFF.md`, `Docs/task2/`, `Docs/task3/`, `Learning/wm_encoder_study.py`, `Learning/wm_smoke_train.py`. Items marked [CHECK] must be confirmed by the student before submission.*

## 3.1 Overview

We compare four ways of giving a planned robot motion (the *action*) to a learned world model that predicts the outcome of that motion before it is executed. The four action representations form a 2 × 2 design:

- **scope**: end-effector only (EEF) vs. full body (Full);
- **format**: numeric (Num) vs. images rendered from the scene camera (Img).

All four models receive the same scene image and goal, and are identical except for the part that reads the action (Figure 3.1). Each model makes one prediction per planned motion: given the scene before the robot moves, the goal and the planned motion, it predicts the final state — whether the robot hits something, where the manipulated object ends up, and whether the task succeeds.

We test the four representations on three simulated tasks that differ in how strongly the outcome depends on the configuration of the arm (Table 3.1). Every task contains *matched pairs*: two planned motions with the same end-effector path but different inverse-kinematics (IK) solutions, so that only the arm configuration differs.

*Figure 3.1 – Inputs, model and outputs. [Figure: `Docs/figures_simple/fig_io.pdf`; to be redrawn for the thesis with the 2 × 2 action inputs.]*

**Table 3.1 – The three tasks.**

| | Task 1: push with obstacle | Task 2: shelf placement | Task 3: forearm push |
|---|---|---|---|
| What the robot does | pushes a cube towards a goal | carries a held apple into a basket inside a shelf compartment | moves the gripper past a tall box |
| Arm–object contact | unintended (arm or cube hits a cylinder) | unintended (arm touches the shelf → protective stop) | **intended** (forearm or wrist pushes the box) |
| What the arm configuration decides | whether a collision happens | whether the arm stops | where the box ends up |
| Matched pair | wrist flip (wrist-down / wrist-up) | shoulder A / B | shoulder A / B |
| Scene pairs (train / val / test) | 511 (358 / 77 / 76) | 300 (210 / 45 / 45) | 300 (210 / 45 / 45) |

## 3.2 Simulation

All data were generated in Unity 6 (6000.0.84f1, HDRP 17) with the PhysX engine. We chose a simulator because the study needs thousands of executions per task, exact control over the scene, and the possibility to run the same planned motion with two arm configurations under identical conditions — none of which is practical on a real robot within a bachelor project.

- **Robot:** a UR5e arm with a Robotiq 2F-140 gripper, imported from its URDF description. The collision meshes of the arm links are convex-decomposed.
- **Physics:** fixed time step of 0.02 s (50 Hz), TGS solver; the joints follow the planned joint trajectory through PD drives.
- **Contact:** a contact counts only if the separation is at most 1 mm. PhysX already reports contacts within its contact offset, so this filter removes near-misses.
- **Camera:** one fixed camera (60° vertical field of view, 256 × 256 px). Tasks 2 and 3 use the Task 1 view moved back by 0.2 m, so that the shelf or the box and the whole arm stay in view.
- **Initial image:** rendered *robot-free* (the robot is hidden). The robot's configuration therefore reaches the model only through the action representation.
- **Determinism:** every task gives identical results when run twice. Task 1 runs each candidate in a fresh physics scene, so repeated runs are bit-identical. Tasks 2 and 3 run at 8× simulation speed; their binary labels matched a 1× run on all checked candidates, and final positions agreed within 0.07 mm.

## 3.3 Tasks

### Task 1: push with an obstacle (main task)

A cube (8 cm, 0.3 kg) on a table is pushed towards a goal of radius 3 cm. Each scene has 16 candidate pushes: 2 matched pairs, 3 towards the goal, 3 at the edge of the goal, 3 random and 3 towards the cylinder. Each scene is recorded twice:

- **Task 1A:** without an obstacle;
- **Task 1B:** with a capsule-shaped cylinder (diameter 9.6 cm, height 32–40 cm) placed so that, in one matched pair, only one of the two arm configurations hits it.

**Labels.** *Goal reached*: the cube stops within 3 cm of the goal, upright and at rest. *Collision* (Task 1B only): the robot or the cube touches the cylinder. In Task 1A no collision is possible, so the collision label is undefined there and is neither trained nor scored.

### Task 2: placing a held apple into a basket in a shelf compartment

Shelf compartments are a harder environment than an open tabletop (Fishman et al., 2022), because the arm itself, not only the gripper, can touch the surroundings.

- An apple (8 cm) is attached to the gripper with a fixed joint, so grasping is not modelled.
- The gripper moves in a straight line from 0.30 m in front of the compartment to above a basket and releases the apple.
- The compartment's width, height and lateral offset are random; the back board is removed.
- **Protective stop:** if any arm link or the gripper touches the shelf or the basket rim, the arm freezes and the apple is not placed.
- **Candidates:** the gripper enters at four lateral offsets, dx ∈ {−0.10, −0.05, 0, +0.05} m, each executed with the two shoulder solutions of the same TCP path (A: base joint ≈ −13°, B: ≈ −167°).
- **Labels:** *goal* — the apple comes to rest in the basket; *collision* — protective stop.

### Task 3: forearm pushing

Tasks 1 and 2 only involve unintended contact. Task 3 makes the arm the tool, following the "pushing" class of whole-arm manipulation (Salisbury, 1987; Eberman, 1989) and the elbow-contact task of Ganapathi et al. (2022).

- A tall box (6–10 × 5–8 × 28–42 cm, 0.4 kg) stands 0.10–0.20 m beside the gripper path.
- The gripper (pointing down, 6 cm above the table) moves 0.30 m forward with the same shoulder A/B solutions as in Task 2. The arm is not stopped: if the forearm or wrist touches the box, the box is pushed and usually tips over.
- Layouts in which the gripper comes within 10 cm of the box are rejected, so contact can only come from the arm; no gripper contact occurred in the data.
- **Labels:** *collision* — an arm link (not the gripper) touches the box; *goal* — the box tips over (tilt > 30°); the box's final position.

**Counting.** In Tasks 2 and 3 every physical execution is stored as two rows (A and B) so that the same evaluation code can be used for all tasks; the collision label is stored only on the B row. When we report numbers of cases we therefore count physical executions, matched pairs and scenes separately. [CHECK: add the per-task counts of executions, pairs and scenes in a table.]

## 3.4 Matched pairs

A matched pair is two planned motions whose tool-centre-point (TCP) paths are the same — the maximum difference along the path is below 0.15 mm — but which use different IK solutions. In Task 1 the two solutions are wrist-down and wrist-up (the forearm and wrist differ by about 20 cm). We first planned elbow-up vs. elbow-down, but the elbow-down solution passes below the table, so the wrist flip was used instead (protocol, recorded before data generation). In Tasks 2 and 3 the two solutions are the left and right shoulder configurations; a wrist flip there made only one side able to touch the shelf, which would not give pairs in which either side can collide (`Docs/task2/design_memo.md`).

Matched pairs make the scope question testable: a hand-only description is identical for the two motions, so any difference in the outcome can only be predicted from the arm.

## 3.5 Action representations

All representations are computed from the **planned** trajectory, never from the executed one, so the outcome cannot leak into the input.

| Representation | Content per snapshot |
|---|---|
| EEF-Num | TCP position (3), tool orientation as a quaternion (4) — 7 values |
| Full-Num | 6 joint angles + position and orientation of 9 points along the arm — 69 values |
| EEF-Img | mask + depth of the gripper only, rendered from the scene camera — 2 channels |
| Full-Img | mask + depth of the whole robot — 2 channels |

- **Snapshots:** each planned trajectory is sampled at 25 evenly spaced time steps, including the first and the last. This number was fixed early in the project so that the image models fit in GPU memory (99 steps did not fit in 8 GB); it is not derived from the tasks. Because motions differ in length, it corresponds to about 2–3 snapshots per second in Task 1 and about 7 per second in Tasks 2 and 3. A supplementary analysis (§3.9) repeats all experiments with 1 and 10 snapshots per second.
- **Rendering:** the action images are rendered on the CPU with a z-buffer from the planned joint angles at 256 px and downsampled to 128 px. Step 0 of the full-body rendering matches the actual robot in the scene image with IoU 0.997.
- **Matched pairs:** in each pair, the EEF input of the second motion is replaced by that of the first (the paths differ by < 0.15 mm). EEF models therefore receive exactly the same input for the two motions, by construction.

## 3.6 Model

The four models share every part except the action encoder (Table 3.2).

**Table 3.2 – Architecture.**

| Part | Input | Structure | Output |
|---|---|---|---|
| Scene encoder | robot-free RGB + depth (4 × 128 × 128) | CoordConv (+2 coordinate channels) → 5 conv layers (3 × 3, GroupNorm, SiLU; 128 → 32 px) → spatial softmax + mean → linear | 128-d |
| Goal encoder | goal (x, z) on the table and its image position (u, v) | 2-layer MLP | 128-d |
| Action encoder, numeric | 25 × 7 or 25 × 69 (normalised) | 3-layer 1D CNN over time, masked mean | 128-d |
| Action encoder, image | 25 snapshots × (mask, depth) stacked as 50 channels | same structure as the scene encoder | 128-d |
| Fusion | concatenation (3 × 128) | 2-layer MLP (256, 256) | 256-d |
| Heads | – | linear: final position, goal, collision, contact point; CNN decoder (8 × 8 → 128 × 128): final object mask | – |

- **Size:** 1.72 M parameters (numeric) and 1.87 M (image).
- **Spatial softmax and CoordConv.** A standard CNN ends with average pooling, which discards *where* features are in the image. In these tasks the outcome depends on where the arm, the object and the obstacle are relative to each other, so we keep position information in two ways: coordinate channels added to the input (CoordConv; Liu et al., 2018), and a spatial softmax at the end, which returns for each of 64 feature maps the expected image position of its activation (Levine et al., 2016). In a pilot comparison this delayed overfitting of the image models from 3–4 to 7–13 epochs and was then adopted for all models (protocol addendum 5).
- **Late fusion.** The scene, the goal and the action are encoded separately and joined as vectors. This follows Agrawal et al. (2016), Levine et al. (2016) and Ganapathi et al. (2022), and keeps the four models identical outside the action encoder.

**Why a small custom CNN.** We did not use a large pretrained network (e.g. an ImageNet ResNet), for four reasons. (1) *Fairness*: only the action representation should differ between the models; pretrained weights would give the image models outside knowledge that the numeric models do not have. (2) The inputs are not photographs: the scene has 4 channels and the image action 50 channels (mask and depth), so ImageNet weights do not fit. (3) Shallow CNNs trained from scratch can match pretrained encoders in robot learning (Hansen et al., 2023; but see Parisi et al., 2022). (4) The dataset is small (358 training scene pairs in Task 1), and the models had to be trained many times on a laptop GPU (8 GB). The choice of encoder was made with a pre-registered rule that treated both formats the same: four temporal encoders (CNN, attention, GRU, Transformer) and two learning rates were compared on the same criteria (`Docs/encoder_fix/report.md`). Following the supervisor's instruction to use CNN encoders based on prior work, all models then use the CNN encoder (protocol addendum 3). For the numeric models a GRU had a slightly lower validation loss, so this choice may slightly disadvantage the numeric format; we report this as a limitation.

## 3.7 Training

- **Splits:** by scene, 70 / 15 / 15 % (train / validation / test), seed 0, identical for all models. Scenes whose generation was flagged as invalid are excluded before splitting (9 scene pairs in Task 1).
- **Loss:** sum of smooth-L1 losses for the final position and the contact point (each × 10), and binary cross-entropy for goal, collision (only where defined) and the final mask.
- **Optimiser:** AdamW (weight decay 1e-4), batch size 16, cosine learning-rate schedule; learning rate 3e-4 for the image models and 1e-3 for the numeric models (the only rate at which the numeric CNN met the pre-registered fitting criterion).
- **Early stopping:** the validation loss is computed after every epoch, and the weights with the lowest validation loss are kept; training stops after 8 epochs without improvement (maximum 40 epochs in Task 1, 100 in Tasks 2 and 3).
- **Seeds:** 5 per model (0–4). All results are means over the 5 seeds; per-seed values are reported in the appendix.
- **Goal prediction in Task 1:** the goal is judged from the predicted final position (inside the 3 cm goal circle) rather than from the goal head, because the image models stop early and their goal head does not train well (protocol addendum 6). In Tasks 2 and 3 the goal head is used, because the goal is not a position (apple in basket, box tipped over).
- **Hardware:** Task 1 on an RTX 4090 (RunPod), Tasks 2 and 3 on a laptop RTX 4060; PyTorch 2.5.1.

## 3.8 Evaluation and pre-registration

**Prediction metrics.** Final position error (mm); goal and collision AUPRC; final mask IoU; contact-point error. For readability we also report accuracy, precision, recall, F1 and the confusion matrix at a fixed threshold of 0.5, and balanced accuracy, which — unlike F1 — is 0.5 for a model that always predicts "collision" in every task, whatever the share of collisions (Task 1: 31%, Task 2: 74%, Task 3: 19%).

**Decision metrics (Task 1).** In each scene, the candidate with the highest predicted probability of "goal and no collision" is selected; we report its success rate, collision rate and regret, and the pairwise ranking accuracy.

**Matched pairs (H5).** On pairs where exactly one motion collides, a model is correct if it gives the colliding motion the higher collision probability. Collisions are unbalanced between the two arm configurations (in Task 1, 73% of the one-sided pairs collide on the wrist-up side), so we use **balanced accuracy**: the mean of the accuracy on pairs where one configuration collides and on pairs where the other does. A predictor that uses only the configuration label, and any EEF model, scores exactly 0.5.

**Statistics.** 95% confidence intervals come from a paired bootstrap over scene pairs (2,000 resamples), with the same draws for all models, seeds and tasks. When a hypothesis is claimed for both formats, p-values are Holm-corrected.

**Pre-registration.** Hypotheses, data, splits and decision rules were written into a protocol file and committed to version control before the data they concern were evaluated; the test split of each task was used once. The hypotheses were fixed before data generation. The **metric** for H5 (balanced accuracy) was fixed after the validation set and a separate H5 evaluation set had been inspected, but before the test set was used (protocol addenda 7–8).

| Task | Hypothesis | Decision rule |
|---|---|---|
| 1 | **H1** (Task 1A): EEF is not worse than Full | CI upper bound of the EEF degradation below the margin on all three metrics: position 3 mm, goal AUPRC 0.05, ranking accuracy 5 points |
| 1, 2 | **H2**: Full has higher collision AUPRC than EEF | CI lower bound of Full − EEF > 0 |
| 1 | **H3**: Img improves mask IoU over Num without > 3 mm position loss | as above, per scope |
| 1 | **H4**: Full selects motions with lower collision rate and regret | both CI lower bounds > 0 |
| 1, 2, 3 | **H5**: Full distinguishes matched pairs | CI lower bound of the 5-seed mean balanced accuracy > 0.5 |
| 3 | **H1′**: Full predicts the box's final position better than EEF | CI lower bound of EEF − Full position error > 0 |
| 3 | H2 (reported) | as above |

**Changes from the proposal,** all recorded in the protocol before the affected data were used: the wrist flip replaces elbow-up/down; 5 seeds instead of 3; balanced accuracy for H5; Tasks 2 and 3 were added after Task 1 had been evaluated. H3 and H4 are not tested in Tasks 2 and 3, which have only 4–8 candidates per scene, so selecting among them is not a meaningful decision problem.

## 3.9 Supplementary analyses (exploratory)

These analyses were added after the main results. They were registered in the protocol before training, do not change the hypothesis judgments, and are reported separately in §4.5–4.6.

**Time sampling of the action (protocol addendum 14).** All models of all tasks were retrained with the action sampled at 1 snapshot per second and at 10 per second (the arm moves less than 4 cm between snapshots), in addition to the 25 evenly spaced snapshots. For 10 per second the images were re-rendered from the planned joint angles with the same renderer; re-rendering the 25-step images reproduced the original ones pixel for pixel. Shorter sequences are zero-padded and their length is passed to the model. The test set was used once per setting.

**Training-free depth rule (diagnostic).** To check whether the image input contains the information needed for H5, we applied a rule without learning to the same pairs: the cylinder is found in the model's own colour image by its colour (blue minus the larger of red and green > 25, threshold set on the training scenes), each arm image is overlaid, and the arm whose depth comes closest to the cylinder's depth at overlapping pixels is predicted to collide.

**CNN architecture comparison (protocol addenda 15–16).** Following prior work, we changed one part of the Full-Img model at a time: (a) a deeper encoder (ResNet-18 trained from scratch, BatchNorm replaced by GroupNorm; Chi et al., 2023; Mandlekar et al., 2021); (b) *mid fusion*: the scene and the action images are encoded separately up to 32 × 32 feature maps, stacked, and read by two more convolution layers (Khansari et al., 2020; Finn et al., 2016); (c) *early fusion*: scene and action images stacked at the input. To compare formats under the same fusion, the numeric action was also fused in the middle by tiling its 128-d feature over the 32 × 32 map, as in the vector baseline of Khansari et al. (2020). Everything else (data, splits, losses, training settings, seeds) was kept fixed. These models were evaluated on the validation set and on the separate H5 evaluation set (126 scene pairs), never on the test set.

## 3.10 Real-robot check (Task 1, exploratory)

*Draft, 2026-12-17. Not part of the pre-registered hypotheses. Sources: `Docs/real_robot/experiment_plan_20261214_ja.md`, `lab_results_20261214_ja.md`, `lab_results_20261216_ja.md`.*

**Question.** Do the simulated outcomes, and the predictions of models trained only on simulated data, match what happens on a real robot? We test only the *physics* side: the models receive the same Unity-rendered inputs as in simulation, and the real robot provides the ground truth (where the box stops). We chose this over feeding real camera images to the models because the models never saw real images; with real images, a wrong prediction could not be attributed to either the model or the image gap.

**Hardware.** UR5e arm (PolyScope 5.25.2) with a Robotiq 2F-85 gripper, controlled from ROS 2 Jazzy with the official UR driver and MoveIt 2; an Intel RealSense D455 RGB-D camera in front of the table. The work surface is a separate table in front of the robot base, about 1.2 cm higher than the base.

**Simulation matched to the lab.** A copy of the Task 1 scene was changed to the lab geometry: objects 0.55–0.70 m from the base, a flat-ended 400 mm cylinder (Ø 96 mm), an 80 mm cube, and the 2F-85 gripper imported from the same URDF description as on the ROS side (fingertips 16.8 cm from the flange, checked by measurement). Because these layouts are outside the training range of the main models (0.22–0.45 m), where all main models performed below a kind-only baseline, a separate set of the same four models was trained on data generated in the lab geometry (§3.6–3.7 unchanged otherwise). The frozen predictions (below) come from models trained on 141 pairs; for comparison, the models were later retrained on 190 and 339 pairs.

**Friction.** Box–table friction could not be measured in the lab. Instead, we used only layouts whose simulated outcome (which arm hits the cylinder, goal reached, no tipping, final position within 15 mm) is the same for μ = 0.25, 0.40 and 0.55, the range reported for PLA on common surfaces, and estimated μ afterwards from the real final positions.

**Pre-registration of the predictions.** Before the lab session, the predictions of all models (5 seeds each) for the lab layouts were computed and frozen with a time stamp and checksums in version control (`results_reallab_pre/FROZEN.txt`). The models never saw real data.

**Calibration.** The camera was calibrated to the robot base with a hand–eye calibration (ArUco marker on the gripper; spread of the repeated solution ≤ 2.1 mm). As an end-to-end check, the robot picked up every red cube that the camera detected and put it back, using MoveIt for planning (4/4 cubes).

**Placing the objects.** The planned joint trajectory from Unity is converted to the real robot by one rotation of the base joint (−90°; Unity's and the lab's table directions differ); forward kinematics reproduces the Unity tool path within 0.9 mm. Before each run, the trajectory is checked for fingertip height above the table (≥ 21 mm), collisions in MoveIt (table, base, camera; the cylinder is deliberately excluded) and joint speed. To place the objects, the robot moves its closed fingertips straight down to each of the box's four planned corners and to four points on the cylinder's planned rim (position error < 0.1 mm in the robot's own kinematics), and a tape mark is placed under them; the objects are then set on the marks by hand. Before each push, the camera checks the placement. This replaced printed templates, whose error we estimated at 2–3 mm.

**Execution and measurement.** The two candidates of a pair are run one after the other, with the objects put back on the marks in between. The push is executed at 30% speed with the gripper opened to the same pad distance as in Unity (63 mm, checked with a ruler). The box's final position is measured with the camera (median of 30 frames). The D455 depth was found to read about 1.3% short at ~1 m: a box placed exactly on its marks was measured 15 mm too close to the camera, while the same estimator was unbiased (< 0.5 mm) on synthetic data. We therefore scale the camera range by 1.0134. This factor comes from a single placement. In later placements the box was still found about 5 mm too close to the camera (§4.7), so part of the bias remains.

**Runs that did not finish.** A run stopped by the robot's protective stop is recorded but excluded from the comparison; the box did not move in these runs. The safety settings of the robot are managed by the lab and were not changed.

## References used in this chapter (APA; full list in the bibliography)

- Agrawal, P., Nair, A., Abbeel, P., Malik, J., & Levine, S. (2016). Learning to poke by poking: Experiential learning of intuitive physics. *NeurIPS*.
- Chi, C., Feng, S., Du, Y., Xu, Z., Cousineau, E., Burchfiel, B., & Song, S. (2023). Diffusion policy: Visuomotor policy learning via action diffusion. *Robotics: Science and Systems XIX*. https://doi.org/10.15607/RSS.2023.XIX.026
- Eberman, B. S. (1989). *Whole-arm manipulation: Kinematics and control* [Master's thesis, Massachusetts Institute of Technology]. http://hdl.handle.net/1721.1/14428
- Finn, C., Goodfellow, I., & Levine, S. (2016). Unsupervised learning for physical interaction through video prediction. *NeurIPS*.
- Fishman, A., Murali, A., Eppner, C., Peele, B., Boots, B., & Fox, D. (2022). Motion policy networks. *Conference on Robot Learning (CoRL)*, PMLR 205, 967–977.
- Ganapathi, A., Florence, P., Varley, J., Burns, K., Goldberg, K., & Zeng, A. (2022). Implicit kinematic policies: Unifying joint and Cartesian action spaces in end-to-end robot learning. *ICRA*.
- Hansen, N., Yuan, Z., Ze, Y., Mu, T., Rajeswaran, A., Su, H., Xu, H., & Wang, X. (2023). On pre-training for visuo-motor control: Revisiting a learning-from-scratch baseline. *ICML*, PMLR 202, 12511–12526.
- Khansari, M., Kappler, D., Luo, J., Bingham, J., & Kalakrishnan, M. (2020). Action image representation: Learning scalable deep grasping policies with zero real world data. *ICRA*.
- Levine, S., Finn, C., Darrell, T., & Abbeel, P. (2016). End-to-end training of deep visuomotor policies. *Journal of Machine Learning Research, 17*(39), 1–40.
- Liu, R., et al. (2018). An intriguing failing of convolutional neural networks and the CoordConv solution. *NeurIPS*.
- Mandlekar, A., et al. (2021). What matters in learning from offline human demonstrations for robot manipulation. *CoRL*.
- Parisi, S., Rajeswaran, A., Purushwalkam, S., & Gupta, A. (2022). The unsurprising effectiveness of pre-trained vision models for control. *ICML*.
- Salisbury, J. K. (1987). Whole-arm manipulation. In *Proceedings of the 4th International Symposium on Robotics Research*, Santa Cruz, CA. MIT Press.
