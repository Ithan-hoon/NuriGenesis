// 누리 뷰어 (Unity).
// 코어(Python)가 떨군 재생 파일(.nuri, 형식 v2 또는 v3)을 읽어서 보여준다.
// v3(실험 세계)에는 덩치·식성·시체·계절이 더 들어 있다. 형식은 experiments/replay3.py 참고. 시뮬레이션은 여기서 돌지 않는다.
// 코어가 도는 중에도 파일을 뒤따라 읽으므로 라이브처럼 볼 수 있다.
//
// 화면: 왼쪽은 확대한 메인 화면, 오른쪽 위는 전체 지도(미니맵).
// 조작: 미니맵 클릭 = 그곳으로 이동 / 메인 화면 드래그 = 이동 / 휠 = 확대·축소
//       주민 클릭 = 따라가기 / 스페이스 = 재생·정지 / ← → = 한 프레임씩
//
// 사용법: 이 파일을 Unity 프로젝트의 Assets 폴더에 넣고 Play를 누르면 된다.
//         씬에 따로 붙일 필요 없음 (실행 시 스스로 생성).
// 파일 형식은 nuri/replay.py 참고.

using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

public class NuriViewer : MonoBehaviour
{
    static NuriViewer instance;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot()
    {
        if (instance != null) return;
        var go = new GameObject("NuriViewer");
        instance = go.AddComponent<NuriViewer>();
        DontDestroyOnLoad(go);
    }

    class Frame
    {
        public int step, n, minGen, maxGen;
        public int[] x, y, gen, id;
        public byte[] energy, act, grass;
        public byte[] size, diet, corpse;   // v3만
        public bool winter;                 // v3만
        public int[] cellOwner;             // 칸 → 주민 순번 (-1 = 빈칸)
        public readonly Dictionary<int, int> index = new Dictionary<int, int>();
    }

    const int HeaderSize = 28;
    const string PrefKey = "nuri.replayPath";
    const byte ActMouth = 8, ActRest = 9, ActRepro = 10, ActDir0 = 11, ActBorn = 255;   // 11~18 = 옆 칸의 것을 입에 넣기

    // 8방향 (dx, dy). 0=북, 시계 방향. 화면도 y가 아래로 증가한다.
    static readonly Vector2[] Dirs =
    {
        new Vector2(0, -1), new Vector2(1, -1), new Vector2(1, 0), new Vector2(1, 1),
        new Vector2(0, 1), new Vector2(-1, 1), new Vector2(-1, 0), new Vector2(-1, -1),
    };

    string path;
    string status = "";
    FileStream fs;
    int width, height, recordEvery, version = 2, bytesPerAgent = 14;
    long scanPos;
    readonly List<long> offsets = new List<long>();
    byte[] buf = new byte[0];
    readonly byte[] b8 = new byte[8];
    readonly byte[] head = new byte[HeaderSize];

    Frame A, B;            // A = 지금 프레임, B = 다음 프레임. 그 사이를 부드럽게 잇는다.
    int aIndex = -1, bIndex = -1;
    Dictionary<int, Vector2> facing = new Dictionary<int, Vector2>();

    Texture2D grassTex;    // 풀만. 메인 화면용 (부드럽게, 가장자리 이어짐)
    Texture2D miniTex;     // 풀 + 주민 점. 미니맵용
    Texture2D discTex, ringTex;
    Color32[] grassPx, miniPx;

    float pos;             // 재생 위치 (프레임 번호 + 소수)
    bool playing = true;
    bool follow = false;   // 항상 마지막 프레임 보기 (라이브)
    int colorMode = 0;     // 0 에너지, 1 세대, 2 식성(v3)
    float speedExp = 3f;   // 초당 프레임 = 2^speedExp
    float rescanTimer;

    float camX, camY;      // 메인 화면 중심 (칸 단위)
    float zoom = 18f;      // 메인 화면에 가로로 보이는 칸 수
    int selectedId = -1;
    string selectedInfo = "";
    Vector2 downPos;
    bool dragging;
    Font font;

    static readonly Color32 Soil = new Color32(58, 44, 30, 255);
    static readonly Color32 Grass = new Color32(52, 158, 66, 255);
    static readonly Color LowEnergy = new Color(0.62f, 0.10f, 0.18f);
    static readonly Color HighEnergy = new Color(1f, 0.92f, 0.42f);
    static readonly Color Herb = new Color(0.45f, 0.82f, 1f);
    static readonly Color Omni = new Color(1f, 0.86f, 0.30f);
    static readonly Color Carn = new Color(0.95f, 0.22f, 0.18f);
    static readonly Color32 CorpseCol = new Color32(168, 150, 172, 255);
    static readonly Color32 Snow = new Color32(222, 230, 240, 255);

