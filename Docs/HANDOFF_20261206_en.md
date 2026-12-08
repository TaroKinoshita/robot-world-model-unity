# Handoff for a new Claude session (2026-12-06)

*Read this first. It explains the project from the beginning, what is finished, what is left, how the student wants to be helped, and which file to open for each topic. All numbers here are copied from repository files; the file is named next to each number. When this note and a source file disagree, trust the source file and tell the student.*

*Earlier handoffs (Japanese): `Docs/HANDOFF_20261130_ja.md` (roadmap as of 11/30), `Docs/progress_20261122_ja.md`, `Docs/progress_20261123_ja.md`. The long full-history handoff is `Docs/THESIS_HANDOFF.md` (October onward; still correct for the simulation and data pipeline).*

---

## 0. Ground rules (read before doing anything)

### 0.1 The student's understanding comes first
- Meeting on 2026-11-24 with the supervisor (**Rekha**): generative AI is fully allowed, including help writing the thesis. **But if the student cannot explain their own project, the grade is 0.** Learning from the project is what she values most.
- In that meeting the student could not immediately answer "what CNN architecture do you use?", and Rekha flagged it as a problem.
- Grading: process 30% / thesis 40% / defense 30%. **Thesis deadline 2027-01-15 (Osiris). Defense 2027-01-18 to 01-29.**
- So: do not just hand over finished text, slides or code. Explain, then **check with questions** (quiz style: one question at a time, the student answers in their own words, you say what is right and what is missing, and you ask the missed ones again later).
- When explaining any part, always cover **the technical choice: the options, what was chosen, and why**, citing Docs or papers. If the Docs record no reason, say so and ask the student; never invent a reason.
- Memory files with these rules: `C:\Users\kinos\.claude\projects\C--UnityProjects-PerceptionTestHDRP\memory\supervisor-genai-and-understanding.md`, `...\memory\explain-technical-choices.md`.

### 0.2 How to talk to the student
- **Explanations in Japanese, plain and simple.** Avoid jargon or explain it immediately. The student often asks "what does this mean?" and expects a short, concrete answer, not a survey.
- The student gets frustrated by vague, over-long, or abrupt explanations, and by being contradicted without evidence. Give the conclusion first, then the reason, then the source.
- Slides and thesis text are in **English** (supervisor reads English). Notes for the student are in Japanese.

### 0.3 Scientific honesty rules (the student and the supervisor both care)
- **Pre-registration**: every experiment's hypotheses and decision rules are written in `Docs/encoder_fix/protocol.md` *before* running it, and committed. The test set is used **once** per condition. The main judgments H1–H5 are never changed after the fact.
- Any new experiment is **exploratory**: evaluate on val and the separate H5 evaluation set only, never on test, and report it as supplementary.
- Do not overclaim. Say "likely / we think / not yet tested" where that is the truth. Several earlier overclaims had to be corrected (see §9).
- Commit or push only when the student asks. Current branch: `todo6-ur5e`. The working tree was clean at the last check (last commit `0f131c3`, 2026-12-02).

---

## 1. The research in one page

### 1.1 Question
A **world model** here = a model that predicts what will happen *before* the robot moves, given a planned motion (the "action"). Main question: **how much of the robot should the action show the model?**
- **Scope** (main question): end-effector (hand / gripper) only **vs** whole arm.
- **Format** (secondary question): numbers **vs** pictures (rendered images of the robot).
- 2 × 2 = **4 models**, identical except for the part that reads the action.

Why it matters: two motions can have the same hand path but a different elbow (different inverse-kinematics solution). Then the hand-only description is identical, but the arm may hit something in one and not the other.

### 1.2 Thesis title (working)
"How Much of the Robot Should a World Model See? Comparing End-Effector and Full-Body Action Representations for Robot–Object Prediction and Planning" (`Docs/THESIS_HANDOFF.md` §2.1, `Docs/report_20261108/progress_en.md`). Not confirmed as the registered title. Note: "Planning" is weak because H4 (planning) was not supported and only tested in Task 1 — the student may want to reconsider.

