# 4 Results

*Draft, 2026-11-13. All values are on the test split of each task (used once), as the mean of 5 seeds with a 95% scene-level paired bootstrap CI. Sources: `Docs/encoder_fix/results_main_v1v2_ckpt/test_judgement.md`, `results_t2/test_judgement.md`, and `results_t3/test_judgement.md` with `t3_h1_test.md`.*

![Figure 4.1](fig/fig_gaps.png)

**Figure 4.1 – Full-body vs. end-effector on the three tasks.**
- (a) Difference in final object position error. Above 0 means the full-body model is better.
- (b) Difference in collision (Tasks 1, 2) or arm-contact (Task 3) AUPRC.
- (c) Balanced accuracy of the full-body model on matched pairs. EEF models are at 0.5 by construction.
- Blue: numeric. Orange: image. Bars: 95% CI.

## 4.1 Task 1: push with an obstacle (76 test scene pairs)

**Table 4.1 – Hypotheses, Task 1.**

| Hypothesis | Numeric | Image |
|---|---|---|
| H1: EEF not worse (Task A) | **supported** | **supported** |
| H2: collision AUPRC, Full − EEF | **supported**, +0.028 [+0.009, +0.047] | **supported**, +0.050 [+0.025, +0.074] |
| H3: image improves mask IoU | **not supported** | – |
| H4: lower collision rate and regret | not supported | not supported |
| H5: balanced accuracy | **supported**, 0.842 [0.785, 0.893] | **supported**, 0.719 [0.638, 0.799] |

**Table 4.2 – Main metrics, Task 1.**

| Metric | EEF-Num | Full-Num | EEF-Img | Full-Img |
|---|---|---|---|---|
| Final position error, Task A (mm) | **6.5** | 10.3 | 10.1 | 14.2 |
| Collision AUPRC, Task B | 0.796 | 0.824 | 0.777 | **0.828** |
| Mask IoU, Task A | **0.853** | 0.815 | 0.825 | 0.794 |
| Success rate of the selected candidate, Task B | **0.950** | 0.932 | 0.921 | 0.903 |
| Matched-pair accuracy (unbalanced) | 0.500 | **0.883** | 0.500 | 0.798 |

**H1.** Where the arm does not touch anything, the EEF models are not only within the margin but better.

- The position error is about 4 mm lower for both formats: −3.8 mm [−4.1, −3.5] numeric, −4.1 mm [−4.5, −3.7] image.

**H2 and H5.** The full-body models predict collisions better and distinguish matched pairs. Both effects pass the Holm correction for both formats.

**H3.** The image models have *lower* mask IoU than the numeric ones, by 0.021 to 0.029 with every CI below 0. So H3 is not supported.

**H4.** Better collision prediction does not translate into better selections. Only 5.4% of goal-reaching candidates collide, which leaves little room for a selection effect (a floor effect).

![Figure 4.2](fig/fig_h5_bias.png)

**Figure 4.2 – Branch bias in H5.**
- (a) Accuracy on pairs where the branch-0 or branch-1 candidate collides (test).
- (b) Task 2, exploratory: balanced accuracy when the decision threshold is re-centred on the validation set.

**Branch bias.** The full-body models are biased towards the branch that collides more often in training (Figure 4.2a).

- In Task 1, the image model is at chance (0.500) on pairs where the wrist-down side collides.
- On a separately generated H5 evaluation set (126 scene pairs, with more wrist-down collisions), balanced accuracy is 0.747 (numeric) and 0.603 (image).

## 4.2 Task 2: shelf placement (45 test scene pairs)

**Data.** Of 1131 matched pairs:

- 60 stop only on shoulder A;
- 188 stop only on shoulder B;
- 676 stop on both;
- 207 pass on both.

**Table 4.3 – Hypotheses, Task 2.**

