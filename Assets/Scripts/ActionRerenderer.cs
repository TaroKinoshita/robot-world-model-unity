using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using UnityEngine;

/// <summary>
/// protocol 追記 14: 記録済みの episode の action 画像を、別の時刻で描き直す(物理は回さない)。
/// - 計画した関節角 = 各 candidate の actions/fullbody_numeric.csv の q_*(毎 step)
/// - 描き方は記録のときと同じ RobotRasterizer・同じカメラ(各シーンの camera.json)。運動学は記録のときと同じく、
///   Play が始まって数フレーム後(指の角度が Transform に反映された後)に作る
/// - 出力: <candidate>/actions_rerender/<outName>.bin.gz(256 px の depth、mm の uint16、0 = 何も無い、行 0 = 画像の上)
///   mask は depth > 0(記録のときの mask = 255 と同じ条件)なので保存しない。中身は Learning/wm_rerender.py が読む
///     "ARR1", int32 W, H, nSteps, int32 steps[nSteps], ushort eef[nSteps][H][W], ushort full[nSteps][H][W](little endian)
/// - 動かし方: <project>/Temp/action_rerender_job.json を置いて Play。ジョブファイルがなければ何もしない(シーンは変えない)
///     {"roots": ["Episodes/_main_v1"], "mode": "check25" | "hz10", "outName": "check25", "onlyTaskA": true,
///      "maxCandidates": 0, "framesBeforeStart": 30}
///   check25 = 今の raster_steps(actions_meta.json)を描き直す(今の画像と一致するかの確認用)。hz10 = step 0, 5, 10, … と最後の step
/// - その Play の間だけ、記録用のスクリプト(EpisodeRecorder・Task2Recorder・Task3Recorder・RobotFreeCapture)を止める
/// - 途中で止めても、もう一度 Play すれば、出力がある candidate を飛ばして続きから描く
/// </summary>
public class ActionRerenderer : MonoBehaviour
{
    [Serializable]
    public class Job
    {
        public string[] roots;
        public string mode = "hz10";
        public string outName = "hz10";
        public bool onlyTaskA = false;
        public int maxCandidates = 0;
        public int framesBeforeStart = 30;
    }

    [Serializable]
    class CamJson
    {
        public int width, height;
        public float fov_vertical_deg, near, far;
        public float[] position_world, rotation_world_xyzw;
    }

    static readonly string[] RecorderTypes = { "EpisodeRecorder", "Task2Recorder", "Task3Recorder", "RobotFreeCapture", "TaskVideo" };
    static string JobPath => Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Temp", "action_rerender_job.json"));

