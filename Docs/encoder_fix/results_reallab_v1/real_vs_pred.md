# Real vs prediction (Docs/encoder_fix/results_reallab_v1)

error = distance between the real final box centre (mean of the runs) and the prediction (mean of 5 seeds), mm

| layout | branch | runs | real x, y (m) | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|---|---|---|
| 01 | wrist_down | 5 | +0.111, -0.683 | 20.1 | 13.1 | 13.9 | 17.4 | 19.1 |
| 01 | wrist_up | 1 | +0.094, -0.689 | 19.1 | 12.0 | 20.2 | 11.5 | 23.0 |
| 03 | wrist_down | 1 | +0.106, -0.593 | 8.3 | 9.3 | 12.2 | 8.0 | 22.7 |
| 05 | wrist_down | 1 | -0.056, -0.687 | 12.7 | 10.2 | 11.1 | 16.1 | 15.4 |
| 05 | wrist_up | 1 | -0.057, -0.688 | 12.6 | 10.6 | 11.5 | 10.2 | 21.7 |
| 07 | wrist_down | 1 | -0.073, -0.636 | 6.7 | 25.1 | 19.3 | 24.3 | 20.6 |
| 07 | wrist_up | 1 | -0.078, -0.630 | 2.3 | 19.2 | 11.3 | 18.6 | 15.1 |

| | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|
| mean error (mm) | 11.7 | 14.2 | 14.2 | 15.2 | 19.7 |
| RMS (mm) | 13.1 | 15.2 | 14.7 | 16.0 | 19.9 |
| pushes | 7 | 7 | 7 | 7 | 7 |