### 1.3 Three tasks (Unity physics simulation, UR5e robot, one fixed camera)
| | Task | "Hit" (output 1) | "Success" (output 3) | Arm contact |
|---|---|---|---|---|
| Task 1 | Push a box; a cylinder may be beside the path (scene A = no cylinder, scene B = with cylinder) | arm hits the cylinder | box reaches the goal | unintended |
| Task 2 | Place a held apple into a basket inside a shelf compartment; the robot stops if the arm touches the shelf | arm touches the shelf → robot stops | apple lands in the basket | unintended (stop) |
| Task 3 | Push a tall box with the forearm | forearm touches the box | box tips over (≥ 30°) | intended |

Details: `Docs/THESIS_HANDOFF.md`, `Docs/task2/design_memo.md`, `Docs/task3/design_memo.md`, `Docs/thesis_prep/09_unity_project_from_zero_ja.md` (how the Unity pipeline was built, step by step, with reasons).

### 1.4 Matched pairs and H5
A **matched pair** = two planned motions whose hand paths are the same (difference < 0.15 mm) but whose arm shapes (IK branches) differ. A hand-only model receives literally the same input twice. **H5** = among pairs where exactly one of the two hits, can the model tell which one hits? Metric: balanced accuracy (0.5 = guessing).
- Task 1 pairs differ by wrist up / wrist down; Task 2 pairs by shoulder left / right (see `Docs/task2/design_memo.md`).

### 1.5 Model: inputs → outputs
- **Input 1**: the scene before moving — colour (RGB) + depth image, 128×128, with the robot removed. Given **once**.
- **Input 2**: the goal — **numbers** (goal x, z on the table and its u, v position in the image). Given once.
- **Input 3**: the planned motion — the **only input with time in it** (snapshots of the plan). This is the only thing that differs between the 4 models.
  - Pictures: per snapshot, the robot's silhouette (mask) + depth, rendered from the same camera. Hand-only pictures draw only the gripper; whole-arm pictures draw the whole arm.
  - Numbers: hand = 7 per snapshot (position 3 + rotation quaternion 4); whole arm = 69 per snapshot (6 joint angles + position and rotation of 9 points on the arm).
- **Outputs** (one prediction of the **final** state, not the trajectory): probability of a hit, final object position (x, y, z), probability of success, final object mask, contact point.
- Labels come from actually running the motion in the Unity physics simulation.
- In Task 1 scenes without the cylinder, the hit label is undefined (−1) and is not trained or scored. Task 2 and 3 store each physical run twice (A and B rows); the hit label is only on the B row. So "number of cases" in some tables is doubled — count physical runs, matched pairs and scenes separately in the Methods chapter.