| Hypothesis | Numeric | Image |
|---|---|---|
| **H5**: balanced accuracy | **supported**, 0.900 [0.750, 0.986] | **supported**, 0.623 [0.541, 0.707] |
| **H2**: protective-stop AUPRC, Full − EEF | **supported**, +0.034 [+0.005, +0.071] | not supported, −0.009 [−0.023, +0.006] |
| H1 (reported) | inconclusive | inconclusive |

**H5 and H2.** H5 replicates for both formats. H2 holds for numeric only.

- The EEF models already reach a stop AUPRC of about 0.88, because the gripper path alone determines most stops. This leaves little room for a gap.

**Exploratory analyses** (not part of the verdicts):

- **Compartment tightness.** Splitting by tightness into thirds (clearance = width / 2 − |offset|) shows no clear trend. The tight third stops in about 90% of cases, so AUPRC is near its ceiling for both models.
- **Image-model bias.** The image model ranks the two candidates of a pair correctly (AUROC 0.86), but its outputs are shifted by +0.09 towards shoulder B. Re-centring the threshold on validation raises its test balanced accuracy from 0.62 to 0.79 (Figure 4.2b).

## 4.3 Task 3: forearm pushing (45 test scene pairs)

**Data.** Of 765 matched pairs:

- 157 have contact only on shoulder A;
- 149 have contact only on shoulder B;
- 459 have no contact;
- none have contact on both.

A pushed box tips over and moves about 0.2 m.

**Table 4.4 – Hypotheses, Task 3.**

| Hypothesis | Numeric | Image |
|---|---|---|
| **H1′**: box position error, EEF − Full | **supported**, 35.6 → 25.1 mm, +10.5 [+3.3, +18.6], Holm p = 0.006 | **supported**, 35.0 → 27.1 mm, +7.9 [+1.6, +15.7], Holm p = 0.012 |
| **H5**: balanced accuracy | **supported**, 1.000 | **supported**, 1.000 |
| H2 (reported): arm-contact AUPRC, Full − EEF | +0.446 [+0.399, +0.497] | +0.426 [+0.333, +0.506] |

**The H1 effect reverses** (Figure 4.1a). When the arm moves the object, the full-body models predict the object's final position better in both formats.

- On validation, restricted to pairs where only one candidate touches the box, the error is about 100 mm for EEF and 63 mm for Full.

**H5 = 1.000 needs a caveat.** In this task, which shoulder touches is fully determined by which side of the path the box stands on: shoulder A whenever it is on the right, B whenever it is on the left (306 of 306 discordant pairs). A full-body model only has to learn this rule, so the perfect score reflects an easy discrimination rather than a strong model. The EEF models still cannot exceed 0.5.

## 4.4 Summary across tasks

| | Task 1 | Task 2 | Task 3 |
|---|---|---|---|
| Object position: Full better? | no (EEF better by ~4 mm) | no (n.s.) | **yes** (8–11 mm) |
| Collision/contact AUPRC: Full better? | yes (+0.03 / +0.05) | numeric only (+0.03) | **yes** (+0.43 / +0.45) |
| Matched pairs (H5) | yes | yes | yes (trivially separable) |

The advantage of the full-body representation grows with how much the outcome depends on the arm configuration. It is:

- absent for object position when the arm does not touch the object (Tasks 1 and 2);
- small for unintended collisions (Tasks 1 and 2);
- large when the arm is the tool (Task 3).


## 4.5 Supplementary analysis: time sampling of the action (exploratory)

*Source: `Docs/metrics_table/metrics_sampling.md` (protocol addendum 14). Test split, used once per setting; mean of 5 seeds. These results do not change the hypothesis judgments above.*

All models of all tasks were retrained with the planned motion sampled at 1 snapshot per second, 25 evenly spaced snapshots (≈ 2–3 per second in Task 1, ≈ 7 per second in Tasks 2 and 3), and 10 per second.

**Table 4.5 – Matched pairs (H5), balanced accuracy of the full-body models [95% CI where the judgment changes].**

