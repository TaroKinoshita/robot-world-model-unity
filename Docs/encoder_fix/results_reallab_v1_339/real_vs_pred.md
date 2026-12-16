# Real vs prediction (Docs/encoder_fix/results_reallab_v1_339)

error = distance between the real final box centre (mean of the runs) and the prediction (mean of 5 seeds), mm

| layout | branch | runs | real x, y (m) | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|---|---|---|
| 01 | wrist_down | 5 | +0.111, -0.683 | 20.1 | 17.8 | 9.6 | 12.6 | 13.3 |
| 01 | wrist_up | 1 | +0.094, -0.689 | 19.1 | 19.6 | 20.0 | 10.4 | 20.8 |
| 03 | wrist_down | 1 | +0.106, -0.593 | 8.3 | 3.8 | 12.1 | 2.0 | 1.3 |
| 05 | wrist_down | 1 | -0.056, -0.687 | 12.7 | 21.0 | 12.5 | 19.7 | 9.4 |
| 05 | wrist_up | 1 | -0.057, -0.688 | 12.6 | 21.5 | 13.0 | 19.4 | 18.3 |
| 07 | wrist_down | 1 | -0.073, -0.636 | 6.7 | 20.2 | 8.5 | 28.7 | 15.5 |
| 07 | wrist_up | 1 | -0.078, -0.630 | 2.3 | 13.5 | 0.4 | 8.7 | 4.1 |

| | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|
| mean error (mm) | 11.7 | 16.8 | 10.9 | 14.5 | 11.8 |
| RMS (mm) | 13.1 | 17.8 | 12.2 | 16.6 | 13.6 |
| pushes | 7 | 7 | 7 | 7 | 7 |