### 1.6 The CNN (production model) — the student must be able to explain this
- A **small custom CNN trained from scratch** (no pretraining). Code: `Learning/wm_encoder_study.py` (`SSImgEnc`, `StudyWM`), `Learning/wm_smoke_train.py` (`conv`, `NumEnc`).
- Image encoder: CoordConv (add x, y coordinate channels) → 5 conv layers (3×3, GroupNorm, SiLU; 128 → 32 px) → **spatial softmax** (expected x, y of each of 64 feature maps + mean) → linear → 128-d. This is the Levine et al. 2016 style.
- Numeric action encoder: 1D CNN, 3 layers, masked mean → 128-d. Goal: small MLP → 128-d. Trunk: concatenate the three 128-d vectors → MLP (256, 256) → heads. Mask decoder: 8×8 → 128×128 upsampling.
- **Late fusion**: the scene and the action are read by separate encoders and joined only as vectors at the end.
- Parameter counts: image ≈ 1.87 M, numeric ≈ 1.72 M (`Docs/encoder_fix/results_cnn_cmp/compare.md`).
- Training: AdamW, lr 3e-4 (pictures) / 1e-3 (numbers), batch 16, max 40 epochs (Task 1) or 100 (Tasks 2–3), cosine, early stopping on val loss (patience 8), 5 seeds.
- **Why this design** (the student's defense answer; full story in `Docs/thesis_prep/05_why_custom_cnn_ja.md`, `06_model_architecture_ja.md`, `10_week13_report_ja.md` part 1):
  1. Fair comparison: only the action representation should differ, so all other parts are identical, small, and trained from scratch. ImageNet weights would give pictures outside knowledge.
  2. Inputs are not photos (4-channel scene, 50-channel action stacks), so ImageNet weights do not fit.
  3. Shallow CNNs trained from scratch can be enough (Hansen et al. 2023; counterpoint Parisi et al. 2022).
  4. Position matters (arm / box / cylinder geometry) → spatial softmax + CoordConv, which also reduced overfitting in practice (protocol addendum 5).
  5. Data and compute: 358 training scene pairs; laptop GPU (8 GB).
  6. The supervisor asked (≈ 10/27) for all-CNN encoders based on prior work (protocol addendum 3). Encoder candidates (CNN, attention, GRU, Transformer) had first been compared with the same rule for both formats (`Docs/encoder_fix/report.md`).

---

## 2. Pipeline and data (where things are)

- Unity project: `C:\UnityProjects\PerceptionTestHDRP` (scene `OutdoorsScene`). Episode recorders write per-scene folders under `Episodes/`. Note: Unity's `Library` folder was deleted to save space; the next Unity open will rebuild it (slow).
- Production datasets: Task 1 `Episodes/_main_v1` + `_main_v2` → cache `Episodes/_main_v1v2/_cache/wm_128x25.h5` (+ `_splits.json`; train 358 / val 77 / test 76 scene pairs). Task 2 `Episodes/_task2_v1/_cache/`, Task 3 `Episodes/_task3_v1/_cache/`. Separate H5 evaluation set (Task 1): `Episodes/_h5_v1/_cache/wm_128x25.h5` (126 scene pairs).
- Alternative time-sampling caches: `wm_128xhz10.h5`, `wm_128xhz1.h5` in the same cache folders (built by `Learning/wm_cache_resample.py` from re-rendered images; re-rendering by `Assets/Scripts/ActionRerenderer.cs`, verified pixel-identical at 25 frames with `Learning/wm_rerender.py`).
- Training / evaluation scripts: `Learning/wm_encoder_study.py` (`sweep --plan ...`), `Learning/wm_predict.py` (predictions with saved weights), `Learning/wm_test_judge.py` (H1–H5 judgments; env `WMJ_RUNS`, `WMJ_CACHE`, `WMJ_TAG`), `Learning/wm_metrics_table.py`, `Learning/wm_sampling_table.py`, `Learning/wm_cnn_compare.py`, `Learning/wm_h5_deep.py`.
- Results folders: `Docs/encoder_fix/results_main_v1v2_ckpt/` (Task 1 production), `results_t2/`, `results_t3/`, `results_*_hz10`, `results_*_hz1`, `results_cnn_cmp/`, `results_fused_ss5/`. Model weights (`models/*.pt`) are git-ignored but on disk.

---

## 3. Hypotheses and production results (test set, used once)

Pre-registered in `Docs/encoder_fix/protocol.md` (addenda 1–13). Judgments: `Docs/encoder_fix/results_main_v1v2_ckpt/test_judgement.md`, `results_t2/test_judgement.md`, `results_t3/test_judgement.md`. Summary in `Docs/progress_20261122_ja.md` §3.

| | Prediction | Result |
|---|---|---|
| H1 | Where the arm doesn't matter, hand only is enough | Task 1: supported (hand ~4 mm better in position). Task 3: the reversed H1′ (whole arm 8–11 mm better) supported. Task 2: inconclusive |
| H2 | Hit prediction is better with the whole arm | Tasks 1, 3: supported. Task 2: numbers only (+0.034) |
| H3 | Pictures give better final-mask IoU than numbers | Not supported |
| H4 | With the whole arm, the chosen trajectory is safer | Not supported (Task 1 only; little room: only 5.4% of goal-reaching candidates collide) |
| H5 | Whole arm can tell matched pairs apart | Supported in all tasks. Task 1: numbers 0.842, pictures 0.719. Task 2: 0.900 / 0.623. Task 3: 1.000 / 1.000 (easy: the box side decides it) |

Note on timing honesty: hypotheses were written before data generation, but the H5 **metric** (balanced accuracy) was fixed after looking at val and the H5 set, before test (addenda 7–8). Write it this way in Methods.

**One-line answer of the thesis**: the value of showing the whole arm grows with how much the outcome depends on the arm (large in Tasks 1 and 3, about none in Task 2), and the direction is the same for numbers and pictures.

### 3.1 Metrics table for all tasks (supervisor's request)
`Docs/metrics_table/metrics_all_tasks.md` / `.json` (script `Learning/wm_metrics_table.py`): accuracy, precision, recall, F1, confusion matrix, and an "always says hit" baseline row.
- **Pitfall**: Task 2 has 74% positives, so the always-"hit" baseline gets F1 0.85 — the same as the models. On slides the main number was switched to **balanced accuracy** (0.5 = guessing in every task), with F1/accuracy/precision/recall kept in small text. Hit prediction, balanced accuracy, test, 5 seeds, 25 evenly spaced snapshots:

| | Hand num | Whole num | Hand pic | Whole pic | Always "hit" |
|---|---|---|---|---|---|
| Task 1 | 0.80 | 0.87 | 0.76 | 0.84 | 0.50 |
| Task 2 | 0.70 | 0.73 | 0.67 | 0.69 | 0.50 |
| Task 3 | 0.55 | 0.88 | 0.54 | 0.78 | 0.50 |

- This choice of headline metric was made after seeing results (presentation choice). The pre-registered hit test H2 uses **AUPRC**. Say so if asked.

---

## 4. Supplementary analyses (all exploratory; H1–H5 unchanged)

### 4.1 Time sampling of the action (protocol addendum 14)
- Three settings, every model retrained, test used once each: 1 per second; 25 evenly spaced (≈ 2–3 per second in Task 1, ≈ 7 per second in Tasks 2–3 because motions differ in length); 10 per second (arm moves < 4 cm between snapshots).
- **Conclusion unchanged in all three.** Pictures were equal to or below numbers in every setting, never clearly better. Task 3's F1 bump at 25 is within seed spread.
- **Do not call 25 evenly spaced the "main" setting** — the student has not decided which setting the thesis presents as primary. The honest reason for 25: chosen earlier to fit GPU memory (99 frames ran out of 8 GB), not derived from the task.
- Files: `Docs/metrics_table/metrics_sampling.md`, `Learning/wm_sampling_table.py`, figures `Docs/figures_simple/`, execution record at the end of addendum 14 (Task 1 trained on RunPod because the 10 Hz image model needs 40–50 GB RAM).

### 4.2 Why pictures lost to numbers (the supervisor's main concern)
- Not "worse overall": in Task 1 the ranking of risky motions (AUPRC) was equal (pictures 0.828, numbers 0.824). The gap was in H5 (0.719 vs 0.842), especially when the wrist-down arm is the one that hits (0.500 vs 0.938 on the other side).
- **Training-free rule** using only the model's own input images: find the cylinder by colour (B − max(R, G) > 25, threshold fixed on train; matches the true cylinder mask at IoU 0.97), overlay each arm, compare **arm depth − cylinder depth** at overlapping pixels; smaller gap = hits. Same question and same pairs as H5. Result: **test 0.887, val 0.914** (`Docs/analysis_20261123/depth_rule_single_image.md`, `Learning/wm_img_depth_rule_single.py`). → the answer is in the input; the model doesn't fully use it.
- Both models learned a bias toward the wrist-up arm (numbers +0.31, pictures +0.35); removing it narrows but does not close the gap (`Docs/analysis_20261123/rank_vs_pair_val.md`).
- Important when explaining: the model **does** receive depth. "A photo flattens depth" is true for the colour picture on a slide, not for the model input. The rule uses depth images directly; we do not know what the learned model uses internally.
- Notes: `Docs/thesis_prep/02_why_image_loses_ja.md`, external review request `03_review_request_image_vs_numeric.md`.

### 4.3 CNN architecture comparison (protocol addenda 15–16, done 2026-11-30) — the supervisor's feedback (b)
Literature first (`Docs/thesis_prep/04_cnn_comparison_ja.md`, checked against paper text): Levine 2016 (3 conv + spatial softmax, late), Agrawal 2016 (AlexNet first 5 layers, late), Finn 2016 (ConvLSTM, action tiled into the feature map, mid), **Khansari 2020** (separate towers merged at 32×32 feature maps, **mid fusion** — an older note wrongly said early fusion), Zeng 2020 Transporter (43-layer ResNet, pixel-aligned), Ganapathi 2022 (26-layer ResNet, late), Chi 2023 / Mandlekar 2021 (ResNet-18 from scratch, GroupNorm).

Experiments: Task 1, whole-arm pictures, change one thing at a time, 5 seeds, primary metric = H5 balanced accuracy on the **H5 evaluation set** (126 scene pairs), paired bootstrap 95% CI vs production, Holm correction. Test not used. Results (`Docs/encoder_fix/results_cnn_cmp/compare.md`, `summary.md`, `fig_h5_balanced.png`):

| Design | H5 set balanced | vs production [95% CI] | val |
|---|---|---|---|
| ① production (custom 5-layer, late) | 0.603 | — | 0.740 |
| ② ResNet-18 (late) | 0.644 | +0.041 [+0.007, +0.074] | 0.799 |
| ④ early fusion, no goal heatmap | 0.719 | +0.116 [+0.080, +0.157] | 0.839 |
| ③ **mid fusion** (Khansari / Finn style) | **0.845** | **+0.242 [+0.191, +0.300]** | **0.930** |
| numbers production (late) | 0.747 | — | 0.836 |
| ⑦ numbers, mid fusion (tiled) | 0.775 | +0.028 vs numbers [+0.001, +0.054] | 0.788 |
| ⑥ numbers, ResNet-18 scene | 0.602 | −0.145 vs numbers | 0.761 |

- ⑦ − ③ (same fusion, numbers − pictures): H5 set −0.070 [−0.106, −0.033], val −0.141. **With the same fusion, pictures beat numbers.**
- ⑧ hand-only pictures with mid fusion: whole-arm advantage in hit AUPRC kept (late +0.050, mid +0.059, val, descriptive).
- Take-aways: depth of the CNN barely helps; **where the action is fused matters**; last week's "pictures lose" was likely mostly due to late fusion. ⑤ (ResNet-18 + mid) was not run.
- Limits: exploratory, H5 set (not test), addendum 16 was decided after seeing addendum 15, Task 1 only. **This conflicts in direction with production H3** (pictures did not beat numbers). How to write both is not yet decided (§6).
- Numbers from the H5 set (0.603 / 0.747) must not be mixed with test numbers (0.719 / 0.842) on one slide; label the data set.

### 4.4 Core paper (supervisor's feedback 3)
- Chosen: **Ganapathi et al. 2022, Implicit Kinematic Policies (IKP), ICRA** — joint vs Cartesian (end-effector) action spaces vs both. Table I (3 seeds): sweeping (hand task) Cartesian 79.4 / joints 44.3 / both 85.9; flipping (elbow task) Cartesian 38.6 / joints 98.4 / both 97.5. Same question as H1/H2/H4/H5; UR5e in real experiments; late fusion with a 26-layer ResNet. Second paper: **Khansari et al. 2020** (action as image, source of mid fusion and of H3).
- Notes: `Docs/thesis_prep/08_core_papers_ja.md`, `10_week13_report_ja.md` part 3. The student must be able to explain IKP in their own words (memory file).

---

## 5. Thesis status

- Drafts (English): `Docs/thesis/00_abstract.md` … `05_discussion.md` — **version of 11/15**; production results are in, addenda 14–16 are not.
- **Writing map: `Docs/THESIS_WRITING_MAP_ja.md`** (read this before writing). It lists, per chapter, the source files, and what is outdated:
  - `02_related_work.md` line ~30: Khansari described as early fusion → wrong, it is mid fusion.
  - `03_methods.md` §3.5: missing spatial softmax / CoordConv and their sources (Levine 2016, Liu 2018), and why a custom CNN.
  - `04_results.md`: no section for time sampling (14) or CNN comparison (15–16).
  - `05_discussion.md` §5.3: stops at early fusion +0.08; add mid fusion 0.603 → 0.845, the no-goal control, numbers-mid 0.775, and the H3 conflict.
  - `05_discussion.md` §5.5 limits: add the CNN-comparison limits.
- Template chapters (course template): Abstract (~250 words), Introduction, Background (optional), Methods, Results, Discussion, Acknowledgments, Data and source code, Bibliography, Appendix. First page: name, student number, assessors. References APA or IEEE (student to choose). Figures: vector, 11 pt, A4 width.
- The student plans to write the Introduction themselves. Prep: `Docs/thesis_prep/01_research_planner_ja.md`.

---

## 6. Decisions still open (ask the student / Rekha)

1. **How to present H3**: production says pictures did not beat numbers; the exploratory CNN comparison says with mid fusion pictures win. Proposed: keep production judgments as they are; discuss the CNN comparison as showing the limit of late fusion. Results chapter vs Discussion chapter — undecided.
2. Which time-sampling setting is presented as primary (do not assume 25).
3. Whether experiments are now frozen (the writing map says all experiments are done; confirm with the student).
4. Reference style (APA / IEEE); whether to have a Background chapter; final title (the "Planning" part).

---

## 7. Roadmap from here

| Phase | Dates (target) | What | Status |
|---|---|---|---|
| 0 | done 11/30 | Explain own model (notes 05, 06, 09) | notes written; **keep quizzing** the student |
| 1 | done 11/30 | CNN comparison (addenda 15–16) | done |
| 2 | done 11/30–12/2 | Core paper (IKP) | chosen and summarised; student must be able to explain it |
| 3 | now → ~01/05 | **Write the thesis**: Methods → Results (incl. supplementary 14–16) → Discussion → Introduction (student) → Abstract. Show chapters to Rekha weekly (expect slower replies over Christmas) | not started beyond the 11/15 drafts |
| 4 | 01/05 → 01/15 | Revise, figures, references, cover page; submit on Osiris 01/15 | — |
| 5 | 01/15 → defense | Defense slides and Q&A practice | — |

Suggested next steps for the new session:
1. Ask the student what happened after 12/02 (was there a week-14 meeting? any new feedback?). This note has no record after 12/02.
2. Quiz the student on: the CNN (what / why), inputs and outputs, H5, the training-free rule, the CNN comparison result, IKP. Use `10_week13_report_ja.md` as the answer key.
3. Start updating `Docs/thesis/03_methods.md` with the student, following `THESIS_WRITING_MAP_ja.md`.

---

## 8. Housekeeping / loose ends
- Week-13 slide deck from 11/23–11/24 (6 slides): claude.ai artifact `https://claude.ai/artifact/6MHiun5NJpbeEzofSGDBQT` (private). Images: `Docs/slides_week13/img/`, script `Learning/fig_slides.py`. A later "Week 13 progressV11.pdf" is mentioned in `10_week13_report_ja.md` (location not recorded here).
- RunPod: confirm with the student that the pod was terminated and no storage is billed. A pod-only SSH key `~/.ssh/runpod_ed25519` (no passphrase) may still exist; delete it only after asking.
- Re-render outputs `actions_rerender/` inside each episode folder (~8.8 GB) are kept; regenerating takes ~3 h in Unity. Ask before deleting.

---

## 9. Lessons from the previous session (things the student corrected)
- Don't label 25 evenly spaced as "main"; give each sampling setting its reason (1/s coarse; 25 = same count per task, fits GPU memory; 10/s = < 4 cm between snapshots). For 25, say "2–3 per s (Task 1), ≈7 per s (Tasks 2–3)", never "2–3 per s" for all tasks.
- Don't headline F1 in tables that mix tasks with different positive rates; explain why "always hit" scores F1 0.85 in Task 2.
- "Pictures never overtake numbers" was too strong; correct phrasing: equal to or below, never clearly better (in production late fusion).
- "Pictures are worse" was too strong; ranking was equal in Task 1, the gap is in matched pairs.
- Don't say the model lacks depth; it gets depth images. Say it doesn't fully use them; most likely the comparison across separately encoded scene and arm is the weak point (supported by the mid-fusion result).
- Slides: remove obvious filler text; keep context short but present; prefer real images from the data over sketches; mark which data set (test vs H5 set) each number comes from; check layout (nothing below the bottom margin).
- When a simple rule beats the model, be ready for "then why learn at all?": the rule answers one narrow question with hand-coded knowledge (blue cylinder), cannot predict position or success, and was a diagnostic, not a competitor.

---

## 10. Environment
- Windows 11; Python 3.11 (`py -3.11`); PyTorch 2.5.1+cu121; RTX 4060 Laptop (8 GB); RAM 32 GB.
- Scripts that print Japanese need `PYTHONIOENCODING=utf-8`.
- Bash (Git Bash) and PowerShell are both available.

## 11. File index (open these when needed)
| Topic | File |
|---|---|
| Pre-registration, all decisions and execution records | `Docs/encoder_fix/protocol.md` (§1–5, addenda 1–16) |
| Full project history (simulation, data, design) | `Docs/THESIS_HANDOFF.md` |
| Thesis writing map (what to update where) | `Docs/THESIS_WRITING_MAP_ja.md` |
| Latest detailed report (custom CNN, CNN comparison, core paper) | `Docs/thesis_prep/10_week13_report_ja.md` |
| Why a custom CNN / model internals / Unity from zero | `Docs/thesis_prep/05_*`, `06_*`, `09_*` |
| CNN literature comparison / experiment plan / core papers | `Docs/thesis_prep/04_*`, `07_*`, `08_*` |
| Pictures vs numbers explanation | `Docs/thesis_prep/02_why_image_loses_ja.md` |
| Metrics tables | `Docs/metrics_table/metrics_all_tasks.md`, `metrics_sampling.md` |
| CNN comparison results | `Docs/encoder_fix/results_cnn_cmp/summary.md`, `compare.md`, `fig_h5_balanced.png` |
| Training-free rule and pair analyses | `Docs/analysis_20261123/`, `Docs/analysis_20261111/` (the Khansari description in the 11/11 note is wrong) |
| Weekly progress | `Docs/progress_20261122_ja.md`, `Docs/progress_20261123_ja.md` |
| Thesis drafts | `Docs/thesis/00–05_*.md`, figures `Docs/thesis/fig/`, `Docs/figures_simple/` |
| Memory (student's preferences) | `C:\Users\kinos\.claude\projects\C--UnityProjects-PerceptionTestHDRP\memory\` |
