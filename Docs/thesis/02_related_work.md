# 2 Related Work

*Draft, 2026-11-15. Cosgun, iMaC, EA-WM and OSCAR were checked against arXiv on 2026-11-15; the three 2026 papers are preprints with no venue listed.*

## 2.1 Action-conditioned world models

**Video prediction.** Action-conditioned prediction of physical interaction was established by Finn et al. (2016), who condition a video-prediction model on robot actions. Agrawal et al. (2016) predict the outcome of pokes from image features concatenated with the action, the fusion scheme we use.

**Recent large models.** Recent work uses large world models for robot learning and evaluation:

- PlayWorld (Yin et al. 2026);
- World Action Planner (Zhang & Du 2026).

**Evaluation for decision-making.** Yu et al. (2026) show that a world model's prediction quality does not guarantee good decisions, which motivates our separate decision metrics (H4).

**Our focus.** Most of this work fixes the action interface: typically end-effector poses or joint commands. It studies the model rather than the interface. We hold the model fixed and vary only the action representation.

## 2.2 Action representations

**Action spaces in policy learning.** Ganapathi et al. (2022) compare joint and Cartesian action spaces with Implicit Kinematic Policies.

- **Result:** neither is best everywhere.
  - Joint actions win on bimanual box flipping, which relies on elbow contact (98.4% vs. 38.6%).
  - Cartesian actions win on sweeping (79.4% vs. 44.3%).
- **Their solution:** they combine the two through a differentiable kinematic chain.
- **Relation to our work:** their result motivates our hypotheses. Our three tasks transfer the question from policies to world models.

**Actions as images.** Several works render actions as images aligned with the camera:

- Khansari et al. (2020): a grasp drawn as an image in the camera's view (an "action image") improves grasp success over the same grasp given as a vector (84% vs. 53% on a real robot). The observation and the action image are read by separate convolutional towers and merged as 32 × 32 feature maps (mid fusion), not stacked at the input.
- Wang et al. (2025): visual action prompts for video generation.
- Kim et al. (2026): robot-factored world models.
- Alzayer et al. (2026): masked visual actions.

**Recent kinematic conditioning.** Video world models now condition on kinematics rendered into the image:

- iMaC (Wu et al. 2026) renders robot motion and contact images from the URDF and forward kinematics;
- EA-WM (Yang et al. 2026) lifts actions and kinematic states into the camera view;
- OSCAR (Wu & Gao 2026) conditions on rendered skeletons across embodiments.

These works show that giving the model the whole robot in image form helps large generative models. None of them isolates the effect of scope (end-effector vs. full body) with matched trajectories that share the same end-effector path. That is the contrast this thesis tests.

## 2.3 Whole-body and whole-arm manipulation

**The arm as a manipulator.** Whole-arm manipulation treats the whole arm, not only the gripper, as a manipulator:

- Salisbury (1987) introduced the idea.
- Eberman (1989) classified it into pushing, searching, enclosure and exclusion.
- More recent examples include forearm pushing for sorting objects (Cosgun et al. 2019) and contact-rich whole-arm control (e.g. TACTIC).

Our Task 3 is a pushing task in this sense.

**The arm as an obstacle.** In collision-aware motion generation, the whole arm matters as an obstacle:

- Fishman et al. (2022) train neural motion planners on procedurally generated environments, including cubbies, which they treat as harder than open tabletops. Our Task 2 follows this environment class.
- Redundancy-resolution and null-space methods (e.g. whole-body obstacle avoidance for 7-DoF arms) exploit the fact that one end-effector pose admits several arm configurations. Our matched pairs build on the same fact.

## 2.4 Model components

**Numeric encoder.** Numeric action sequences are encoded with a simple 1D temporal convolution, following the evidence that convolutional sequence models are competitive with recurrent ones (Bai et al. 2018).

**Image encoder.** Action images are read by a 2D CNN that keeps their spatial layout, in the spirit of Transporter Networks (Zeng et al. 2021).

## 2.5 From simulation to a real robot