| Task | Format | 1 per second | 25 evenly spaced | 10 per second |
|---|---|---|---|---|
| 1 | Num | 0.777 | 0.842 | 0.826 |
| 1 | Img | 0.723 | 0.719 | 0.750 |
| 2 | Num | 0.915 | 0.900 | 0.900 |
| 2 | Img | 0.577 [0.490, 0.629] | 0.623 [0.541, 0.707] | 0.600 [0.500, 0.643] |
| 3 | Num | 1.000 | 1.000 | 1.000 |
| 3 | Img | 1.000 | 1.000 | 0.992 |

- H5 holds in every setting except the Task 2 image model at 1 and 10 per second, where the lower CI bound reaches 0.5.
- For collision prediction, full-body models stay above end-effector models in Tasks 1 and 3 in every setting, and the four models stay close in Task 2 (Figure 4.5; `Docs/figures_simple/fig_sampling.pdf`).
- In no setting and no task are the image models clearly better than the numeric models.

## 4.6 Supplementary analysis: CNN architecture (exploratory)

*Source: `Docs/encoder_fix/results_cnn_cmp/compare.md` (protocol addenda 15–16). Task 1 only. Evaluated on the separate H5 evaluation set (126 scene pairs) and the validation set, **not** on the test split; values therefore differ from Table 4.1 (test).*

**Table 4.6 – H5 balanced accuracy for alternative architectures (mean of 5 seeds).**

| Model | Change from the main model | H5 set | Difference [95% CI] | Validation |
|---|---|---|---|---|
| Full-Img, main | — (custom 5-layer CNN, late fusion) | 0.603 | — | 0.740 |
| Full-Img | ResNet-18 encoder | 0.644 | +0.041 [+0.007, +0.074] | 0.799 |
| Full-Img | early fusion (no goal map) | 0.719 | +0.116 [+0.080, +0.157] | 0.839 |
| Full-Img | **mid fusion** | **0.845** | **+0.242 [+0.191, +0.300]** | **0.930** |
| Full-Num, main | — | 0.747 | — | 0.836 |
| Full-Num | ResNet-18 scene encoder | 0.602 | −0.145 [−0.190, −0.102] | 0.761 |
| Full-Num | mid fusion (tiled vector) | 0.775 | +0.028 [+0.001, +0.054] | 0.788 |

- Differences for the image models are relative to the main image model (Holm-corrected p ≤ 0.017 for all three); for the numeric models relative to the main numeric model.
- Under the same (mid) fusion, the image model is better than the numeric model: difference 0.070 [0.033, 0.106] on the H5 set, 0.141 [0.076, 0.217] on validation.
- The full-body advantage in collision AUPRC (validation) is kept under mid fusion: +0.050 with late fusion, +0.059 with mid fusion (descriptive).
- The training-free depth rule (§3.9) reaches 0.887 on the test pairs and 0.895 on the H5 set, against 0.719 and 0.603 for the main image model.

## 4.7 Real-robot check (Task 1, exploratory)

*Draft, 2026-12-17. Lab sessions on 2026-12-15 and 2026-12-16. Not part of the pre-registered hypotheses; seven pushes on four layouts are a demonstration, not a statistical test. Sources: `Docs/real_robot/lab_results_20261216_ja.md`, `Docs/real_robot/measured_20261216/`.*

**Calibration check.** The robot picked up and put back all four red cubes detected by the camera. The fingertip marks for placing the objects had no measurable error in the robot's own kinematics (< 0.1 mm). After placement, the camera found the box 5–8 mm from its planned position, almost always 5 mm too close to the camera, and the cylinder 10–15 mm off, always in the same direction. We read these offsets mainly as measurement bias of the camera; the depth correction of §3.10 removes only part of it.

**Which pushes ran.** We ran four layouts (01, 03, 05, 07), each with its two matched candidates (wrist down and wrist up; Table 4.7a).