    Job job;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot()
    {
        if (!File.Exists(JobPath)) return;
        var j = JsonUtility.FromJson<Job>(File.ReadAllText(JobPath));
        // 記録用のスクリプトを、この Play の間だけ止める(Start より前なので、記録は始まらない)
        foreach (var mb in FindObjectsByType<MonoBehaviour>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            if (RecorderTypes.Contains(mb.GetType().Name)) { mb.enabled = false; Debug.Log($"[Rerender] {mb.GetType().Name} を止めた"); }
        var go = new GameObject("ActionRerenderer");
        go.AddComponent<ActionRerenderer>().job = j;
    }

    void Start() { StartCoroutine(Run()); }

    IEnumerator Run()
    {
        for (int i = 0; i < job.framesBeforeStart; i++) yield return null;
        var rec = FindFirstObjectByType<EpisodeRecorder>(FindObjectsInactive.Include);
        Transform robotRoot = rec.robotRoot;
        if (robotRoot == null) { var g = GameObject.Find("ur5e_with_gripper"); if (g != null) robotRoot = g.transform; }
        var kin = ArmKinematics.Build(robotRoot, rec.toolLinkName, rec.armJointNames, rec.fingerPadA, rec.fingerPadB, out string err);
        if (kin == null) { Debug.LogError("[Rerender] 運動学を作れない: " + err); Stop(); yield break; }
        var rr = RobotRasterizer.Build(kin, robotRoot);
        Debug.Log($"[Rerender] mode {job.mode}, out {job.outName}, 三角形 {rr.TriangleCount}(グリッパー {rr.EefTriangleCount})");

        string proj = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
        var cands = new List<string>();
        foreach (var r in job.roots)
        {
            string root = Path.IsPathRooted(r) ? r : Path.Combine(proj, r);
            foreach (var sd in Directory.GetDirectories(root, "scene_*").OrderBy(s => s, StringComparer.Ordinal))
            {
                if (job.onlyTaskA)
                {
                    string si = Path.Combine(sd, "scene_initial.json");
                    if (!File.Exists(si) || !Regex.IsMatch(File.ReadAllText(si), "\"task_variant\"\\s*:\\s*\"A\"")) continue;
                }
                string cd0 = Path.Combine(sd, "candidates");
                if (!Directory.Exists(cd0)) continue;
                foreach (var cd in Directory.GetDirectories(cd0).OrderBy(s => s, StringComparer.Ordinal))
                    if (File.Exists(Path.Combine(cd, "actions", "fullbody_numeric.csv"))) cands.Add(cd);
            }
        }
        if (job.maxCandidates > 0 && cands.Count > job.maxCandidates) cands = cands.Take(job.maxCandidates).ToList();
        Debug.Log($"[Rerender] candidate {cands.Count} 本");

        var camGo = new GameObject("RerenderCam"); var cam = camGo.AddComponent<Camera>(); cam.enabled = false;
        string lastCamText = null; Matrix4x4 V = default, P = default; float near = 0; int W = 0, H = 0;
        var t0 = DateTime.Now; int done = 0, skipped = 0;
        string progress = Path.Combine(Path.IsPathRooted(job.roots[0]) ? job.roots[0] : Path.Combine(proj, job.roots[0]), $"_rerender_{job.outName}_progress.txt");

        foreach (var cd in cands)
        {
            string outPath = Path.Combine(cd, "actions_rerender", job.outName + ".bin.gz");
            if (File.Exists(outPath)) { skipped++; continue; }

            // カメラ(シーンごとの camera.json。同じ内容なら作り直さない)
            string camText = File.ReadAllText(Path.Combine(Path.GetDirectoryName(Path.GetDirectoryName(cd)), "camera.json"));
            camText = Regex.Replace(camText, "\"created_at\"[^\\n]*\\n", "");
            if (camText != lastCamText)
            {
                var cj = JsonUtility.FromJson<CamJson>(camText);
                W = cj.width; H = cj.height;
                camGo.transform.SetPositionAndRotation(new Vector3(cj.position_world[0], cj.position_world[1], cj.position_world[2]),
                    new Quaternion(cj.rotation_world_xyzw[0], cj.rotation_world_xyzw[1], cj.rotation_world_xyzw[2], cj.rotation_world_xyzw[3]));
                cam.fieldOfView = cj.fov_vertical_deg; cam.nearClipPlane = cj.near; cam.farClipPlane = cj.far; cam.aspect = (float)W / H;
                V = cam.worldToCameraMatrix; P = cam.projectionMatrix; near = cam.nearClipPlane;
                lastCamText = camText;
            }

            // 関節角(毎 step)
            var lines = File.ReadAllLines(Path.Combine(cd, "actions", "fullbody_numeric.csv"));
            var head = lines[0].Split(',');
            var qi = kin.JointNames.Select(n => Array.IndexOf(head, "q_" + n)).ToArray();
            if (qi.Any(i => i < 0)) { Debug.LogError($"[Rerender] {cd}: q_ の列が無い"); continue; }
            int nSteps = lines.Length - 1;
            while (nSteps > 0 && string.IsNullOrWhiteSpace(lines[nSteps])) nSteps--;
            var Q = new float[nSteps][];
            for (int s = 0; s < nSteps; s++)
            {
                var f = lines[s + 1].Split(',');
                Q[s] = qi.Select(i => float.Parse(f[i], CultureInfo.InvariantCulture)).ToArray();
            }

            int[] steps;
            if (job.mode == "check25")
            {
                var meta = File.ReadAllText(Path.Combine(cd, "actions", "actions_meta.json"));
                var m = Regex.Match(meta, "\"raster_steps\"\\s*:\\s*\\[([^\\]]*)\\]");
                steps = m.Groups[1].Value.Split(',').Select(x => int.Parse(x.Trim(), CultureInfo.InvariantCulture)).ToArray();
            }
            else if (job.mode == "hz10")
                steps = Enumerable.Range(0, nSteps).Where(s => s % 5 == 0 || s == nSteps - 1).ToArray();
            else { Debug.LogError("[Rerender] mode が不明: " + job.mode); Stop(); yield break; }

            // 描く(step × {eef, full} を並列に。Render は Unity の API を呼ばない版)
            int n = steps.Length, WH = W * H;
            var outBuf = new ushort[2 * n * WH];
            int w = W, h = H; var v = V; var p = P; float nr = near;
            Parallel.For(0, 2 * n, k =>
            {
                bool eef = k < n; int s = steps[k % n];
                var depth = new float[WH];
                rr.Render(Q[s], v, p, nr, w, h, eef, depth);
                int o = (eef ? 0 : n) * WH + (k % n) * WH;
                for (int i = 0; i < WH; i++)
                {
                    float z = depth[i];
                    outBuf[o + i] = z <= 0f ? (ushort)0 : (ushort)Mathf.Clamp(Mathf.RoundToInt(z * 1000f), 1, 65535);
                }
            });

            Directory.CreateDirectory(Path.GetDirectoryName(outPath));
            string tmp = outPath + ".tmp";
            using (var fs = File.Create(tmp))
            using (var gz = new GZipStream(fs, System.IO.Compression.CompressionLevel.Fastest))
            using (var bw = new BinaryWriter(gz))
            {
                bw.Write(new[] { (byte)'A', (byte)'R', (byte)'R', (byte)'1' });
                bw.Write(W); bw.Write(H); bw.Write(n);
                foreach (var s in steps) bw.Write(s);
                var bytes = new byte[outBuf.Length * 2];
                Buffer.BlockCopy(outBuf, 0, bytes, 0, bytes.Length);
                bw.Write(bytes);
            }
            if (File.Exists(outPath)) File.Delete(outPath);
            File.Move(tmp, outPath);
            done++;

            if (done % 20 == 0 || done + skipped == cands.Count)
            {
                double sec = (DateTime.Now - t0).TotalSeconds, rate = done / Math.Max(sec, 1e-3);
                double eta = (cands.Count - done - skipped) / Math.Max(rate, 1e-6);
                string msg = $"{DateTime.Now:HH:mm:ss} done {done}, skipped {skipped}, total {cands.Count}, {rate:F2} 本/s, 残り約 {eta / 60:F0} 分";
                File.WriteAllText(progress, msg + "\n");
                Debug.Log("[Rerender] " + msg);
            }
            yield return null;
        }
        File.WriteAllText(progress, $"{DateTime.Now:HH:mm:ss} FINISHED done {done}, skipped {skipped}, total {cands.Count}, {(DateTime.Now - t0).TotalMinutes:F1} 分\n");
        Debug.Log($"[Rerender] 終わり: done {done}, skipped {skipped}");
        // ジョブファイルを片付ける(残すと、次の Play でまた描き直しが始まる)
        string donePath = JobPath + ".done";
        if (File.Exists(donePath)) File.Delete(donePath);
        File.Move(JobPath, donePath);
        Stop();
    }

    static void Stop()
    {
#if UNITY_EDITOR
        UnityEditor.EditorApplication.isPlaying = false;
#endif
    }
}