**Training in simulation.** Learning robot models in simulation is attractive because data are cheap and labels such as collisions are exact. The difficulty is the *reality gap*: differences in appearance and physics between the simulator and the real world. Two common responses are to randomise the simulator so that reality looks like one more variation, either in appearance (Tobin et al. 2017) or in dynamics such as friction and mass (Peng et al. 2018), and to avoid real images altogether by feeding the model inputs that look the same in both worlds, as the action images of Khansari et al. (2020), which were trained with zero real data. Our real-robot check follows the second idea: the models receive simulated inputs, and only the outcome comes from the real robot.

**Pushing is uncertain.** Even on a real robot, the same push does not give the same result. Yu et al. (2016) built a large dataset of real planar pushes (more than a million data points per object and surface) and found that the outcome depends strongly on the surface material. Using repeated pushes, Bauza and Rodriguez (2017) showed that the same push gives different results and modelled pushing as a probabilistic process that predicts both the expected outcome and its variability. This sets a floor for how accurately any model can predict a real push, and we measure that floor directly (§4.7).

**Contact and safety stops.** Industrial and collaborative arms stop when the forces at a contact exceed set limits (International Organization for Standardization, 2016). Whether a contact triggers a stop depends on how the arm meets the obstacle, which is information that only a full-body action representation carries. Task 2 builds this mechanism into the simulation; the real-robot check observes it on a UR5e.

## References (to complete)

- Agrawal, Nair, Abbeel, Malik, Levine (2016). Learning to poke by poking. arXiv:1606.07419.
- Alzayer et al. (2026). Masked visual actions. arXiv:2607.19343.
- Bauza, M., & Rodriguez, A. (2017). A probabilistic data-driven model for planar pushing. ICRA. arXiv:1704.03033.
- Bai, Kolter, Koltun (2018). An empirical evaluation of generic convolutional and recurrent networks for sequence modeling. arXiv:1803.01271.
- Borkman et al. (2021). Unity Perception.
- Cosgun, Ditria, D'Lima, Drummond (2019). Embracing contact: Pushing multiple objects with robot's forearm. arXiv:1906.06866.
- Eberman (1989). Whole-arm manipulation: kinematics and control. MSc thesis, MIT.
- Yang, Jin, Qi, Huang, Chen (2026). EA-WM: Event-aware generative world model with structured kinematic-to-visual action fields. arXiv:2605.06192 (preprint).
- Finn, Goodfellow, Levine (2016). Unsupervised learning for physical interaction through video prediction. NeurIPS.
- Fishman, Murali, Eppner, Peele, Boots, Fox (2022). Motion Policy Networks. CoRL. arXiv:2210.12209.
- Ganapathi, Florence, Varley, Burns, Goldberg, Zeng (2022). Implicit kinematic policies. ICRA. arXiv:2203.01983.
- Wu, Xu, Zhou, Li, Deng, Wang, Zhu, Yu, Wang, Lu, Yan (2026). iMaC: Translating actions into motion and contact images for embodied world models. arXiv:2606.09813 (preprint).
- International Organization for Standardization (2016). Robots and robotic devices — Collaborative robots (ISO/TS 15066:2016).
- Khansari et al. (2020). Action image representation. arXiv:2005.06594.
- Kim et al. (2026). Robot-factored world models. arXiv:2607.22535.
- Wu & Gao (2026). OSCAR: Omni-embodiment action-conditioned world model for robotics. arXiv:2606.04463 (preprint).
- Peng, X. B., Andrychowicz, M., Zaremba, W., & Abbeel, P. (2018). Sim-to-real transfer of robotic control with dynamics randomization. ICRA. arXiv:1710.06537.
- Salisbury (1987). Whole-arm manipulation. Proc. 4th ISRR.
- Tobin, J., Fong, R., Ray, A., Schneider, J., Zaremba, W., & Abbeel, P. (2017). Domain randomization for transferring deep neural networks from simulation to the real world. IROS. arXiv:1703.06907.
- Wang et al. (2025). Visual action prompts. ICCV.
- Yin et al. (2026). PlayWorld. arXiv:2603.09030.
- Yu, K.-T., Bauza, M., Fazeli, N., & Rodriguez, A. (2016). More than a million ways to be pushed: A high-fidelity experimental dataset of planar pushing. IROS. arXiv:1604.04038.
- Yu et al. (2026). World model evaluation for decision-making. arXiv:2606.15032.
- Zeng et al. (2021). Transporter Networks. CoRL 2020.
- Zhang & Du (2026). World Action Planner. arXiv:2607.27599.