**Table 4.7a – Real pushes.**

| Layout | Wrist down (arm misses the cylinder in simulation) | Wrist up (arm hits the cylinder in simulation) |
|---|---|---|
| 01 | ran (5 runs) | ran; the forearm hits the cylinder from the side, 36 cm above the table |
| 03 | ran | **protective stop** (twice, at 30% and 10% speed); the arm presses down on the cylinder top (contact 39 cm above the table; the contact normal points mostly downward, vertical component −0.76) |
| 05 | ran | ran; side hit, 36 cm |
| 07 | ran | ran; side hit, 30 cm |

- **Side hits run, top hits stop.** All three pushes in which the arm hits the cylinder from the side ran to the end. The one in which the arm presses down on the cylinder triggered the robot's protective stop, also at 10% speed, and the box did not move. Both stopped runs are excluded from the comparison below.
- **The real cylinder is more stable than the simulated one.** In layout 07 (wrist up), the simulated cylinder fell and slid about 29 cm. The real one was pushed about 4 cm, tilted, and stood up again. In layouts 01 and 05 it was pushed about 4–6 cm and stayed upright.
- The other four layouts (02, 04, 06, 08) were not run. In simulation, most of their planned pushes hit the cylinder from above and would be expected to stop in the same way.

**Repeatability.** Layout 01 (wrist down) was pushed five times: three times on 2026-12-15 and twice on 2026-12-16, the last two on the same tape marks. The five final positions lie within 16 mm of each other (root-mean-square distance to their mean 5.7 mm); the two runs on the same marks differ by 12 mm. A push-to-push spread of about 1 cm is therefore part of the real outcome, independent of any model.

**Friction.** Comparing the 11 valid real final positions with the simulation at μ = 0.25, 0.40 and 0.55 gives RMS distances of 12.3, 16.5 and 21.4 mm. The lowest value tested, μ ≈ 0.25, fits best; the true friction may be lower still.

**Model predictions vs. real.** Table 4.7b compares the real final box position (mean of the runs) with the simulator and with the models. The frozen pre-lab models are the main result, because their predictions were fixed before any real push (§3.10). Models retrained on more lab-geometry data are shown for comparison.

**Table 4.7b – Distance between real and predicted final box position (mm), mean over the seven valid pushes.**

| Prediction | Sim (μ = 0.40) | EEF-Img | EEF-Num | Full-Img | Full-Num |
|---|---|---|---|---|---|
| Frozen pre-lab models (141 pairs) | 11.7 | 12.8 | **10.8** | 12.3 | 16.6 |
| Retrained, 190 pairs | 11.7 | 14.2 | 14.2 | 15.2 | 19.7 |
| Retrained, 339 pairs | 11.7 | 16.8 | 10.9 | 14.5 | 11.8 |

*Model predictions are the mean over 5 seeds. Per push, the errors range from 0.4 to 29 mm (`real_vs_pred.md` in each results folder).*

- **The models are about as close as the simulator.** All models are 11–20 mm from the real outcome, against 11.7 mm for the simulator itself. The models imitate the simulator, so most of the error comes from the gap between simulation and reality, not from the models.
- **More simulated data did not bring the models closer to reality.** On simulated validation data, retraining on 339 instead of 141 pairs lowered the position error of every model (for example EEF-Num 9.4 → 8.0 mm, Full-Num 14.6 → 10.9 mm). Against the real pushes, there was no consistent gain.
- **The differences between the models are not interpretable here.** They are of the same size as the real push-to-push spread (about 1 cm), and they rest on seven pushes.
- **The matched-pair contrast could not be tested on the real robot.** It would require both candidates of a pair to run and to give different outcomes. In the three pairs where both ran, the box ended 1 mm (layout 05), 8 mm (layout 07) and 18 mm (layout 01) apart on the two branches. These differences are within or close to the push-to-push spread, so the real outcome did not clearly depend on which arm configuration was used.
