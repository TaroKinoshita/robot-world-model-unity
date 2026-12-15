# Real vs prediction (Docs/encoder_fix/results_reallab_pre)

error = distance between the real final box centre (mean of the runs) and the prediction (mean of 5 seeds), mm

| layout | branch | runs | real x, y (m) | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|---|---|---|
| 01 | wrist_down | 5 | +0.111, -0.683 | 20.1 | 9.3 | 13.6 | 14.5 | 18.1 |
| 01 | wrist_up | 1 | +0.094, -0.689 | 19.1 | 14.3 | 19.3 | 9.3 | 26.3 |
| 03 | wrist_down | 1 | +0.106, -0.593 | 8.3 | 13.8 | 5.7 | 2.7 | 13.6 |
| 05 | wrist_down | 1 | -0.056, -0.687 | 12.7 | 16.1 | 10.2 | 16.3 | 8.0 |
| 05 | wrist_up | 1 | -0.057, -0.688 | 12.6 | 16.8 | 10.3 | 14.8 | 15.0 |
| 07 | wrist_down | 1 | -0.073, -0.636 | 6.7 | 11.5 | 12.1 | 20.5 | 18.2 |
| 07 | wrist_up | 1 | -0.078, -0.630 | 2.3 | 7.7 | 4.3 | 8.1 | 17.2 |

| | sim (mu 0.4) | eef_img | eef_num | full_img | full_num |
|---|---|---|---|---|---|
| mean error (mm) | 11.7 | 12.8 | 10.8 | 12.3 | 16.6 |
| RMS (mm) | 13.1 | 13.2 | 11.7 | 13.5 | 17.4 |
| pushes | 7 | 7 | 7 | 7 | 7 |