    // ------------------------------------------------------------------ 시작/파일

    void Start()
    {
        string def = Path.GetFullPath(Path.Combine(Application.dataPath, "../../runs/seed1/replay.nuri"));
        path = PlayerPrefs.GetString(PrefKey, def);
        font = Font.CreateDynamicFontFromOSFont("Malgun Gothic", 14);
        discTex = MakeShape(false);
        ringTex = MakeShape(true);
        Open();
    }

    static Texture2D MakeShape(bool ring)
    {
        const int s = 64;
        var t = new Texture2D(s, s, TextureFormat.RGBA32, false);
        var px = new Color32[s * s];
        float c = (s - 1) / 2f;
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                float d = Mathf.Sqrt((x - c) * (x - c) + (y - c) * (y - c)) / c;
                float a = Mathf.Clamp01((1f - d) * 14f);
                if (ring) a *= Mathf.Clamp01((d - 0.82f) * 14f);
                px[y * s + x] = new Color32(255, 255, 255, (byte)(a * 255f));
            }
        t.SetPixels32(px);
        t.Apply(false);
        t.filterMode = FilterMode.Bilinear;
        t.wrapMode = TextureWrapMode.Clamp;
        return t;
    }

    void OnDestroy()
    {
        Close();
    }

    void Close()
    {
        if (fs != null) { fs.Dispose(); fs = null; }
        offsets.Clear();
        A = null; B = null;
        aIndex = -1; bIndex = -1;
        pos = 0f;
        selectedId = -1;
        facing.Clear();
    }

    void Open()
    {
        Close();
        try
        {
            // 코어가 쓰는 중에도 읽을 수 있게 ReadWrite 공유로 연다.
            fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            if (!ReadFull(head, HeaderSize) ||
                head[0] != (byte)'N' || head[1] != (byte)'U' || head[2] != (byte)'R' || head[3] != (byte)'I')
                throw new IOException(WorldViewer.T("누리 재생 파일이 아님", "Not a Nuri replay file"));
            version = BitConverter.ToInt32(head, 4);
            if (version != 2 && version != 3) throw new IOException(WorldViewer.T("형식 v", "Format v") + version + WorldViewer.T(" 파일은 읽을 수 없음", " cannot be read"));
            bytesPerAgent = version >= 3 ? 16 : 14;
            colorMode = version >= 3 ? 2 : Mathf.Min(colorMode, 1);
            width = BitConverter.ToInt32(head, 8);
            height = BitConverter.ToInt32(head, 12);
            recordEvery = BitConverter.ToInt32(head, 16);

            grassTex = new Texture2D(width, height, TextureFormat.RGBA32, false);
            grassTex.filterMode = FilterMode.Bilinear;
            grassTex.wrapMode = TextureWrapMode.Repeat;
            miniTex = new Texture2D(width, height, TextureFormat.RGBA32, false);
            miniTex.filterMode = FilterMode.Point;
            miniTex.wrapMode = TextureWrapMode.Clamp;
            grassPx = new Color32[width * height];
            miniPx = new Color32[width * height];

            camX = width / 2f;
            camY = height / 2f;
            zoom = Mathf.Min(zoom, Mathf.Max(width, height));

            scanPos = HeaderSize;
            Scan();
            PlayerPrefs.SetString(PrefKey, path);
            status = WorldViewer.T("열림", "open");
        }
        catch (Exception e)
        {
            Close();
            status = WorldViewer.T("열기 실패: ", "Failed to open: ") + e.Message;
        }
    }

    bool ReadFull(byte[] dst, int count)
    {
        int got = 0;
        while (got < count)
        {
            int r = fs.Read(dst, got, count - got);
            if (r <= 0) return false;
            got += r;
        }
        return true;
    }

    // 파일 끝까지 프레임 위치를 훑는다. 덜 써진 마지막 프레임은 건너뛴다.
    void Scan()
    {
        if (fs == null) return;
        long len = fs.Length;
        while (scanPos + 8 <= len)
        {
            fs.Seek(scanPos, SeekOrigin.Begin);
            if (!ReadFull(b8, 8)) break;
            int n = BitConverter.ToInt32(b8, 4);
            long size = 8L + (long)n * bytesPerAgent + FrameTail();
            if (n < 0 || scanPos + size > len) break;
            offsets.Add(scanPos);
            scanPos += size;
        }
    }

    // 프레임에서 주민 뒤에 오는 부분의 크기: 풀 (+ v3은 시체, 계절 1바이트)
    long FrameTail()
    {
        long cells = (long)width * height;
        return version >= 3 ? 2 * cells + 1 : cells;
    }

    Frame Load(int i)
    {
        if (fs == null || i < 0 || i >= offsets.Count) return null;
        fs.Seek(offsets[i], SeekOrigin.Begin);
        if (!ReadFull(b8, 8)) return null;
        var f = new Frame();
        f.step = BitConverter.ToInt32(b8, 0);
        int n = BitConverter.ToInt32(b8, 4);
        f.n = n;
        int cells = width * height;
        int need = n * bytesPerAgent + (int)FrameTail();
        if (buf.Length < need) buf = new byte[need];
        if (!ReadFull(buf, need)) return null;

        int xOff = 0, yOff = 2 * n, eOff = 4 * n, gOff = 5 * n, idOff = 9 * n, aOff = 13 * n, sOff = 14 * n, dOff = 15 * n, grassOff = bytesPerAgent * n;
        f.x = new int[n]; f.y = new int[n]; f.gen = new int[n]; f.id = new int[n];
        f.energy = new byte[n]; f.act = new byte[n]; f.grass = new byte[cells];
        f.cellOwner = new int[cells];
        for (int c = 0; c < cells; c++) f.cellOwner[c] = -1;
        if (version >= 3) { f.size = new byte[n]; f.diet = new byte[n]; f.corpse = new byte[cells]; }
        f.minGen = int.MaxValue; f.maxGen = 0;
        for (int k = 0; k < n; k++)
        {
            f.x[k] = BitConverter.ToUInt16(buf, xOff + 2 * k);
            f.y[k] = BitConverter.ToUInt16(buf, yOff + 2 * k);
            f.energy[k] = buf[eOff + k];
            f.gen[k] = BitConverter.ToInt32(buf, gOff + 4 * k);
            f.id[k] = BitConverter.ToInt32(buf, idOff + 4 * k);
            f.act[k] = buf[aOff + k];
            f.index[f.id[k]] = k;
            if (f.x[k] < width && f.y[k] < height) f.cellOwner[f.y[k] * width + f.x[k]] = k;
            if (version >= 3) { f.size[k] = buf[sOff + k]; f.diet[k] = buf[dOff + k]; }
            if (f.gen[k] < f.minGen) f.minGen = f.gen[k];
            if (f.gen[k] > f.maxGen) f.maxGen = f.gen[k];
        }
        if (n == 0) f.minGen = 0;
        Buffer.BlockCopy(buf, grassOff, f.grass, 0, cells);
        if (version >= 3)
        {
            Buffer.BlockCopy(buf, grassOff + cells, f.corpse, 0, cells);
            f.winter = buf[grassOff + 2 * cells] != 0;
        }
        return f;
    }

    // ------------------------------------------------------------------ 색/텍스처

    Color AgentColor(Frame f, int k)
    {
        if (colorMode == 2 && f.diet != null)
        {
            float d = f.diet[k] / 255f;
            return d < 0.5f ? Color.Lerp(Herb, Omni, d * 2f) : Color.Lerp(Omni, Carn, d * 2f - 1f);
        }
        if (colorMode == 1)
        {
            float span = Mathf.Max(1, f.maxGen - f.minGen);
            return Color.HSVToRGB(0.85f * (f.gen[k] - f.minGen) / span, 0.85f, 1f);
        }
        return Color.Lerp(LowEnergy, HighEnergy, f.energy[k] / 255f);
    }

    void UpdateTextures(Frame f)
    {
        // 텍스처는 아래가 0행이라 위아래를 뒤집는다 (시뮬레이션은 y=0이 북쪽).
        for (int y = 0; y < height; y++)
        {
            int src = y * width;
            int dst = (height - 1 - y) * width;
            for (int x = 0; x < width; x++)
            {
                Color32 c = Color32.Lerp(Soil, Grass, f.grass[src + x] / 255f);
                if (f.winter) c = Color32.Lerp(c, Snow, 0.38f);
                if (f.corpse != null && f.corpse[src + x] > 0)
                    c = Color32.Lerp(c, CorpseCol, 0.35f + 0.55f * f.corpse[src + x] / 255f);
                grassPx[dst + x] = c;
                miniPx[dst + x] = c;
            }
        }
        for (int k = 0; k < f.n; k++)
        {
            if (f.x[k] >= width || f.y[k] >= height) continue;
            miniPx[(height - 1 - f.y[k]) * width + f.x[k]] = AgentColor(f, k);
        }
        grassTex.SetPixels32(grassPx);
        grassTex.Apply(false);
        miniTex.SetPixels32(miniPx);
        miniTex.Apply(false);
    }

    static float WrapDelta(float d, float size)
    {
        d %= size;
        if (d > size / 2f) d -= size;
        else if (d < -size / 2f) d += size;
        return d;
    }

    // A에서 B로 넘어가며 각 주민이 어느 쪽을 보는지 정한다.
    void UpdateFacing()
    {
        var next = new Dictionary<int, Vector2>();
        if (A != null && B != null)
        {
            for (int k = 0; k < B.n; k++)
            {
                int id = B.id[k];
                Vector2 f;
                bool had = facing.TryGetValue(id, out f);
                if (!had) f = Dirs[(id & 0x7fffffff) % 8].normalized;
                int ka;
                if (A.index.TryGetValue(id, out ka))
                {
                    float dx = WrapDelta(B.x[k] - A.x[ka], width);
                    float dy = WrapDelta(B.y[k] - A.y[ka], height);
                    if (dx != 0f || dy != 0f) f = new Vector2(dx, dy).normalized;
                    else if (B.act[k] < 8) f = Dirs[B.act[k]].normalized;
                    else if (B.act[k] >= ActDir0 && B.act[k] < ActDir0 + 8) f = Dirs[B.act[k] - ActDir0].normalized;
                }
                next[id] = f;
            }
        }
        facing = next;
    }

    // ------------------------------------------------------------------ 진행

    void Update()
    {
        if (fs == null) return;

        rescanTimer += Time.unscaledDeltaTime;
        if (rescanTimer > 0.5f)
        {
            rescanTimer = 0f;
            Scan();
        }

        int last = offsets.Count - 1;
        if (last < 0) return;

        if (follow) pos = last;
        else if (playing) pos += Time.unscaledDeltaTime * Mathf.Pow(2f, speedExp);
        pos = Mathf.Clamp(pos, 0f, last);

        int idx = Mathf.Min((int)pos, last);
        int nextIdx = Mathf.Min(idx + 1, last);
        bool changed = false;
        if (idx != aIndex)
        {
            A = (idx == bIndex && B != null) ? B : Load(idx);
            aIndex = idx;
            if (A != null) UpdateTextures(A);
            changed = true;
        }
        if (nextIdx != bIndex || B == null)
        {
            B = (nextIdx == aIndex) ? A : Load(nextIdx);
            bIndex = nextIdx;
            changed = true;
        }
        if (changed) UpdateFacing();

        // 선택한 주민을 따라간다.
        if (selectedId >= 0 && A != null && B != null)
        {
            Vector2 p;
            if (TryGetPos(selectedId, pos - idx, out p)) { camX = p.x; camY = p.y; }
            else { selectedId = -1; selectedInfo = WorldViewer.T("선택한 주민이 죽었음", "The selected resident has died"); }
        }
    }

    // 주민의 지금 위치 (칸 중심 기준, 프레임 사이를 보간).
    bool TryGetPos(int id, float frac, out Vector2 p)
    {
        int ka, kb;
        bool inA = A.index.TryGetValue(id, out ka);
        bool inB = B.index.TryGetValue(id, out kb);
        if (inA && inB)
        {
            float dx = WrapDelta(B.x[kb] - A.x[ka], width);
            float dy = WrapDelta(B.y[kb] - A.y[ka], height);
            p = new Vector2(A.x[ka] + 0.5f + dx * frac, A.y[ka] + 0.5f + dy * frac);
            return true;
        }
        if (inB) { p = new Vector2(B.x[kb] + 0.5f, B.y[kb] + 0.5f); return true; }
        if (inA) { p = new Vector2(A.x[ka] + 0.5f, A.y[ka] + 0.5f); return true; }
        p = Vector2.zero;
        return false;
    }

    // ------------------------------------------------------------------ 그리기

    void Disc(Vector2 c, float r, Color col)
    {
        GUI.color = col;
        GUI.DrawTexture(new Rect(c.x - r, c.y - r, 2f * r, 2f * r), discTex);
    }

    void Ring(Vector2 c, float r, Color col)
    {
        GUI.color = col;
        GUI.DrawTexture(new Rect(c.x - r, c.y - r, 2f * r, 2f * r), ringTex);
    }

    // 메인 화면 안에서의 화면 좌표. 보이는 범위 밖이면 false.
    bool ToScreen(Vector2 world, float side, float cellPx, out Vector2 s)
    {
        float dx = WrapDelta(world.x - camX, width);
        float dy = WrapDelta(world.y - camY, height);
        s = new Vector2(side / 2f + dx * cellPx, side / 2f + dy * cellPx);
        float lim = zoom / 2f + 1f;
        return Mathf.Abs(dx) <= lim && Mathf.Abs(dy) <= lim;
    }

    void DrawCreatures(float side, float cellPx, float frac)
    {
        if (A == null || B == null) return;
        float t = Time.unscaledTime;
        float pulse = Mathf.Sin(Mathf.PI * frac);

        // 죽은 주민: A에는 있고 B에는 없다. 회색으로 흐려지며 사라진다.
        for (int k = 0; k < A.n; k++)
        {
            if (B.index.ContainsKey(A.id[k])) continue;
            Vector2 s;
            if (!ToScreen(new Vector2(A.x[k] + 0.5f, A.y[k] + 0.5f), side, cellPx, out s)) continue;
            float r = cellPx * 0.34f * (1f - 0.4f * frac);
            Disc(s, r, new Color(0.35f, 0.33f, 0.33f, 1f - frac));
        }

        for (int k = 0; k < B.n; k++)
        {
            int id = B.id[k];
            int ka;
            bool inA = A.index.TryGetValue(id, out ka);
            byte act = B.act[k];
            bool dirMouth = act >= ActDir0 && act < ActDir0 + 8;
            bool mouthing = act == ActMouth || dirMouth;

            Vector2 world;
            float scale = 1f;
            bool moved = false;
            float energy;
            if (inA)
            {
                float dx = WrapDelta(B.x[k] - A.x[ka], width);
                float dy = WrapDelta(B.y[k] - A.y[ka], height);
                moved = dx != 0f || dy != 0f;
                // 움직이다 멈추는 느낌: 가속했다가 감속한다.
                float e = Mathf.SmoothStep(0f, 1f, frac);
                world = new Vector2(A.x[ka] + 0.5f + dx * e, A.y[ka] + 0.5f + dy * e);
                energy = Mathf.Lerp(A.energy[ka], B.energy[k], frac) / 255f;
            }
            else
            {
                // 방금 태어남: 작게 나타나서 커진다.
                world = new Vector2(B.x[k] + 0.5f, B.y[k] + 0.5f);
                scale = aIndex == bIndex ? 1f : Mathf.Clamp01(frac);
                energy = B.energy[k] / 255f;
            }

            Vector2 f;
            if (!facing.TryGetValue(id, out f)) f = new Vector2(0f, 1f);

            // 가려던 칸이 막혀서 못 간 경우: 그쪽으로 툭 부딪힌다.
            if (inA && !moved && act < 8) world += Dirs[act].normalized * 0.16f * pulse;
            // 옆 칸의 것을 입에 넣기: 그쪽으로 몸을 내민다. 거기 주민이 있었으면 붉게 번쩍인다.
            if (dirMouth)
            {
                Vector2 dir = Dirs[act - ActDir0];
                world += dir.normalized * 0.20f * pulse;
                int tx = (int)Mathf.Repeat(B.x[k] + dir.x, width);
                int ty = (int)Mathf.Repeat(B.y[k] + dir.y, height);
                Vector2 ts;
                if (B.cellOwner[ty * width + tx] >= 0 &&
                    ToScreen(new Vector2(tx + 0.5f, ty + 0.5f), side, cellPx, out ts))
                    Ring(ts, cellPx * 0.5f * (0.8f + 0.5f * frac), new Color(1f, 0.15f, 0.1f, pulse));
            }

            Vector2 s;
            if (!ToScreen(world, side, cellPx, out s)) continue;

            bool resting = act == ActRest;
            float breathe = 1f + (resting ? 0.05f : 0.025f) * Mathf.Sin(t * (resting ? 1.6f : 3.2f) + id * 1.7f);
            float bite = mouthing ? 1f + 0.10f * pulse : 1f;
            float baseR = B.size != null
                ? (0.14f + 0.27f * Mathf.Clamp(B.size[k] / 64f, 0.2f, 1.7f)) * (0.88f + 0.12f * energy)
                : 0.27f + 0.17f * energy;
            float r = cellPx * baseR * scale * breathe * bite;
            if (r < 0.5f) continue;

            Color body = AgentColor(B, k);
            if (colorMode == 0) body = Color.Lerp(LowEnergy, HighEnergy, energy);

            if (act == ActRepro && inA) Ring(s, r * (1.2f + 1.0f * frac), new Color(1f, 0.6f, 0.85f, 1f - frac));
            if (!inA && aIndex != bIndex) Ring(s, cellPx * 0.55f * (0.6f + frac), new Color(1f, 1f, 1f, 1f - frac));
            if (id == selectedId) Ring(s, r * 1.7f, Color.white);

            Disc(s, r * 1.14f, new Color(0.08f, 0.06f, 0.06f, 0.9f));   // 윤곽
            Disc(s, r, body);

            if (cellPx >= 16f)
            {
                Vector2 perp = new Vector2(-f.y, f.x);
                if (!resting)
                {
                    Vector2 e1 = s + f * r * 0.42f + perp * r * 0.40f;
                    Vector2 e2 = s + f * r * 0.42f - perp * r * 0.40f;
                    Disc(e1, r * 0.24f, Color.white);
                    Disc(e2, r * 0.24f, Color.white);
                    Disc(e1 + f * r * 0.09f, r * 0.12f, Color.black);
                    Disc(e2 + f * r * 0.09f, r * 0.12f, Color.black);
                }
                else
                {
                    GUI.color = new Color(1f, 1f, 1f, 0.85f);
                    GUI.Label(new Rect(s.x + r * 0.7f, s.y - r - 16f, 24f, 20f), "z");
                }
                if (mouthing) Disc(s + f * r * 0.78f, r * 0.30f * pulse, new Color(0.1f, 0.02f, 0.04f));
            }
        }
        GUI.color = Color.white;
    }

    void SelectAt(Vector2 local, float side, float cellPx, float frac)
    {
        if (B == null) return;
        float wx = camX + (local.x - side / 2f) / cellPx;
        float wy = camY + (local.y - side / 2f) / cellPx;
        int best = -1;
        float bestD = 0.8f;
        for (int k = 0; k < B.n; k++)
        {
            Vector2 p;
            if (!TryGetPos(B.id[k], frac, out p)) continue;
            float d = new Vector2(WrapDelta(p.x - wx, width), WrapDelta(p.y - wy, height)).magnitude;
            if (d < bestD) { bestD = d; best = B.id[k]; }
        }
        selectedId = best;
        selectedInfo = "";
    }

    static string ActName(byte a)
    {
        if (a < 8) return WorldViewer.T("이동", "Move");
        if (a == ActMouth) return WorldViewer.T("입에 넣기 (발밑)", "Mouth (underfoot)");
        if (a >= ActDir0 && a < ActDir0 + 8) return WorldViewer.T("입에 넣기 (옆 칸)", "Mouth (next cell)");
        if (a == ActRest) return WorldViewer.T("쉬기", "Rest");
        if (a == ActRepro) return WorldViewer.T("번식", "Breed");
        return WorldViewer.T("방금 태어남", "Just born");
    }

    void OnGUI()
    {
        if (font != null) GUI.skin.font = font;
        Event ev = Event.current;

        const float panelW = 340f;
        const float pad = 10f;
        const float miniSide = 230f;
        float side = Mathf.Max(64f, Mathf.Min(Screen.height - 2 * pad, Screen.width - panelW - 3 * pad));
        var mainRect = new Rect(pad, pad, side, side);
        float panelX = side + 2 * pad;
        var miniRect = new Rect(panelX, pad, miniSide, miniSide);
        float cellPx = side / zoom;
        int last = offsets.Count - 1;
        float frac = aIndex == bIndex ? 0f : Mathf.Clamp01(pos - aIndex);

        // ---- 입력
        if (ev.type == EventType.KeyDown && GUIUtility.keyboardControl == 0)
        {
            if (ev.keyCode == KeyCode.Space) { playing = !playing; follow = false; ev.Use(); }
            else if (ev.keyCode == KeyCode.RightArrow) { Step(1); ev.Use(); }
            else if (ev.keyCode == KeyCode.LeftArrow) { Step(-1); ev.Use(); }
        }
        if (fs != null && width > 0)
        {
            if (ev.type == EventType.ScrollWheel && mainRect.Contains(ev.mousePosition))
            {
                zoom = Mathf.Clamp(zoom * (ev.delta.y > 0 ? 1.15f : 1f / 1.15f), 5f, Mathf.Max(width, height));
                ev.Use();
            }
            else if (ev.type == EventType.MouseDown && ev.button == 0 && mainRect.Contains(ev.mousePosition))
            {
                downPos = ev.mousePosition;
                dragging = true;
                GUIUtility.keyboardControl = 0;
                ev.Use();
            }
            else if (ev.type == EventType.MouseDrag && dragging)
            {
                if ((ev.mousePosition - downPos).magnitude > 4f) selectedId = -1;
                if (selectedId < 0)
                {
                    camX = Mathf.Repeat(camX - ev.delta.x / cellPx, width);
                    camY = Mathf.Repeat(camY - ev.delta.y / cellPx, height);
                }
                ev.Use();
            }
            else if (ev.type == EventType.MouseUp && dragging)
            {
                dragging = false;
                if ((ev.mousePosition - downPos).magnitude <= 4f)
                    SelectAt(ev.mousePosition - mainRect.position, side, cellPx, frac);
                ev.Use();
            }
            else if ((ev.type == EventType.MouseDown || ev.type == EventType.MouseDrag) && !dragging &&
                     miniRect.Contains(ev.mousePosition))
            {
                camX = (ev.mousePosition.x - miniRect.x) / miniSide * width;
                camY = (ev.mousePosition.y - miniRect.y) / miniSide * height;
                selectedId = -1;
                ev.Use();
            }
        }

        // ---- 메인 화면
        GUI.color = Color.white;
        GUI.Box(new Rect(mainRect.x - 2, mainRect.y - 2, side + 4, side + 4), GUIContent.none);
        if (grassTex != null && A != null)
        {
            GUI.BeginGroup(mainRect);
            var uv = new Rect(
                (camX - zoom / 2f) / width,
                1f - (camY + zoom / 2f) / height,
                zoom / width,
                zoom / height);
            GUI.DrawTextureWithTexCoords(new Rect(0, 0, side, side), grassTex, uv);
            if (ev.type == EventType.Repaint) DrawCreatures(side, cellPx, frac);
            GUI.EndGroup();
        }

        // ---- 미니맵
        GUI.color = Color.white;
        GUI.Box(new Rect(miniRect.x - 2, miniRect.y - 2, miniSide + 4, miniSide + 4), GUIContent.none);
        if (miniTex != null && A != null)
        {
            GUI.DrawTexture(miniRect, miniTex, ScaleMode.StretchToFill, false);
            GUI.BeginGroup(miniRect);
            float vx = (camX - zoom / 2f) / width * miniSide;
            float vy = (camY - zoom / 2f) / height * miniSide;
            float vw = zoom / width * miniSide;
            float vh = zoom / height * miniSide;
            var w = Texture2D.whiteTexture;
            GUI.DrawTexture(new Rect(vx, vy, vw, 2), w);
            GUI.DrawTexture(new Rect(vx, vy + vh - 2, vw, 2), w);
            GUI.DrawTexture(new Rect(vx, vy, 2, vh), w);
            GUI.DrawTexture(new Rect(vx + vw - 2, vy, 2, vh), w);
            GUI.EndGroup();
        }

        // ---- 패널
        GUILayout.BeginArea(new Rect(panelX, pad + miniSide + 10f, panelW, Screen.height - miniSide - 2 * pad - 10f));
        int step = A != null ? A.step : 0;
        GUILayout.Label(WorldViewer.T("스텝 ", "Step ") + step.ToString("N0") + WorldViewer.T("    주민 ", "    residents ") + (A != null ? A.n : 0).ToString("N0") +
                        WorldViewer.T("    최고 세대 ", "    top generation ") + (A != null ? A.maxGen : 0).ToString("N0") +
                        (version >= 3 && A != null ? (A.winter ? WorldViewer.T("    겨울", "    winter") : WorldViewer.T("    여름", "    summer")) : ""));

        if (last >= 0)
        {
            float v = GUILayout.HorizontalSlider(pos, 0, Mathf.Max(1, last));
            if (Mathf.Abs(v - pos) > 0.0001f) { pos = Mathf.Clamp(v, 0, last); follow = false; }
        }
        GUILayout.BeginHorizontal();
        if (GUILayout.Button(playing && !follow ? WorldViewer.T("일시정지", "Pause") : WorldViewer.T("재생", "Play"))) { playing = !(playing && !follow); follow = false; }
        if (GUILayout.Button("◀ 1")) Step(-1);
        if (GUILayout.Button("1 ▶")) Step(1);
        GUILayout.EndHorizontal();

        float fps = Mathf.Pow(2f, speedExp);
        GUILayout.Label(WorldViewer.T("속도  초당 ", "Speed  ") + (fps * recordEvery).ToString("0.#") + WorldViewer.T("스텝", " steps/s"));
        speedExp = GUILayout.HorizontalSlider(speedExp, -1f, 9f);
        GUILayout.Label(WorldViewer.T("확대  가로 ", "Zoom  ") + zoom.ToString("0") + WorldViewer.T("칸", " cells wide"));
        zoom = GUILayout.HorizontalSlider(zoom, 5f, Mathf.Max(6f, Mathf.Max(width, height)));

        follow = GUILayout.Toggle(follow, WorldViewer.T(" 라이브 (항상 최신 프레임)", " Live (always the newest frame)"));
        string[] modes = version >= 3 ? new[] { WorldViewer.T("에너지", "Energy"), WorldViewer.T("세대", "Generation"), WorldViewer.T("식성", "Diet") } : new[] { WorldViewer.T("에너지", "Energy"), WorldViewer.T("세대", "Generation") };
        GUILayout.Label(WorldViewer.T("색칠 기준", "Color by"));
        int cm = GUILayout.Toolbar(Mathf.Min(colorMode, modes.Length - 1), modes);
        if (cm != colorMode)
        {
            colorMode = cm;
            if (A != null) UpdateTextures(A);
        }
        if (version >= 3)
            GUILayout.Label(WorldViewer.T("식성 색: 하늘 = 초식, 노랑 = 잡식, 빨강 = 육식\n몸 크기 = 덩치   회보라 얼룩 = 시체   하얀 땅 = 겨울\n붉은 고리 = 물림", "Diet color: sky = plants, yellow = both, red = meat\nCircle size = body   gray-purple stain = corpse   white ground = winter\nRed ring = bitten"));

        GUILayout.Space(6);
        if (selectedId >= 0 && B != null)
        {
            int kb;
            if (B.index.TryGetValue(selectedId, out kb))
                selectedInfo = WorldViewer.T("주민 #", "Resident #") + selectedId + WorldViewer.T("  (따라가는 중)\n세대 ", "  (following)\nGeneration ") + B.gen[kb] +
                               WorldViewer.T("   에너지 ", "   energy ") + Mathf.RoundToInt(B.energy[kb] / 255f * 100f) +
                               (B.size != null
                                   ? WorldViewer.T("\n덩치 ", "\nBody ") + (B.size[kb] / 64f).ToString("0.00") + WorldViewer.T("   식성 ", "   diet ") + (B.diet[kb] / 255f).ToString("0.00") + WorldViewer.T(" (0 초식 ~ 1 육식)", " (0 plants ~ 1 meat)")
                                   : "") +
                               WorldViewer.T("\n지금: ", "\nNow: ") + ActName(B.act[kb]);
            GUILayout.Label(selectedInfo);
            if (GUILayout.Button(WorldViewer.T("따라가기 해제", "Release"))) selectedId = -1;
        }
        else
        {
            GUILayout.Label(selectedInfo.Length > 0 ? selectedInfo : WorldViewer.T("주민을 클릭하면 따라간다", "Click a resident to follow it"));
        }

        GUILayout.Space(6);
        GUILayout.Label(WorldViewer.T("미니맵 클릭: 이동   드래그: 이동   휠: 확대\n스페이스: 재생/정지   ← →: 한 프레임씩", "Minimap click: go there   drag: move   wheel: zoom\nSpace: play / pause   ← →: one frame"));
        GUILayout.Space(6);
        GUILayout.Label(WorldViewer.T("재생 파일   ", "Replay file   ") + status);
        path = GUILayout.TextField(path);
        if (GUILayout.Button(WorldViewer.T("열기", "Open"))) Open();
        GUILayout.EndArea();
    }

    void Step(int d)
    {
        playing = false;
        follow = false;
        pos = Mathf.Clamp(Mathf.Floor(pos) + d, 0, Mathf.Max(0, offsets.Count - 1));
    }
}
