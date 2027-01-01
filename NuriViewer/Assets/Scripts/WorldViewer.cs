// 누리 세계 뷰어 (Unity). 땅, 식물, 주민을 본다.
// 코어(Python)의 make_world.py / make_life.py 가 떨군 기록 파일(.nurw, 형식 v2·v3)을 읽는다.
// 형식은 nuri/planet_replay.py 참고. 시뮬레이션은 여기서 돌지 않는다.
// 코어가 도는 중에도 파일을 뒤따라 읽는다.
//
// 화면: 위 띠 (때, 주민 수, 기록·설명) / 지도 (구석에 미니맵과 버튼) / 맨 아래 시간 줄 / 주민을 고르면 오른쪽에 그 주민의 칸
// 조작: 스페이스 = 재생·정지 / ← → = 한 프레임씩 / 휠 = 확대·축소 / 드래그 = 이동 / 미니맵 누르기 = 그 자리로
//       주민 클릭 = 따라가기 (빈 곳 클릭 = 놓기) / 1 = 모습, 2 = 기온, 3 = 식물 종류, 4 = 지형
//
// 사용법: 이 파일을 Unity 프로젝트의 Assets 폴더에 넣고 Play를 누르면 된다 (실행 시 스스로 생성).

using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using UnityEngine;

public class WorldViewer : MonoBehaviour
{
    static WorldViewer instance;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot()
    {
        if (instance != null) return;
        var go = new GameObject("WorldViewer");
        instance = go.AddComponent<WorldViewer>();
        DontDestroyOnLoad(go);
    }

    const string PrefKey = "nuri_world_path";
    const string LangKey = "nuri_lang";
    const string SpecPickKey = "nuri_spec_pick", SpecTimedKey = "nuri_spec_timed", SpecStayKey = "nuri_spec_stay", SpecTurnKey = "nuri_spec_turn_min", OverWaitKey = "nuri_over_wait", LapseFpsKey = "nuri_over_lapse_fps", LapseLoopKey = "nuri_over_lapse_loop", UiScaleKey = "nuri_ui_scale", SfxKey = "nuri_sfx", SfxKindKey = "nuri_sfx_kind";
    static bool english = false;   // 설정 창에서 고른다
    static string T(string ko, string en) { return english ? en : ko; }
    const int FileHead = 4 + 5 * 4;
    int creatureSize = 16;
    int nIn = 102;                      // 본 것의 수 (v5: 102, v6: 103 = 살집이 더해짐)
    int mindAt = 20;
    float reproGrown = 0f;
    int lifeStart = -1;   // 주민을 올린 턴 (세계의 턴으로). -1이면 모른다 (v22까지의 기록, 주민이 없는 기록): 그때는 세계가 시작한 때부터 센다
    int nAct = 11;                      // 행동의 수 (v7부터 12: 물기)
    int nHid = 16;                      // 가운데 층의 칸 수 (v15부터 32, 쓸 수 있는 칸 수는 주민마다 다르다)
    int MindSize { get { return nIn + nHid + nAct; } }   // 본 것 + 가운데 층 + 행동별 확률
    const int MaxMind = 300;

    // 한 프레임의 주민들
    class Crowd
    {
        public int n;
        public int[] id = new int[0];
        public float[] x = new float[0], y = new float[0], body = new float[0];
        public byte[] action = new byte[0], energy = new byte[0], wet = new byte[0], swim = new byte[0], water = new byte[0], speed = new byte[0], face = new byte[0], fov = new byte[0], nose = new byte[0], scent = new byte[0], meat = new byte[0], fur = new byte[0], feel = new byte[0], diet = new byte[0], memo = new byte[0], hid = new byte[0], night = new byte[0], absorb = new byte[0], grown = new byte[0], weak = new byte[0], hold = new byte[0], holdKind = new byte[0], swallow = new byte[0], tox = new byte[0], tol = new byte[0];
        public int[] gen = new int[0];
        public byte[] mind = new byte[0];
        public readonly Dictionary<int, int> index = new Dictionary<int, int>();

        public void Resize(int count)
        {
            n = count;
            if (id.Length >= count) return;
            int cap = Mathf.Max(count, id.Length * 2);
            id = new int[cap]; x = new float[cap]; y = new float[cap]; body = new float[cap];
            action = new byte[cap]; energy = new byte[cap]; gen = new int[cap];
            wet = new byte[cap]; swim = new byte[cap]; water = new byte[cap]; speed = new byte[cap]; face = new byte[cap]; fov = new byte[cap]; nose = new byte[cap]; scent = new byte[cap]; meat = new byte[cap]; fur = new byte[cap]; feel = new byte[cap]; diet = new byte[cap]; memo = new byte[cap]; hid = new byte[cap]; night = new byte[cap]; absorb = new byte[cap]; grown = new byte[cap]; weak = new byte[cap]; hold = new byte[cap]; holdKind = new byte[cap]; swallow = new byte[cap]; tox = new byte[cap * 3]; tol = new byte[cap * 3];
            mind = new byte[cap * MaxMind];
        }
    }

    string path;
    string runsRoot;
    readonly List<string> runs = new List<string>();   // runs 폴더에서 찾은 기록들
    Vector2 runsScroll;
    string error = "";
    string pieceWarn = "";                         // 조각의 이름 (해)과 안의 턴이 어긋날 때 알릴 글
    string baseRoot = ""; long baseTurn = 0;       // 앞서 연 조각의 세계와, 그 세계에서 "이름의 0해"에 해당하는 턴
    FileStream fs;
    int version, width, height, every, year, frameHead, day;
    float nightLight = 1f;
    int planeSize;
    long scanPos;
    readonly List<long> offsets = new List<long>();      // 프레임의 시작
    readonly List<long> crowdAt = new List<long>();      // 그 프레임에서 주민 정보가 시작하는 곳 (없으면 -1)
    readonly List<int> imageOf = new List<int>();        // 그 프레임에서 쓸 그림이 든 프레임
    int frameCount;

    Texture2D viewTex, heatTex, kindTex, terrainTex, white, disc;
    byte[] buf, packed = new byte[0], raw = new byte[0];
    Font font;
    const int FontSize = 14;

    bool active = true;
    bool playing = true;
    bool follow = false;     // 돌고 있는 기록의 맨 끝을 따라간다
    int mode = 0;            // 0 모습, 1 기온, 2 식물 종류, 3 지형
    float pos = 0f;
    int shown = -1, shownImage = -1;
    float scanTimer = 0f;
    List<string> pieceList = new List<string>();   // 조각으로 쌓인 세계를 볼 때: 그 세계의 조각 전부 (해의 차례)
    int pieceAt = -1;                              // 지금 보는 조각이 그 가운데 몇째인지
    readonly List<int> stepOf = new List<int>();         // 그 프레임의 턴
    int lapsePick = 0;                             // 타임랩스에서 볼 철: 0 = 둘 다, 1 = 한 해의 앞 반의 첫 장면만, 2 = 뒤 반의 첫 장면만
    bool sampleMode = false;                       // 표본을 골라 열었다: 그 표본 (1해)만 돌려 본다. 아니면 이어진 최근 기록을 본다
    float speedExp = 5f;     // 초당 2^speedExp 프레임
    int step;
    float season;
    bool showCreatures = true;

    Crowd now = new Crowd(), next = new Crowd();
    bool hasNext;
    int selectedId = -1;
    bool spectate = false;       // 관전 카메라: 알아서 주민을 골라 따라가고, 죽으면 다른 주민으로 옮겨 간다
    float specGoneAt = -1f;      // 따라가던 주민이 사라진 것을 처음 본 때 (없으면 -1)
    float specStay = 3f;         // 죽은 자리에 머무는 시간 (초). 설정 창에서 바꾼다
    float specTurnMin = 5f;      // 죽지 않아도 이만큼 따라갔으면 옮긴다 (분). specTimed가 켜져 있을 때만. 설정 창에서 바꾼다
    int specPick = 0;            // 고르기: 0 = 에너지 (다 자란 주민 가운데 가장 많은 주민), 1 = 랜덤 (살아 있는 주민 가운데 아무나)
    bool specTimed = false;      // 옮기기: 꺼짐 = 죽을 때만, 켜짐 = 시간으로도
    float specSince = 0f;        // 지금 주민을 따라가기 시작한 때
    int specLast = -1;           // 관전 카메라가 지금 따라가는 주민 (손으로 고른 주민으로 바뀌면 시간을 다시 잰다)
    bool specOver = false;       // 주민이 하나도 없다: 멸망 화면을 띄운다

    // 주민의 소리: 따라가는 주민이 한 일에 맞춰 짧은 소리를 낸다 (Assets/Resources/Sfx 의 wav. 없는 소리는 건너뛴다). 걷기와 돌기는 언제나 효과음이다 (목소리를 골라도).
    static readonly string[] SfxNames = { "mouth", "swallow", "spit", "bite", "bitten", "strain", "birth", "rest", "sniff", "step", "turn" };   // 냠, 꿀꺽, 퉤, 콱, 악, 끙, 뿅, 하암, 킁킁, 걷기, 돌기
    static readonly float[] SfxGap = { 0f, 0f, 0f, 0f, 0f, 0.3f, 0f, 2f, 1f, 0f, 0f };        // 같은 소리를 다시 내기까지 쉬는 시간 (초): 쉬기와 킁킁은 이어서 고르는 일이 많다
    static readonly float[] SfxLoud = { 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 0.35f, 0.35f };  // 소리의 크기: 행동의 소리는 다 같게, 걷기와 돌기만 작게
    const int SfxMouth = 0, SfxSwallow = 1, SfxSpit = 2, SfxBite = 3, SfxBitten = 4, SfxStrain = 5, SfxBirth = 6, SfxRest = 7, SfxSniff = 8, SfxStep = 9, SfxTurn = 10;
    bool sfxOn = true;
    int sfxKind = 0;             // 0 = 효과음 (Sfx/cute), 1 = 목소리 (Sfx/voice)
    AudioSource sfx, sfxFeet;   // sfx: 행동의 소리 (한 번에 하나: 나고 있는 동안의 행동은 소리가 없다), sfxFeet: 걷기와 돌기 (겹쳐도 된다)
    AudioClip[] sfxClips;
    AudioClip[][] sfxMore;   // 같은 행동의 다른 소리들 (이름 뒤에 _2, _3 ... 이 붙은 파일). 있으면 틀 때마다 아무거나 하나를 고른다
    float sfxPlayedLen;      // 방금 튼 행동 소리의 길이
    AudioClip[][] sfxGrown;  // 둘째 목소리 (Sfx/voice_calm, 단아한 쪽). 없는 행동은 첫째 목소리 (Sfx/voice, 귀여운 쪽)를 쓴다
    bool sfxIsGrown;         // 따라가는 주민이 둘째 목소리인가: 주민 번호가 짝수면 둘째, 홀수면 첫째 (주민마다 목소리가 하나로 정해진다)
    float[] sfxLast;
    int sfxFrame = -1, sfxId = -1, sfxHold, sfxWeak, sfxEnergy, sfxWet; float sfxX, sfxY;   // 바로 앞 장면의 그 주민 (입에 든 양, 낳은 뒤 약해진 정도, 에너지, 물기)
    // 목소리가 날 때 주민의 머리 위에 잠깐 뜨는 말 (입도 몸짓도 없는 주민이 소리만 내면 누가 말하는지 안 보인다). 소리가 실제로 난 때만 뜬다
    static readonly string[] SayKo = { "누리?", "누누리!", "누릿", "누리!", "누릿!", "누...리?", "누리누리!", "누~리~", "누누" };
    static readonly string[] SayEn = { "Nuri?", "Nunuri!", "Nurit", "Nuri!", "Nurit!", "Nu...ri?", "Nuri-nuri!", "Nu~ri~", "Nunu" };
    int sayQ = -1, sayId = -1; float sayAt, sayLen;
    // 행동마다의 몸짓: 소리가 나는 동안 따라가는 주민의 몸이 그 행동답게 움직인다 (위에서 본 동그란 몸이라 옮기기, 키우기, 납작하게 하기로만)
    const bool Gestures = true;
    int sfxLater = -1; float sfxLaterAt;                                    // 조금 있다가 낼 소리 (냠 다음의 꿀꺽)
    int overPhase = 0;           // 멸망 뒤의 흐름: 0 없음, 1 멸망 글, 2 그 세상의 타임랩스를 한 번 트는 중, 3 다 틀고 다시 멸망 글 (끝)
    float overAt = 0f;           // 멸망 글을 띄운 때
    float overWait = 10f;        // 멸망 글을 이만큼 띄워 둔 뒤 타임랩스로 넘어간다 (초). 설정 창에서 바꾼다
    float lapseFps = 8f;         // 멸망 뒤 타임랩스의 빠르기 (초당 장면 수, 한 장면이 반 해). 설정 창에서 바꾼다
    // 화면의 크기에 맞춰 단추와 글을 키운다: 세로 1080을 1배로 보고 0.25 단위로 (4K면 2배). uiUser는 설정 창에서 그 위에 곱하는 값
    float uiUser = 1f;
    float UiScale { get { return Mathf.Max(0.5f, Mathf.Round(Mathf.Max(1f, Screen.height / 1080f) * 4f) / 4f * uiUser); } }
    float SW { get { return Screen.width / UiScale; } }    // 키우기 전의 눈금으로 본 화면 너비 (화면의 자리는 모두 이 눈금으로 잡는다)
    float SH { get { return Screen.height / UiScale; } }
    bool lapseLoop = false;      // 멸망 뒤 타임랩스: 꺼짐 = 한 번 틀고 마지막 장면에 멈춤, 켜짐 = 되풀이
    string overLapse = "";       // 틀고 있는 타임랩스 파일 (못 틀었으면 멸망 글에 머무는 기록)
    float overLived = 0f; int overGen = 0;   // 멸망 글에 적을 산 해 (누리력으로, 왼쪽 위와 같게)와 세대. 멸망 글이 처음 뜰 때 한 번 정한다
    int genSeen = 0, genShown = -1;   // 이 세상에서 뷰어가 본 가장 깊은 세대 (멸망 화면에 적는다)
    string genRoot = "";
    Vector2 pressAt;

    float zoom = 4f;         // 1 = 세계가 자세한 지도를 꼭 채움. 처음에는 가까이에서 본다.
    Vector2 center = new Vector2(0.5f, 0.5f);   // 화면 가운데가 보는 곳 (0~1, y는 아래가 0)

    static readonly string[] ActionNames =
    {
        "걷기 (북)", "걷기 (북동)", "걷기 (동)", "걷기 (남동)", "걷기 (남)", "걷기 (남서)", "걷기 (서)", "걷기 (북서)",
        "입에 넣기", "쉬기", "번식", "물기"
    };
    static readonly string[] ActionNames8En = { "Forward", "Turn left", "Turn right", "Mouth", "Rest", "Breed", "Bite", "Sniff", "Spit" };
    static readonly string[] ActionNames8 = { "앞으로", "왼쪽 돌기", "오른쪽 돌기", "입에 넣기", "쉬기", "번식", "물기", "킁킁", "뱉기" };
    static readonly int[] FaceX = { 0, 1, 1, 1, 0, -1, -1, -1 }, FaceY = { -1, -1, 0, 1, 1, 1, 0, -1 };

    void Start()
    {
        runsRoot = FindRunsRoot();
        FindRuns();
        string def = Path.Combine(runsRoot, "life", "seed1", "world.nurw");
        path = PlayerPrefs.GetString(PrefKey, def);
        sampleMode = IsPiece(path) && InSamples(path);
        english = PlayerPrefs.GetInt(LangKey, Application.systemLanguage == SystemLanguage.Korean ? 0 : 1) == 1;   // 고른 적이 없으면 컴퓨터의 언어를 따른다 (한국어가 아니면 영어)
        specPick = PlayerPrefs.GetInt(SpecPickKey, 0);
        specTimed = PlayerPrefs.GetInt(SpecTimedKey, 0) == 1;
        specStay = Mathf.Clamp(PlayerPrefs.GetFloat(SpecStayKey, 3f), 0f, 10f);
        specTurnMin = Mathf.Clamp(PlayerPrefs.GetFloat(SpecTurnKey, 5f), 1f, 30f);
        overWait = Mathf.Clamp(PlayerPrefs.GetFloat(OverWaitKey, 10f), 3f, 60f);
        lapseFps = Mathf.Clamp(PlayerPrefs.GetFloat(LapseFpsKey, 8f), 1f, 32f);
        lapseLoop = PlayerPrefs.GetInt(LapseLoopKey, 0) == 1;
        uiUser = Mathf.Clamp(PlayerPrefs.GetFloat(UiScaleKey, 1f), 0.5f, 2f);
        sfxOn = PlayerPrefs.GetInt(SfxKey, 1) == 1;
        sfxKind = PlayerPrefs.GetInt(SfxKindKey, 0);
        SfxReady();
        // 글꼴: Pretendard (SIL Open Font License 1.1, Assets/Resources/Fonts 에 허락 글과 같이 있다). 컴퓨터에 깔린 글꼴은 쓰지 않는다
        font = Resources.Load<Font>("Fonts/Pretendard-Regular");
        white = Texture2D.whiteTexture;
        disc = MakeDisc();
        shade = MakeShade();
        MakeIcons();
        Open();
    }

    // runs 폴더: 뷰어가 있는 자리에서 위로 올라가며 처음 만나는 runs 폴더.
    //   Unity 안에서는 NuriViewer/Assets 의 두 칸 위, 빌드한 뷰어는 exe가 놓인 자리에 따라 다르다 (NuriViewer/output 이면 세 칸 위)
    static string FindRunsRoot()
    {
        string d = Path.GetFullPath(Application.dataPath);
        for (int i = 0; i < 6 && d != null; i++)
        {
            d = Path.GetDirectoryName(d);
            if (d == null) break;
            string r = Path.Combine(d, "runs");
            if (Directory.Exists(r)) return r;
        }
        return Path.GetFullPath(Path.Combine(Application.dataPath, "../../runs"));
    }

    // runs 폴더 아래의 기록 파일을 찾는다 (새로 쓴 것이 위로)
    void FindRuns()
    {
        runs.Clear();
        try
        {
            if (!Directory.Exists(runsRoot)) return;
            var all = Directory.GetFiles(runsRoot, "*.nurw", SearchOption.AllDirectories);
            var found = new List<string>();
            var when = new Dictionary<string, DateTime>();
            var first = new Dictionary<string, string>();   // 조각으로 쌓인 세계는 한 줄로: 세계 폴더 → 가장 이른 조각
            foreach (string f in all)
            {
                DateTime t = File.GetLastWriteTimeUtc(f);
                if (!IsPiece(f)) { found.Add(f); when[f] = t; continue; }
                string root = PieceGroup(f);   // 목록의 한 줄: 세계의 최근 기록, 또는 표본 하나
                if (!first.ContainsKey(root)) { first[root] = f; when[root] = t; }
                else
                {
                    if (PieceYear(f) < PieceYear(first[root])) first[root] = f;
                    if (t > when[root]) when[root] = t;
                }
            }
            foreach (var kv in first) { found.Add(kv.Value); when[kv.Value] = when[kv.Key]; }
            found.Sort((a, b) => when[b].CompareTo(when[a]));
            runs.AddRange(found);
        }
        catch (Exception) { }
    }

    // 조각 파일: 끝없이 도는 세계의 기록은 반 해짜리 파일로 나뉘어 쌓인다.
    //   <세계>/pieces/y000100.5.nurw (최근 것), <세계>/samples/100year/y000100.0.nurw (지우지 않는 표본)
    // 이름의 숫자가 그 조각이 시작하는 해다. 이름으로 차례를 세운다.
    static bool IsPiece(string p)
    {
        if (string.IsNullOrEmpty(p)) return false;
        string name = Path.GetFileName(p);
        if (!name.StartsWith("y") || !name.EndsWith(".nurw")) return false;
        string d = Path.GetDirectoryName(p);
        if (d == null) return false;
        if (Path.GetFileName(d) == "pieces") return true;
        string up = Path.GetDirectoryName(d);
        return up != null && Path.GetFileName(up) == "samples";
    }

    static bool InSamples(string p)
    {
        string d = Path.GetDirectoryName(p);
        return d != null && Path.GetFileName(d) != "pieces";
    }

    // 같이 묶이는 조각들의 폴더: 표본이면 그 표본의 폴더 (samples/100year), 아니면 pieces
    static string PieceGroup(string p)
    {
        return InSamples(p) ? Path.GetDirectoryName(p) : Path.Combine(WorldRoot(p), "pieces");
    }

    static string WorldRoot(string p)
    {
        string d = Path.GetDirectoryName(p);
        return Path.GetFileName(d) == "pieces" ? Path.GetDirectoryName(d) : Path.GetDirectoryName(Path.GetDirectoryName(d));
    }

    static double PieceYear(string p)
    {
        double y;
        string s = Path.GetFileNameWithoutExtension(p).Substring(1);
        return double.TryParse(s, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out y) ? y : -1.0;
    }

    static List<string> PiecesOf(string p)
    {
        var list = new List<string>();
        try
        {
            string root = WorldRoot(p);
            string a = Path.Combine(root, "pieces"), b = Path.Combine(root, "samples");
            if (Directory.Exists(a)) list.AddRange(Directory.GetFiles(a, "y*.nurw"));
            if (Directory.Exists(b)) list.AddRange(Directory.GetFiles(b, "y*.nurw", SearchOption.AllDirectories));
            list.Sort((x, y) => PieceYear(x).CompareTo(PieceYear(y)));
        }
        catch (Exception) { }
        return list;
    }

    // 앞 (step = -1)이나 뒤 (+1)의 조각. 보던 조각이 표본 폴더로 옮겨져도 해로 찾는다. 없으면 null
    static string NeighborPiece(string p, int step)
    {
        var list = PiecesOf(p);
        double me = PieceYear(p);
        int at = list.FindIndex(x => PieceYear(x) == me);
        int to = at + step;
        return at >= 0 && to >= 0 && to < list.Count ? list[to] : null;
    }

    static string LastPiece(string p)
    {
        var list = PiecesOf(p);
        return list.Count > 0 ? list[list.Count - 1] : null;
    }

    void RefreshPieces()
    {
        pieceList = new List<string>();
        pieceAt = -1;
        if (!IsPiece(path)) return;
        var all = PiecesOf(path);
        double me = PieceYear(path);
        int at = all.FindIndex(x => PieceYear(x) == me);
        if (at < 0) return;
        if (sampleMode && InSamples(all[at]))
        {
            // 표본: 그 표본의 폴더에 든 조각만 (1해)
            string dir = Path.GetDirectoryName(all[at]);
            pieceList = all.FindAll(x => Path.GetDirectoryName(x) == dir);
        }
        else
        {
            // 이어진 기록: 반 해씩 끊기지 않고 이어지는 조각들만. 해가 건너뛰는 데서 끊는다
            int a = at, b = at;
            while (a > 0 && PieceYear(all[a]) - PieceYear(all[a - 1]) < 0.75) a--;
            while (b < all.Count - 1 && PieceYear(all[b + 1]) - PieceYear(all[b]) < 0.75) b++;
            pieceList = all.GetRange(a, b - a + 1);
        }
        pieceAt = pieceList.FindIndex(x => PieceYear(x) == me);
    }

    // 다른 조각으로 넘어간다. 따라가던 주민은 그대로 따라간다
    void SwitchPiece(string p)
    {
        int sel = selectedId;
        path = p;
        Open();
        selectedId = sel;
    }

    // 기록의 종류 (기록 고르기의 탭): 0 최근 기록, 1 표본, 2 타임랩스, 3 그 밖 (한 파일짜리)
    static int RunKind(string f)
    {
        if (IsPiece(f)) return InSamples(f) ? 1 : 0;
        return Path.GetFileName(f) == "timelapse.nurw" ? 2 : 3;
    }

    string RunName(string full)
    {
        if (IsPiece(full))
        {
            string root = WorldRoot(full);
            if (root.StartsWith(runsRoot)) root = root.Substring(runsRoot.Length).TrimStart('\\', '/');
            root = root.Replace('\\', '/');
            if (InSamples(full)) return root + "  " + Path.GetFileName(Path.GetDirectoryName(full)) + T(" 표본", " sample");
            return root + T("  최근 기록", "  recent");
        }
        string dir = Path.GetDirectoryName(full);
        if (dir.StartsWith(runsRoot)) dir = dir.Substring(runsRoot.Length).TrimStart('\\', '/');
        return dir.Replace('\\', '/');
    }

    static Texture2D MakeDisc()
    {
        const int s = 32;
        var t = new Texture2D(s, s, TextureFormat.RGBA32, false);
        var px = new Color32[s * s];
        float c = (s - 1) / 2f;
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                float d = Mathf.Sqrt((x - c) * (x - c) + (y - c) * (y - c)) / c;
                byte a = (byte)(255f * Mathf.Clamp01((1f - d) * 6f));
                px[y * s + x] = new Color32(255, 255, 255, a);
            }
        t.SetPixels32(px);
        t.Apply(false);
        return t;
    }

    void OnDestroy() { Close(); }

    void Close()
    {
        if (fs != null) { fs.Dispose(); fs = null; }
    }

    Texture2D MakeTex()
    {
        var t = new Texture2D(width, height, TextureFormat.RGB24, false);
        t.filterMode = FilterMode.Point;
        t.wrapMode = TextureWrapMode.Repeat;
        return t;
    }

    void Open()
    {
        Close();
        error = "";
        try
        {
            fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);   // 코어가 이 파일을 옮기거나 지워도 막지 않는다
            var head = new byte[FileHead];
            ReadFully(head, FileHead);
            if (head[0] != 'N' || head[1] != 'U' || head[2] != 'R' || head[3] != 'W') throw new Exception(T("세계 기록 파일(.nurw)이 아니다", "Not a world recording (.nurw)"));
            version = BitConverter.ToInt32(head, 4);
            if (version < 2 || version > 23) throw new Exception(T("모르는 형식 버전: ", "Unknown format version: ") + version);
            nIn = version >= 16 ? 229 : version >= 14 ? 180 : version >= 13 ? 172 : version >= 12 ? 147 : version >= 11 ? 144 : version >= 10 ? 131 : version >= 9 ? 130 : version >= 8 ? 106 : version >= 6 ? 103 : 102;
            nAct = version >= 22 ? 9 : version >= 17 ? 8 : version >= 8 ? 7 : version >= 7 ? 12 : 11;
            nHid = version >= 15 ? 32 : 16;
            mindAt = version >= 22 ? 43 : version >= 21 ? 40 : version >= 20 ? 38 : version >= 19 ? 37 : version >= 15 ? 36 : version >= 14 ? 35 : version >= 11 ? 34 : version >= 10 ? 27 : version >= 9 ? 25 : version >= 8 ? 22 : 20;   // v8: 향한 쪽과 시야각이 더해짐
            creatureSize = version >= 5 ? mindAt + MindSize : version >= 4 ? 20 : 16;
            frameHead = version == 2 ? 12 : 16;
            width = BitConverter.ToInt32(head, 8);
            height = BitConverter.ToInt32(head, 12);
            every = BitConverter.ToInt32(head, 16);
            year = BitConverter.ToInt32(head, 20);
            day = 0; nightLight = 1f;
            if (version >= 18) { var more = new byte[8]; ReadFully(more, 8); day = BitConverter.ToInt32(more, 0); nightLight = BitConverter.ToInt32(more, 4) / 1000f; }   // v18: 밤낮
            reproGrown = 0f;
            if (version >= 21) { var more = new byte[4]; ReadFully(more, 4); reproGrown = BitConverter.ToInt32(more, 0) / 1000f; }   // v21: 낳을 수 있는 크기의 선
            lifeStart = -1;
            if (version >= 23) { var more = new byte[4]; ReadFully(more, 4); lifeStart = BitConverter.ToInt32(more, 0); }   // v23: 주민을 올린 턴
            planeSize = width * height * 3;
            buf = new byte[planeSize];
            offsets.Clear(); crowdAt.Clear(); imageOf.Clear(); stepOf.Clear();
            frameCount = 0;

            viewTex = MakeTex(); heatTex = MakeTex(); kindTex = MakeTex(); terrainTex = MakeTex();
            ReadPlane(terrainTex);
            scanPos = fs.Position;
            Scan();
            shown = -1; shownImage = -1;
            pos = 0f;
            selectedId = -1;
            now.n = 0; next.n = 0; hasNext = false;
            PlayerPrefs.SetString(PrefKey, path);
            RefreshPieces();
            CheckPieceName();
        }
        catch (Exception e)
        {
            error = e.Message;
            Close();
        }
    }

    // 조각의 이름은 그 조각이 시작하는 해다. 안에 든 첫 장면의 턴과 맞는지 본다.
    //   이름의 해 × 한 해의 턴을 첫 장면의 턴에서 빼면 "주민을 올린 턴"이 나온다. 이것은 온 해여야 하고, 같은 세계의 조각이면 다 같아야 한다.
    void CheckPieceName()
    {
        pieceWarn = "";
        if (!IsPiece(path) || frameCount == 0 || year <= 0) return;
        long named = (long)Math.Round(PieceYear(path) * year);
        long b = stepOf[0] - 1 - named;
        string root = WorldRoot(path);
        string name = Path.GetFileName(path);
        if (b < 0 || b % year != 0)
            pieceWarn = T("주의: 조각 " + name + "의 이름과 안의 턴이 맞지 않는다 (첫 장면의 턴 " + stepOf[0] + ")", "Warning: piece " + name + " does not match the turns inside it (first frame at turn " + stepOf[0] + ")");
        else if (root == baseRoot && b != baseTurn)
            pieceWarn = T("주의: 조각 " + name + "은 앞의 조각과 해가 이어지지 않는다 (" + ((b - baseTurn) / (double)year).ToString("0.#") + "해 어긋남)", "Warning: piece " + name + " is out of step with the previous piece (off by " + ((b - baseTurn) / (double)year).ToString("0.#") + " years)");
        else { baseRoot = root; baseTurn = b; }
    }

    // 아직 세지 않은 프레임을 센다. 코어가 쓰는 중이어도 다 쓰인 프레임까지만 센다.
    void Scan()
    {
        var h = new byte[16];
        var four = new byte[4];
        long len = fs.Length;
        while (scanPos + frameHead <= len)
        {
            fs.Seek(scanPos, SeekOrigin.Begin);
            if (fs.Read(h, 0, frameHead) != frameHead) break;
            int body = BitConverter.ToInt32(h, 8);
            if (body <= 0 || scanPos + frameHead + body > len) break;
            bool images = version == 2 || (BitConverter.ToInt32(h, 12) & 1) != 0;
            long at = scanPos + frameHead;
            if (images)
            {
                // 그림 3장을 건너뛴 곳이 주민 정보의 시작
                for (int k = 0; k < 3; k++)
                {
                    fs.Seek(at, SeekOrigin.Begin);
                    if (fs.Read(four, 0, 4) != 4) return;
                    at += 4 + BitConverter.ToInt32(four, 0);
                }
            }
            offsets.Add(scanPos);
            stepOf.Add(BitConverter.ToInt32(h, 0));
            crowdAt.Add(version == 2 ? -1 : at);
            imageOf.Add(images ? offsets.Count - 1 : (imageOf.Count > 0 ? imageOf[imageOf.Count - 1] : -1));
            scanPos += frameHead + body;
        }
        frameCount = offsets.Count;
    }

    void ReadFully(byte[] dst, int n)
    {
        int got = 0;
        while (got < n)
        {
            int r = fs.Read(dst, got, n - got);
            if (r <= 0) throw new Exception(T("파일이 중간에 끊겼다", "The file ends in the middle"));
            got += r;
        }
    }

    // 그림 1장: 압축한 길이 + 압축한 바이트
    void ReadPlane(Texture2D tex)
    {
        var lenBytes = new byte[4];
        ReadFully(lenBytes, 4);
        int n = BitConverter.ToInt32(lenBytes, 0);
        if (n <= 0 || n > planeSize * 2) throw new Exception(T("그림 길이가 이상하다", "Bad image length"));
        if (packed.Length < n) packed = new byte[n];
        ReadFully(packed, n);
        using (var ms = new MemoryStream(packed, 0, n))
        using (var z = new DeflateStream(ms, CompressionMode.Decompress))
        {
            int got = 0;
            while (got < planeSize)
            {
                int r = z.Read(buf, got, planeSize - got);
                if (r <= 0) throw new Exception(T("그림을 풀다가 끊겼다", "The image data ends early"));
                got += r;
            }
        }
        tex.LoadRawTextureData(buf);
        tex.Apply(false);
    }

    void ReadCrowd(int idx, Crowd c)
    {
        c.n = 0;
        c.index.Clear();
        if (idx < 0 || idx >= frameCount || crowdAt[idx] < 0) return;
        fs.Seek(crowdAt[idx], SeekOrigin.Begin);
        var four = new byte[4];
        ReadFully(four, 4);
        int n = BitConverter.ToInt32(four, 0);
        if (n < 0 || n > 2000000) throw new Exception(T("주민 수가 이상하다", "Bad resident count"));
        c.Resize(n);
        int bytes = n * creatureSize;
        if (raw.Length < bytes) raw = new byte[Mathf.Max(bytes, raw.Length * 2)];
        if (bytes > 0) ReadFully(raw, bytes);
        for (int i = 0; i < n; i++)
        {
            int o = i * creatureSize;
            c.id[i] = BitConverter.ToInt32(raw, o);
            c.x[i] = BitConverter.ToUInt16(raw, o + 4);
            c.y[i] = BitConverter.ToUInt16(raw, o + 6);
            c.body[i] = BitConverter.ToSingle(raw, o + 8);
            c.action[i] = raw[o + 12];
            c.energy[i] = raw[o + 13];
            c.gen[i] = BitConverter.ToUInt16(raw, o + 14);
            if (creatureSize >= 20) { c.wet[i] = raw[o + 16]; c.swim[i] = raw[o + 17]; c.water[i] = raw[o + 18]; c.speed[i] = raw[o + 19]; }
            else { c.wet[i] = 255; c.swim[i] = 0; c.water[i] = 0; c.speed[i] = 0; }
            if (version >= 8) { c.face[i] = raw[o + 20]; c.fov[i] = raw[o + 21]; } else { c.face[i] = 255; c.fov[i] = 0; }
            if (version >= 9) { c.nose[i] = raw[o + 22]; c.scent[i] = raw[o + 23]; c.meat[i] = raw[o + 24]; }
            if (version >= 10) { c.fur[i] = raw[o + 25]; c.feel[i] = raw[o + 26]; }
            if (version >= 11) { c.diet[i] = raw[o + 27]; for (int q = 0; q < 3; q++) { c.tox[i * 3 + q] = raw[o + 28 + q]; c.tol[i * 3 + q] = raw[o + 31 + q]; } }
            if (version >= 14) c.memo[i] = raw[o + 34];
            if (version >= 15) c.hid[i] = raw[o + 35];
            if (version >= 19) c.night[i] = raw[o + 36];
            if (version >= 20) c.absorb[i] = raw[o + 37];   // v20: 흡수
            if (version >= 21) { c.grown[i] = raw[o + 38]; c.weak[i] = raw[o + 39]; }   // v21: 자란 정도, 낳은 뒤 약해진 정도
            if (version >= 22) { c.hold[i] = raw[o + 40]; c.holdKind[i] = raw[o + 41]; c.swallow[i] = raw[o + 42]; }   // v22: 입에 든 것, 삼킴
            if (version >= 5) Buffer.BlockCopy(raw, o + mindAt, c.mind, i * MindSize, MindSize);
            c.index[c.id[i]] = i;
        }
    }

    void Show(int idx)
    {
        if (idx == shown || idx < 0 || idx >= frameCount) return;
        try
        {
            var h = new byte[16];
            fs.Seek(offsets[idx], SeekOrigin.Begin);
            ReadFully(h, frameHead);
            step = BitConverter.ToInt32(h, 0);
            season = BitConverter.ToSingle(h, 4);

            int img = imageOf[idx];
            if (img >= 0 && img != shownImage)
            {
                fs.Seek(offsets[img] + frameHead, SeekOrigin.Begin);
                ReadPlane(viewTex);
                ReadPlane(heatTex);
                ReadPlane(kindTex);
                shownImage = img;
            }
            ReadCrowd(idx, now);
            hasNext = idx + 1 < frameCount;
            if (hasNext) ReadCrowd(idx + 1, next); else next.n = 0;
            shown = idx;
            Sfx(idx);
        }
        catch (Exception e) { error = e.Message; }
    }

    // 소리를 낼 채비. 에디터에서 트는 중에 코드가 다시 읽히면 이것들이 비므로, 소리를 낼 때마다 비었는지 보고 다시 갖춘다.
    void SfxReady()
    {
        if (sfx != null && sfxFeet != null && sfxClips != null && sfxMore != null && sfxGrown != null && sfxLast != null) return;
        var have = gameObject.GetComponents<AudioSource>();
        sfx = have.Length > 0 ? have[0] : gameObject.AddComponent<AudioSource>();
        sfxFeet = have.Length > 1 ? have[1] : gameObject.AddComponent<AudioSource>();
        sfx.playOnAwake = false; sfx.spatialBlend = 0f; sfx.loop = false;
        sfxFeet.playOnAwake = false; sfxFeet.spatialBlend = 0f;
        if (FindAnyObjectByType<AudioListener>() == null) gameObject.AddComponent<AudioListener>();
        sfxClips = new AudioClip[SfxNames.Length];
        sfxLast = new float[SfxNames.Length];
        sfxMore = new AudioClip[SfxNames.Length][];
        sfxGrown = new AudioClip[SfxNames.Length][];
        for (int q = 0; q < SfxNames.Length; q++)
        {
            string at = "Sfx/" + (sfxKind == 1 && q < SfxStep ? "voice/" : "cute/") + SfxNames[q];
            sfxClips[q] = Resources.Load<AudioClip>(at);
            var more = new List<AudioClip>();
            if (sfxClips[q] != null) more.Add(sfxClips[q]);
            for (int k = 2; k <= 6; k++) { var c = Resources.Load<AudioClip>(at + "_" + k); if (c == null) break; more.Add(c); }
            sfxMore[q] = more.ToArray();
            var big = new List<AudioClip>();
            if (sfxKind == 1 && q < SfxStep)
            {
                string g = "Sfx/voice_calm/" + SfxNames[q];
                var c0 = Resources.Load<AudioClip>(g);
                if (c0 != null) big.Add(c0);
                for (int k = 2; k <= 6 && c0 != null; k++) { var c = Resources.Load<AudioClip>(g + "_" + k); if (c == null) break; big.Add(c); }
            }
            sfxGrown[q] = big.ToArray();
            sfxLast[q] = -100f;
        }
    }

    void Play(int q, float after = 0f)
    {
        SfxReady();
        if (after > 0f) { sfxLater = q; sfxLaterAt = Time.unscaledTime + after; return; }
        bool grownHas = sfxIsGrown && q < SfxStep && sfxGrown[q].Length > 0;   // 첫째 목소리에 없는 소리도 둘째 목소리에 있으면 난다
        if ((sfxClips[q] == null && !grownHas) || Time.unscaledTime - sfxLast[q] < SfxGap[q]) return;
        if (q >= SfxStep) { sfxFeet.PlayOneShot(sfxClips[q], SfxLoud[q]); return; }
        // 앞의 소리가 아직 나고 있으면 새 소리는 버린다 (끊고 새로 내면 빠르게 틀 때 앞 글자만 쌓인다: "누누누누리")
        if (sfx.isPlaying) return;
        sfxLast[q] = Time.unscaledTime;
        var pick = grownHas ? sfxGrown[q] : sfxMore[q];   // 짝수 번호면 둘째 목소리 (있을 때)
        sfx.clip = pick.Length > 1 ? pick[UnityEngine.Random.Range(0, pick.Length)] : (pick.Length == 1 ? pick[0] : sfxClips[q]);
        sfxPlayedLen = sfx.clip.length;
        sfx.volume = SfxLoud[q];
        sfx.Play();
        if (sfxKind == 1) { sayQ = q; sayId = selectedId; sayAt = Time.unscaledTime; sayLen = sfxPlayedLen; }
    }

    // 따라가는 주민이 이 장면에서 한 일에 소리를 낸다. 바로 앞 장면에서 이어 온 때만 (건너뛰거나 되감으면 내지 않는다. 끝을 따라갈 때는 아래를 본다).
    void Sfx(int idx)
    {
        int i;
        if (!sfxOn || version < 22 || selectedId < 0 || !now.index.TryGetValue(selectedId, out i)) { sfxFrame = -1; return; }
        int hold = now.hold[i], weak = now.weak[i], energy = now.energy[i], wet = now.wet[i], a = now.action[i];
        sfxIsGrown = selectedId % 2 == 0;
        // 이어서 틀 때는 바로 앞 장면에서 온 때만. 끝을 따라갈 때는 장면이 몇 개씩 한꺼번에 늘어나므로 조금 건너뛴 것도 이어진 것으로 본다.
        if (sfxId == selectedId && sfxFrame >= 0 && (idx == sfxFrame + 1 || (follow && idx > sfxFrame && idx - sfxFrame <= 16)))
        {
            bool born = weak > sfxWeak + 8;                                  // 낳으면 약해진 정도가 확 오른다
            bool ate = a == 3 && now.swallow[i] != 0 && hold == 0 && (energy > sfxEnergy || wet > sfxWet);   // 넣자마자 삼킴: 에너지나 물기가 찼을 때만
            bool gulp = (sfxHold > 0 && hold == 0 && a != 8) || ate;         // 입에 들었던 것이 없어졌다 (뱉은 것이 아니면 삼킨 것)
            if ((now.water[i] & 4) != 0) Play(SfxBitten);
            if (born) Play(SfxBirth);
            else if (a == 5) Play(SfxStrain);
            if (a == 3) { sfxPlayedLen = 0f; Play(SfxMouth); if (gulp) Play(SfxSwallow, sfxPlayedLen + 0.03f); }   // 꿀꺽은 냠이 끝난 바로 뒤에
            else if (gulp) Play(SfxSwallow);
            if (a == 8) Play(SfxSpit);   // 입이 비어 있어도 (입에 넣기도 고르기만 하면 소리가 난다)
            if (a == 6) Play(SfxBite);
            if (a == 4) Play(SfxRest);
            if (a == 7) Play(SfxSniff);
            if (a == 0 && (now.x[i] != sfxX || now.y[i] != sfxY)) Play(SfxStep);   // 앞으로: 자리가 바뀌었을 때만 (막혀서 못 간 걸음은 소리가 없다)
            if (a == 1 || a == 2) Play(SfxTurn);
        }
        sfxFrame = idx; sfxId = selectedId; sfxHold = hold; sfxWeak = weak; sfxEnergy = energy; sfxWet = wet; sfxX = now.x[i]; sfxY = now.y[i];
    }

    // 재생과 정지. 끝을 따라가는 중이면 따라가기를 풀고 그 자리에 멈춘다 (따라가는 동안은 언제나 맨 끝을 보여 주므로 정지가 듣지 않았다).
    void TogglePlay()
    {
        if (follow) { follow = false; playing = false; }
        else playing = !playing;
    }

    void Update()
    {
        if (sfxLater >= 0 && Time.unscaledTime >= sfxLaterAt) { int q = sfxLater; sfxLater = -1; if (sfxOn) Play(q); }
        if (fs == null || !active) return;
        scanTimer += Time.unscaledDeltaTime;
        if (scanTimer > 0.5f)
        {
            scanTimer = 0f;
            Scan();
            RefreshPieces();
            if (follow && IsPiece(path))
            {
                // 끝을 따라갈 때: 더 새 조각이 생겼으면 그리로 넘어간다
                string last = LastPiece(path);
                if (last != null && PieceYear(last) > PieceYear(path)) { sampleMode = false; SwitchPiece(last); if (fs == null) return; }
            }
        }
        if (frameCount == 0) return;
        if (follow) pos = frameCount - 1;
        else if (playing)
        {
            pos += Time.unscaledDeltaTime * (overPhase == 2 ? lapseFps : Mathf.Pow(2f, speedExp));
            if (pos > frameCount - 1 && overPhase == 2)
            {
                // 멸망 뒤의 타임랩스: 되풀이가 아니면 한 번만 틀고 마지막 장면에 멈춘다 (멸망 글은 내내 떠 있다)
                if (lapseLoop) pos = 0f;
                else { pos = frameCount - 1; playing = false; overPhase = 3; }
            }
            else if (pos > frameCount - 1)   // 마지막 장면을 넘으면 (아래에서 pos를 마지막 장면에 묶으니 frameCount에는 닿지 못한다)
            {
                // 조각이면 같이 묶인 것 (표본 1해, 또는 이어진 기록) 안에서 다음 조각으로. 그 끝에서는 그 처음으로 돌아간다
                if (pieceAt >= 0 && pieceList.Count > 1) { SwitchPiece(pieceList[(pieceAt + 1) % pieceList.Count]); if (fs == null || frameCount == 0) return; }
                pos = 0f;
            }
        }
        pos = Mathf.Clamp(pos, 0f, frameCount - 1);
        if (IsLapse && lapsePick > 0 && LapseHalf((int)pos) != lapsePick - 1)
        {
            // 고른 철의 장면이 아니면 그다음 장면으로 (끝이면 처음으로)
            int k = (int)pos;
            for (int n = 0; n < frameCount && LapseHalf(k) != lapsePick - 1; n++) k = (k + 1) % frameCount;
            pos = k;
        }
        Show((int)pos);
        TrackGen();
        WatchEnd();
        Spectate();
    }

    // 뷰어가 이 세상에서 본 가장 깊은 세대. 주민이 0인 장면에는 세대가 없으므로 그 앞에서 본 값을 쓴다
    void TrackGen()
    {
        string root = IsPiece(path) ? WorldRoot(path) : path;
        if (root != genRoot) { genRoot = root; genSeen = 0; genShown = -1; aliveStep = 0; }
        if (shown == genShown && pieceAt == genPiece) return;
        genShown = shown; genPiece = pieceAt;
        for (int i = 0; i < now.n; i++) if (now.gen[i] > genSeen) genSeen = now.gen[i];
        if (now.n > 0 && step > aliveStep) aliveStep = step;
    }
    int genPiece = -1;
    int aliveStep = 0;   // 주민이 있던 장면 가운데 뷰어가 본 가장 늦은 턴 (멸망 화면의 "몇 해를 살았다")

    // 관전 카메라. 고르는 주민: 다 자란 주민 가운데 에너지가 가장 많은 주민 (다 자란 주민이 없으면 모두 가운데서), 또는 랜덤.
    // 따라가던 주민이 죽으면 그 자리에 specStay초 머문 뒤 다음 주민으로 옮긴다. specTimed가 켜져 있으면 specTurnMin분이 지나도 옮긴다
    void Spectate()
    {
        if (!spectate || frameCount == 0) return;
        if (overPhase >= 2) { selectedId = -1; return; }   // 멸망 뒤의 타임랩스: 주민을 고르지 않고 세계 전체를 보여 준다
        int skip = -1;   // 시간이 다 되어 옮길 때: 지금 따라가던 주민은 고르지 않는다
        if (selectedId >= 0 && now.index.ContainsKey(selectedId))
        {
            specGoneAt = -1f;
            if (selectedId != specLast) { specLast = selectedId; specSince = Time.unscaledTime; }   // 손으로 다른 주민을 골랐다
            if (!specTimed || Time.unscaledTime - specSince < specTurnMin * 60f || now.n < 2) return;
            skip = selectedId;
        }
        else if (selectedId >= 0)
        {
            if (specGoneAt < 0f) specGoneAt = Time.unscaledTime;
            if (Time.unscaledTime - specGoneAt < specStay) return;
        }
        specGoneAt = -1f;
        if (now.n == 0) { selectedId = -1; specLast = -1; return; }   // 주민이 없다: 마지막 주민이 죽은 자리에 머문 뒤 카메라를 푼다 (멸망 글은 WatchEnd가 띄운다)
        int pick = -1;
        if (specPick == 1)
        {
            // 랜덤: 살아 있는 주민 가운데 아무나
            if (now.n > 0)
            {
                pick = UnityEngine.Random.Range(0, now.n);
                if (now.id[pick] == skip) pick = (pick + 1) % now.n;
            }
        }
        else
        {
            int best = -1;
            bool pickAdult = false;
            for (int i = 0; i < now.n; i++)
            {
                if (now.id[i] == skip) continue;
                bool adult = version < 21 || now.grown[i] / 255f >= reproGrown;
                if (pick < 0 || (adult && !pickAdult) || (adult == pickAdult && now.energy[i] > best)) { pick = i; best = now.energy[i]; pickAdult = adult; }
            }
        }
        selectedId = pick >= 0 ? now.id[pick] : -1;
        specLast = selectedId; specSince = Time.unscaledTime;
    }

    // 멸망을 본다 (관전 카메라가 꺼져 있어도): 주민이 있던 기록에서 주민이 하나도 없는 장면에 닿으면 멸망 글을 띄우고,
    // 얼마 뒤 그 세상의 타임랩스를 뒤에서 튼다. 주민이 다시 있는 장면으로 가거나 다른 기록을 열면 놓는다
    string noEndPath = "";   // 주민이 한 번도 없던 기록 (식물만 키운 기록 등): 멸망으로 치지 않는다
    void WatchEnd()
    {
        if (frameCount == 0) return;
        if (overPhase >= 2)
        {
            if (path == overLapse) return;
            overPhase = 0; specOver = false;   // 다른 기록을 열었다
        }
        if (now.n > 0 || version < 3 || IsLapse || shown < 0) { specOver = false; overPhase = 0; return; }
        if (spectate && selectedId >= 0) return;   // 관전 카메라가 마지막 주민이 죽은 자리에 머무는 중
        if (!specOver)
        {
            if (path == noEndPath) return;
            bool any;
            float lived = LivedYears(out any);
            if (!any && aliveStep <= 0) { noEndPath = path; return; }
            // 멸망 글에 적을 값은 여기서 한 번만 정한다 (그 뒤 무엇을 틀어도 바뀌지 않는다)
            specOver = true; overPhase = 1; overAt = Time.unscaledTime; zoom = 1f; center = new Vector2(0.5f, 0.5f);
            overLived = lived; overGen = genSeen;
        }
        if (overPhase == 1 && Time.unscaledTime - overAt >= overWait) StartOverLapse();
    }

    // 이 세상이 산 해: 마지막 주민이 있던 장면의 누리력. 왼쪽 위의 해와 같은 법으로 센다 (2027-01-01부터는 주민을 올린 때부터. 그 전에는 식물만 키운 해도 같이 셌다).
    //   마지막 주민이 있던 턴은 지금 연 기록을 뒤에서부터 훑어 찾는다 (뷰어가 그 장면을 보았는지와 상관없게). 못 찾으면 뷰어가 본 값을 쓴다.
    float LivedYears(out bool any)
    {
        int last = aliveStep > 0 ? aliveStep : step;
        any = false;
        try
        {
            var four = new byte[4];
            for (int i = frameCount - 1; i >= 0; i--)
            {
                if (crowdAt[i] < 0) continue;
                fs.Seek(crowdAt[i], SeekOrigin.Begin);
                ReadFully(four, 4);
                if (BitConverter.ToInt32(four, 0) > 0) { any = true; if (stepOf[i] > aliveStep) last = stepOf[i]; break; }
            }
        }
        catch (Exception) { }
        return NuriYear(last);
    }

    // 누리력: 주민을 올린 때부터 센 해 (통계와 표본이 세는 법과 같다. 사용자, 2027-01-01). 그 앞은 음수다 (창세 전).
    //   주민을 올린 때를 모르는 기록은 세계가 시작한 때부터 센다.
    float NuriYear(int s)
    {
        return (float)(lifeStart >= 0 ? s - lifeStart : s) / Mathf.Max(1, year);
    }

    // 해를 적는 글: 누리력 12.50해째, 주민이 오기 전이면 창세 전 3.25해
    string YearText(int s)
    {
        float y = NuriYear(s);
        if (lifeStart < 0) return string.Format(T("{0:0.00}해째", "Year {0:0.00}"), y);
        return y >= 0f ? string.Format(T("누리력 {0:0.00}해", "Nuri year {0:0.00}"), y) : string.Format(T("창세 전 {0:0.00}해", "{0:0.00} years before Genesis"), -y);
    }

    // 어두운 테두리를 두른 글 (지도 위에 바로 쓸 때): 검은 글을 여덟 방향으로 조금씩 비껴 그린 위에 흰 글을 그린다
    static void EdgeLabel(Rect r, string text, GUIStyle st, float d)
    {
        if (Event.current.type == EventType.Repaint)
        {
            GUI.color = new Color(0f, 0f, 0f, 0.85f);
            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                    if (dx != 0 || dy != 0) GUI.Label(new Rect(r.x + dx * d, r.y + dy * d, r.width, r.height), text, st);
            GUI.color = Color.white;
        }
        GUI.Label(r, text, st);
    }

    // 멸망 글을 띄워 둔 뒤: 그 세상의 타임랩스 (timelapse.nurw)를 처음부터 한 번 튼다. 없거나 장면이 둘이 안 되면 멸망 글에 머문다
    void StartOverLapse()
    {
        overPhase = 3; overLapse = path;   // 타임랩스를 못 틀면 보던 기록에서 멸망 글에 머문다
        if (!IsPiece(path)) return;
        string back = path;
        string lapse = Path.Combine(WorldRoot(path), "timelapse.nurw");
        if (!File.Exists(lapse)) return;
        path = lapse;
        Open();
        PlayerPrefs.SetString(PrefKey, back);   // 뷰어를 다시 켜면 타임랩스가 아니라 보던 세상이 열리게
        if (fs == null || frameCount < 2)
        {
            path = back; Open();
            if (fs != null && frameCount > 0) pos = frameCount - 1;
            return;
        }
        overLapse = lapse; overPhase = 2;
        follow = false; playing = true; pos = 0f; lapsePick = 0;
        zoom = 1f; center = new Vector2(0.5f, 0.5f);
    }

    // 타임랩스: 조각마다 맨 앞 장면 하나씩을 모은 파일 (반 해에 한 장). 장면이 한 해의 앞 반의 것인지 뒤 반의 것인지로 철을 가른다
    bool IsLapse { get { return fs != null && Path.GetFileName(path) == "timelapse.nurw"; } }

    int LapseHalf(int idx)
    {
        if (idx < 0 || idx >= stepOf.Count || year < 2) return 0;
        return ((stepOf[idx] - 1) / (year / 2)) % 2;
    }

    // 그 반의 장면이 북쪽에서 어느 철인지 (장면에 적힌 턴으로 센다). 그 반의 장면이 없으면 빈 글
    string LapseName(int half)
    {
        for (int i = 0; i < stepOf.Count; i++)
        {
            if (LapseHalf(i) != half) continue;
            float a = 2f * Mathf.PI * stepOf[i] / Mathf.Max(1, year);
            return T("북쪽 ", "north ") + SeasonName(Mathf.Sin(a), Mathf.Sin(a) - Mathf.Cos(a));
        }
        return "";
    }

    static string SeasonName(float s, float prev)
    {
        // s: 북반구 기준 -1(한겨울)~+1(한여름). 오르는 중이면 봄, 내리는 중이면 가을.
        if (s > 0.7f) return T("여름", "summer");
        if (s < -0.7f) return T("겨울", "winter");
        return s >= prev ? T("봄", "spring") : T("가을", "autumn");
    }

    // 주민 i의 지금 자리 (칸 단위, 다음 프레임 쪽으로 부드럽게 옮겨 간 값)
    Vector2 Where(int i, float frac)
    {
        float x = now.x[i], y = now.y[i];
        int j;
        if (hasNext && frac > 0f && next.index.TryGetValue(now.id[i], out j))
        {
            float dx = next.x[j] - x, dy = next.y[j] - y;
            if (dx > width / 2f) dx -= width; else if (dx < -width / 2f) dx += width;
            if (dy > height / 2f) dy -= height; else if (dy < -height / 2f) dy += height;
            if (Mathf.Abs(dx) <= 3f && Mathf.Abs(dy) <= 3f) { x += dx * frac; y += dy * frac; }
        }
        return new Vector2(x, y);
    }

    // 칸 → 메인 화면 안의 자리 (픽셀)
    Vector2 ToScreen(Vector2 cell)
    {
        float u = (cell.x + 0.5f) / width;
        float v = 1f - (cell.y + 0.5f) / height;
        float du = Mathf.Repeat(u - center.x + 0.5f, 1f) - 0.5f;
        float dv = Mathf.Repeat(v - center.y + 0.5f, 1f) - 0.5f;
        return new Vector2(mainW / 2f + du * cellPx * width, mainH / 2f - dv * cellPx * height);
    }

    // 걸러 보기: 분포 창의 손잡이로 유전자마다 범위를 잡는다. 범위 밖의 주민은 회색으로 그린다.
    readonly float[] fLo = new float[13], fHi = { 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f };
    bool filterOn = true;
    int dragGene = -1; bool dragHi;
    static readonly Color GrayCol = new Color(0.5f, 0.5f, 0.52f, 0.85f);
    bool FilterSet(int g) { return fLo[g] > 0.001f || fHi[g] < 0.999f; }
    bool AnyFilter() { for (int g = 0; g < fLo.Length; g++) if (FilterSet(g)) return true; return false; }
    bool InRanges(int i)
    {
        for (int g = 0; g < fLo.Length; g++)
        {
            if (!FilterSet(g)) continue;
            float v = Mathf.Clamp01(Gene(i, g));
            if (v < fLo[g] || v > fHi[g]) return false;
        }
        return true;
    }
    bool Pass(int i) { return !filterOn || version < 11 || InRanges(i); }

    static Color EnergyColor(byte e)
    {
        float k = e / 255f;   // 굶주림(어두운 붉은색) → 배부름(밝은 분홍)
        return Color.Lerp(new Color(0.55f, 0.05f, 0.15f), new Color(1f, 0.55f, 0.95f), k);
    }

    void DrawCreatures(float frac)
    {
        if (version >= 8 && now.index.TryGetValue(selectedId, out int si))
        {
            // 따라가는 주민의 눈이 보는 칸 (노란 네모)
            Vector2 c0 = Where(si, frac);
            for (int oy = -10; oy <= 10; oy++)
                for (int ox = -10; ox <= 10; ox++)
                {
                    int bin = EyeBin(now.face[si], now.fov[si], ox, oy);
                    if (bin < 0) continue;
                    Vector2 q = ToScreen(new Vector2(c0.x + ox, c0.y + oy));
                    float s = Mathf.Max(2f, cellPx);
                    // 자리가 바뀌는 곳이 보이도록 번갈아 조금 다르게 칠한다
                    GUI.color = new Color(1f, 0.95f, 0.2f, (bin / 5 + bin % 5) % 2 == 0 ? 0.3f : 0.18f);
                    GUI.DrawTexture(new Rect(q.x - s / 2f, q.y - s / 2f, s, s), white);
                }
        }
        for (int i = 0; i < now.n; i++)
        {
            Vector2 p = ToScreen(Where(i, frac));
            if (p.x < -20f || p.y < -20f || p.x > mainW + 20f || p.y > mainH + 20f) continue;
            float size = Mathf.Max(3f, cellPx * (0.35f + 0.65f * Mathf.Sqrt(Mathf.Clamp(now.body[i], 0f, 4f))));
            bool sel = now.id[i] == selectedId;
            float wide = 1f, tall = 1f;   // 몸을 옆으로, 위아래로 늘이는 배율 (쉬기: 납작하게 퍼진다)
            float gt = Time.unscaledTime - sayAt;
            if (Gestures && sel && sfxOn && sayQ >= 0 && sayId == selectedId && gt < sayLen && now.face[i] < 8)
            {
                float u = gt / Mathf.Max(0.05f, sayLen), k = Mathf.Sin(Mathf.PI * u);   // k: 갔다가 돌아오는 모양 (0 → 1 → 0)
                float ga = now.face[i] * Mathf.PI / 4f, fx = Mathf.Sin(ga), fy = -Mathf.Cos(ga);   // 향한 쪽
                float go = 0f, side = 0f;   // 앞으로, 옆으로 옮기는 양 (몸 크기의 몇 배)
                switch (sayQ)
                {
                    case SfxMouth: go = 0.3f * k; break;                                                    // 입에 넣기: 앞으로 쭉 갔다 온다
                    case SfxSwallow: size *= 1f + 0.16f * k; break;                                         // 삼킴: 꿀꺽, 몸이 불룩
                    case SfxSpit: go = -0.25f * k; break;                                                   // 뱉기: 뒤로 움찔
                    case SfxBite: go = 0.55f * (u < 0.2f ? u / 0.2f : 1f - (u - 0.2f) / 0.8f); break;       // 물기: 앞으로 콱, 천천히 돌아온다
                    case SfxBitten: side = 0.16f * Mathf.Sin(u * Mathf.PI * 14f) * (1f - u); break;         // 물림: 부르르
                    case SfxStrain: size *= 1f + 0.12f * u; side = 0.04f * Mathf.Sin(u * Mathf.PI * 30f); break;   // 못 낳음: 힘주며 부풀다가 떤다
                    case SfxBirth: size *= 1f + 0.3f * k; break;                                            // 낳음: 크게 부푼다
                    case SfxRest: wide = 1f + 0.22f * k; tall = 1f - 0.2f * k; break;                       // 쉬기: 납작하게 퍼진다
                    case SfxSniff: go = 0.12f * Mathf.Abs(Mathf.Sin(u * Mathf.PI * 3f)); break;             // 킁킁: 앞쪽으로 씰룩씰룩
                }
                p.x += (fx * go - fy * side) * size; p.y += (fy * go + fx * side) * size;
            }
            var r = new Rect(p.x - size * wide / 2f, p.y - size * tall / 2f, size * wide, size * tall);
            bool pass = Pass(i);
            if (sel)
            {
                GUI.color = Color.yellow;
                GUI.DrawTexture(new Rect(r.x - 3f, r.y - 3f, r.width + 6f, r.height + 6f), disc);
            }
            if (size >= 6f)
            {
                // 테두리: 헤엄치는 중이면 하늘색, 물을 걸어서 건너는 중이면 옅은 파랑, 땅이면 검정
                int wq = now.water[i] & 3;
                bool hurt = (now.water[i] & 4) != 0;   // 지난 턴에 물렸다
                GUI.color = hurt ? new Color(1f, 0.1f, 0.05f, 1f) : wq == 2 ? new Color(0.3f, 0.9f, 1f, 0.95f) : wq == 1 ? new Color(0.55f, 0.75f, 1f, 0.8f) : new Color(0f, 0f, 0f, 0.55f);
                float edge = hurt ? 4f : wq > 0 ? 2f : 1f;
                GUI.DrawTexture(new Rect(r.x - edge, r.y - edge, r.width + 2f * edge, r.height + 2f * edge), disc);
                GUI.color = pass ? EnergyColor(now.energy[i]) : GrayCol;
                GUI.DrawTexture(r, disc);
                if (pass && version >= 9 && now.meat[i] > 12)
                {
                    // 살 냄새: 몸 둘레의 붉은 기운 (진할수록 최근에 살을 많이 먹었다)
                    GUI.color = new Color(1f, 0.15f, 0.1f, 0.12f + 0.3f * now.meat[i] / 255f);
                    GUI.DrawTexture(new Rect(r.x - size * 0.6f, r.y - size * 0.6f, size * 2.2f, size * 2.2f), disc);
                }
                if (now.face[i] < 8)
                {
                    // 눈 두 개: 향한 쪽에 흰자, 그 안에 앞을 보는 검은 눈동자
                    float fa = now.face[i] * Mathf.PI / 4f;
                    float es = Mathf.Max(3f, size * 0.3f), ps2 = es * 0.5f;
                    for (int e = -1; e <= 1; e += 2)
                    {
                        float ea = fa + e * 0.5f;
                        float ex = p.x + Mathf.Sin(ea) * size * 0.3f, ey = p.y - Mathf.Cos(ea) * size * 0.3f;
                        GUI.color = Color.white;
                        GUI.DrawTexture(new Rect(ex - es / 2f, ey - es / 2f, es, es), disc);
                        GUI.color = Color.black;
                        GUI.DrawTexture(new Rect(ex + Mathf.Sin(fa) * es * 0.22f - ps2 / 2f, ey - Mathf.Cos(fa) * es * 0.22f - ps2 / 2f, ps2, ps2), disc);
                    }
                }
            }
            else
            {
                GUI.color = pass ? EnergyColor(now.energy[i]) : GrayCol;
                GUI.DrawTexture(r, white);
            }
        }
        GUI.color = Color.white;
    }

    void Fill(Rect r, Color c) { GUI.color = c; GUI.DrawTexture(r, white); }

    // 가운데가 가장 짙고 가장자리로 갈수록 사라지는 둥근 음영 (글 뒤에 깔아 밝은 땅에서도 읽히게)
    Texture2D shade;
    static Texture2D MakeShade()
    {
        const int n = 64;
        var t = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
        var px = new Color32[n * n];
        for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
            {
                float dx = (x + 0.5f) / n * 2f - 1f, dy = (y + 0.5f) / n * 2f - 1f;
                float a = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(1f - Mathf.Sqrt(dx * dx + dy * dy)));
                px[y * n + x] = new Color32(0, 0, 0, (byte)(a * 255f));
            }
        t.SetPixels32(px); t.Apply();
        return t;
    }

    bool showNight = true;
    float Sun() { return day > 0 ? Mathf.Sin(2f * Mathf.PI * step / day) : 1f; }
    // 밝기: 한낮 1 ~ 한밤 nightLight (기록을 만든 쪽과 같은 식)
    float DayLight() { return nightLight + (1f - nightLight) * Mathf.Clamp01(0.5f + 1.5f * Sun()); }
    string DayName()
    {
        float s = Sun(); bool rising = Mathf.Cos(2f * Mathf.PI * step / Mathf.Max(1, day)) > 0f;
        if (s > 0.33f) return T("낮", "day");
        if (s < -0.33f) return T("밤", "night");
        return rising ? T("해 뜰 녘", "dawn") : T("해 질 녘", "dusk");
    }

    // 둘레의 칸 (ox, oy)이 눈의 어느 자리에 들어오는지 (0~24). 안 보이면 -1. 코어(nuri/life.py의 eye_bins)와 같은 셈.
    static int EyeBin(int face, int fovByte, int ox, int oy)
    {
        float fov = Mathf.Max(fovByte / 255f * 2f * Mathf.PI, 0.01f);
        float reach = Mathf.Max(1f, Mathf.Sqrt(50f / fov));
        float d = Mathf.Sqrt(ox * ox + oy * oy);
        if (d <= 0f || d > reach + 0.5f) return -1;
        float rel = Mathf.Repeat(Mathf.Atan2(ox, -oy) - face * Mathf.PI / 4f + Mathf.PI, 2f * Mathf.PI) - Mathf.PI;
        if (Mathf.Abs(rel) > fov / 2f + 1e-4f) return -1;
        int sect = Mathf.Clamp(Mathf.FloorToInt((rel + fov / 2f) / fov * 5f), 0, 4);
        int ring = Mathf.Clamp(Mathf.FloorToInt((d - 0.5f) / reach * 5f), 0, 4);
        return ring * 5 + sect;
    }

    void Bar(float x, float y, float w, string name, float v, bool chosen, Color col, bool pct)
    {
        GUI.color = Color.white;
        GUI.Label(new Rect(x, y - 3f, 78f, 22f), name);
        if (chosen) Fill(new Rect(x + 76f, y - 2f, w + 4f, 16f), Color.yellow);
        Fill(new Rect(x + 78f, y, w, 12f), new Color(0.16f, 0.16f, 0.17f));
        Fill(new Rect(x + 78f, y, w * Mathf.Clamp01(v), 12f), col);
        GUI.color = Color.white;
        if (pct) GUI.Label(new Rect(x + 82f + w, y - 3f, 44f, 22f), string.Format("{0:0}%", v * 100f));
    }

    // v8의 뇌: 지도 오른쪽의 세로 칸에 위에서부터 시각, 신경망, 행동, 기억, 후각을 쌓아 그린다 (너비 412). 설명은 설명 창에 있다.
    const float BrainH = 416f;
    void DrawBrain8(int i, float x0, float y0)
    {
        int b = i * MindSize;
        GUI.color = Color.white;
        Head(x0, y0, T("시각", "Sight"));
        var dark = new Color(0.16f, 0.16f, 0.17f);
        string[] names = { T("식물", "Plants"), T("다른 주민", "Others"), T("높낮이", "Height"), T("물", "Water") };
        if (version >= 16) names[1] = T("주민과 주검", "Bodies");
        for (int g = 0; g < 4; g++)
        {
            float gx = x0 + g * 100f, gy = y0 + 40f;
            GUI.color = Color.white;
            GUI.Label(new Rect(gx, y0 + 19f, 98f, 22f), names[g]);
            float fovR = Mathf.Max(now.fov[i] / 255f * 2f * Mathf.PI, 0.01f);
            float reach = Mathf.Max(1f, Mathf.Sqrt(50f / fovR));
            bool wide = fovR > Mathf.PI * 1.05f;   // 반 바퀴보다 넓게 보면 자기 자리를 가운데에 둔다
            float sc = wide ? 38f / (reach + 0.5f) : Mathf.Min(74f / (reach + 0.5f), 40f / ((reach + 0.5f) * Mathf.Sin(Mathf.Min(0.5f * fovR, Mathf.PI / 2f))));
            float ox = gx + 44f, oy = wide ? gy + 42f : gy + 80f;
            for (int k = 0; k < 25; k++)
            {
                float v = (sbyte)now.mind[b + g * 25 + k] / 127f * (g == 1 ? 2f : 1f);
                Color c;
                if (g == 0)
                {
                    // 식물: 밝기 = 양, 빛깔 = 그 식물의 색 (v13부터. 누런빛 ~ 풀빛 ~ 푸른빛)
                    Color leaf = new Color(0.25f, 0.85f, 0.25f);
                    if (version >= 13)
                    {
                        float h = (sbyte)now.mind[b + 147 + k] / 127f;
                        leaf = h < 0f ? Color.Lerp(new Color(0.25f, 0.85f, 0.25f), new Color(1f, 0.75f, 0.15f), -h) : Color.Lerp(new Color(0.25f, 0.85f, 0.25f), new Color(0.2f, 0.65f, 1f), h);
                    }
                    c = Color.Lerp(dark, leaf, v);
                }
                else if (g == 1) c = v <= 0f ? dark : Color.Lerp(new Color(0.5f, 0.2f, 0.4f), new Color(1f, 0.55f, 0.95f), Mathf.Clamp01(v));
                else if (g == 2) c = v >= 0f ? Color.Lerp(new Color(0.35f, 0.33f, 0.3f), new Color(1f, 0.55f, 0.15f), v) : Color.Lerp(new Color(0.35f, 0.33f, 0.3f), new Color(0.15f, 0.3f, 0.5f), -v);
                else c = Color.Lerp(dark, new Color(0.25f, 0.6f, 1f), v);
                if (g == 1 && version >= 16)
                {
                    // 주검도 눈에 보인다: 검붉게 덧칠한다
                    float cv = Mathf.Clamp01((sbyte)now.mind[b + 180 + k] / 127f * 2f);
                    if (cv > 0f) c = Color.Lerp(c, new Color(0.7f, 0.08f, 0.08f), Mathf.Sqrt(cv));
                }
                // 실제 시야각대로 펼친 부채꼴 위에 그린다 (위 = 향한 쪽). 자리 하나 = 부채꼴의 한 조각.
                for (int u = 0; u < 4; u++)
                    for (int w = 0; w < 4; w++)
                    {
                        float rel = fovR * ((k % 5 + (u + 0.5f) / 4f) / 5f - 0.5f), dist = 0.5f + reach * (k / 5 + (w + 0.5f) / 4f) / 5f;
                        float ps = Mathf.Max(2f, Mathf.Max(sc * reach / 20f, dist * sc * fovR / 20f) * 0.92f);
                        Fill(new Rect(ox + dist * sc * Mathf.Sin(rel) - ps / 2f, oy - dist * sc * Mathf.Cos(rel) - ps / 2f, ps, ps), c);
                    }
            }
            Fill(new Rect(ox - 2f, oy - 2f, 4f, 4f), Color.white);
        }
        float hy = y0 + 130f;
        GUI.color = Color.white;
        Head(x0, hy, T("신경망", "Neural net"));
        float hw = 314f / nHid;
        int usable = version >= 15 ? now.hid[i] : nHid;
        for (int k = 0; k < nHid; k++)
        {
            float v = (sbyte)now.mind[b + nIn + k] / 127f;
            var hr = new Rect(x0 + 82f + k * hw, hy + 3f, hw - 1.5f, 17f);
            if (k >= usable) { Fill(new Rect(hr.x, hr.y + 7f, hr.width, 3f), new Color(0.25f, 0.25f, 0.27f)); continue; }   // 못 쓰는 칸
            Fill(hr, v >= 0f ? Color.Lerp(dark, new Color(0.75f, 0.55f, 1f), v) : Color.Lerp(dark, new Color(0.2f, 0.8f, 0.7f), -v));
        }

        // 고르는 것. 노란 테두리 = 실제로 고른 것.
        float x1 = x0, y1 = y0 + 158f;
        GUI.color = Color.white;
        Head(x1, y1, T("행동", "Actions"));
        int chosen = now.action[i];
        int[] order = { 0, 1, 2, 4, 3, 6, 5, 7, 8 };   // 왼쪽 줄: 걷기·돌기·쉬기, 오른쪽 줄: 입에 넣기·물기·번식·킁킁·뱉기
        for (int k = 0; k < nAct; k++)
        {
            int a = order[k];
            float p = now.mind[b + nIn + nHid + a] / 255f;
            Bar(x1 + (k >= 8 ? 1 : k / 4) * 204f, y1 + 26f + (k >= 8 ? 4 : k % 4) * 20f, 70f, english ? ActionNames8En[a] : ActionNames8[a], p, chosen == a, new Color(1f, 0.6f, 0.3f), true);
        }
        if (version >= 14)
        {
            // 메모 칸: 지난 턴에 적어 둔 것을 이번 턴에 읽는다. 쓸 수 없는 칸은 테두리만.
            GUI.color = Color.white;
            Head(x1, y1 + 128f, T("기억", "Memory"));
            for (int k = 0; k < 8; k++)
            {
                var mr = new Rect(x1 + 82f + k * 28f, y1 + 131f, 24f, 18f);
                if (k >= now.memo[i]) { Fill(mr, new Color(0.25f, 0.25f, 0.27f)); Fill(new Rect(mr.x + 1f, mr.y + 1f, mr.width - 2f, mr.height - 2f), new Color(0.07f, 0.07f, 0.08f)); continue; }
                float v = (sbyte)now.mind[b + 172 + k] / 127f;
                Fill(mr, v >= 0f ? Color.Lerp(dark, new Color(1f, 0.85f, 0.3f), v) : Color.Lerp(dark, new Color(0.3f, 0.7f, 1f), -v));
            }
        }

        if (version >= 9)
        {
            // 코: 향한 쪽(위)을 기준으로 8방향에서 나는 냄새
            float x2 = x0, y2 = y0 + 318f;
            GUI.color = Color.white;
            Head(x2, y2, T("후각", "Smell"));
            string[] sn = { T("냄새의 세기", "Strength"), T("낯선 냄새", "Strangers"), T("살 냄새", "Meat"), T("썩는 냄새", "Rot") };
            Color[] sc2 = { new Color(0.95f, 0.85f, 0.4f), new Color(0.6f, 0.75f, 1f), new Color(1f, 0.3f, 0.3f), new Color(0.6f, 0.75f, 0.2f) };
            int nSmell = version >= 11 ? 4 : 3;
            for (int g = 0; g < nSmell; g++)
            {
                float sx = x2 + g * 104f, sy = y2 + 22f;
                GUI.color = Color.white;
                GUI.Label(new Rect(sx, sy, 88f, 22f), sn[g]);
                for (int d = 0; d < 8; d++)
                {
                    float v = Mathf.Clamp01((sbyte)now.mind[b + (g < 3 ? 106 + g * 8 : 131) + d] / 127f);
                    Fill(new Rect(sx + (FaceX[d] + 1) * 17f, sy + 22f + (FaceY[d] + 1) * 17f, 16f, 16f), Color.Lerp(dark, sc2[g], Mathf.Sqrt(v)));
                }
                Fill(new Rect(sx + 17f + 6f, sy + 22f + 17f + 6f, 4f, 4f), Color.white);
            }
        }
        GUI.color = Color.white;
    }

    void Head(float x, float y, string name) { GUI.color = new Color(0.72f, 0.82f, 1f); GUI.Label(new Rect(x, y, 300f, 22f), name); GUI.color = Color.white; }

    // 막대 하나: 이름, 막대, 막대 위의 숫자. 한 줄에 둘씩 놓는다 (k번째).
    void Stat(float x0, float y0, int k, string name, float v, string text, Color col)
    {
        float x = x0 + (k % 2) * 206f, y = y0 + (k / 2) * 21f;
        GUI.color = Color.white;
        GUI.Label(new Rect(x, y - 3f, 86f, 22f), name);
        Fill(new Rect(x + 86f, y, 112f, 15f), new Color(0.16f, 0.16f, 0.17f));
        Fill(new Rect(x + 86f, y, 112f * Mathf.Clamp01(v), 15f), col);
        GUI.color = Color.white;
        GUI.Label(new Rect(x + 90f, y - 4f, 110f, 22f), text);
    }

    static string Pct(float v) { return string.Format("{0:0}%", v * 100f); }

    // 기록에 든 유전자들 (0~1로 맞춘 값). 막대와 분포가 같이 쓴다.
    static readonly string[] GeneNames = { "헤엄", "속도", "시야각", "후각", "털", "식성", "흡수", "밤눈", "살깎 내성", "굼뜸 내성", "마름 내성", "기억 칸", "신경망 크기" };
    static readonly string[] GeneNamesEn = { "Swim", "Speed", "View angle", "Smell", "Fur", "Diet", "Absorb", "Night eye", "Wasting res.", "Slowing res.", "Drying res.", "Memory", "Net size" };
    static string GN(int g) { return english ? GeneNamesEn[g] : GeneNames[g]; }
    float Gene(int i, int g)
    {
        switch (g)
        {
            case 0: return now.swim[i] / 255f;
            case 1: return now.speed[i] / 255f;
            case 2: return now.fov[i] / 255f;
            case 3: return now.nose[i] / 255f;
            case 4: return now.fur[i] / 255f;
            case 5: return now.diet[i] / 255f;
            case 6: return now.absorb[i] / 255f;
            case 7: return now.night[i] / 255f;
            case 8: return now.tol[i * 3] / 255f;
            case 9: return now.tol[i * 3 + 1] / 255f;
            case 10: return now.tol[i * 3 + 2] / 255f;
            case 11: return now.memo[i] / 8f;
            default: return now.hid[i] / (float)Mathf.Max(1, nHid);
        }
    }
    string GeneText(int g, float v)
    {
        switch (g)
        {
            case 1: case 3: return string.Format("{0:0.00}", v * 3f);
            case 2: return string.Format(T("{0:0}도", "{0:0}°"), v * 360f);
            case 4: return string.Format("{0:0.00}", v * 2f);
            case 11: return string.Format(T("{0:0.#}칸", "{0:0.#}"), v * 8f);
            case 12: return string.Format(T("{0:0.#}칸", "{0:0.#}"), v * nHid);
            default: return string.Format("{0:0.00}", v);
        }
    }

    // 고른 주민의 막대들: 지금 (있는 그대로) / 특징 (현재 값) / 유전자 (물려받은 것)
    const float StatsH = 452f;
    void DrawStats(int i, float x0, float y0)
    {
        int b = i * MindSize, s3 = i * 3;
        var cNow = new Color(0.16f, 0.5f, 0.46f); var cTrait = new Color(0.62f, 0.4f, 0.16f); var cGene = new Color(0.4f, 0.36f, 0.7f); var cBad = new Color(0.75f, 0.22f, 0.2f);
        float y = y0;
        int k = 0;

        Head(x0, y, T("지금", "Now")); y += 22f;
        float en = now.energy[i] / 255f, fat = Mathf.Clamp01((sbyte)now.mind[b + 105] / 127f), wet = now.wet[i] / 255f;
        Stat(x0, y, k++, T("에너지", "Energy"), en, Pct(en), en < 0.25f ? cBad : cNow);
        Stat(x0, y, k++, T("살집", "Fat"), fat, Pct(fat), fat < 0.25f ? cBad : cNow);
        Stat(x0, y, k++, T("수분", "Water"), wet, Pct(wet), wet < 0.25f ? cBad : cNow);
        float fl = (sbyte)now.feel[i] / 127f;
        Stat(x0, y, k++, fl < -0.02f ? T("춥다", "Cold") : fl > 0.02f ? T("덥다", "Hot") : T("편하다", "Comfy"), Mathf.Abs(fl), Mathf.Abs(fl) > 0.02f ? string.Format(T("{0:0}도", "{0:0}°"), Mathf.Abs(fl) * 10f) : "", fl < 0f ? new Color(0.25f, 0.45f, 0.85f) : cBad);
        float pf = Mathf.Clamp01((sbyte)now.mind[b + 100] / 127f), wf = Mathf.Clamp01((sbyte)now.mind[b + 101] / 127f);
        Stat(x0, y, k++, T("발밑 식물", "Plant here"), pf, Pct(pf), new Color(0.2f, 0.55f, 0.2f));
        Stat(x0, y, k++, T("발밑 물", "Water here"), wf, Pct(wf), new Color(0.2f, 0.42f, 0.75f));
        string[] toxName = { T("살 깎는 독", "Wasting tox"), T("굼뜨는 독", "Slowing tox"), T("말리는 독", "Drying tox") };
        for (int q = 0; q < 3; q++) { float t = now.tox[s3 + q] / 255f; Stat(x0, y, k++, toxName[q], t, Pct(t), cBad); }
        string[] hk = { T("입: 비었음", "Mouth: empty"), T("입: 풀", "Mouth: plant"), T("입: 산 살", "Mouth: flesh"), T("입: 주검", "Mouth: corpse") };
        int kd = Mathf.Min((int)now.holdKind[i], 3); float hold = kd > 0 ? now.hold[i] / 255f : 0f;
        Stat(x0, y, k++, hk[kd], hold, kd > 0 ? Pct(hold) : "", cNow);
        y += ((k + 1) / 2) * 21f + 6f; k = 0;

        Head(x0, y, T("특징", "Traits")); y += 22f;
        float grown = now.grown[i] / 255f;
        Stat(x0, y, k++, T("성장", "Growth"), version >= 21 ? grown : Mathf.Clamp01(now.body[i] / 2f), version >= 21 ? string.Format(T("{0:0}% (크기 {1:0.00})", "{0:0}% (size {1:0.00})"), grown * 100f, now.body[i]) : string.Format(T("크기 {0:0.00}", "size {0:0.00}"), now.body[i]), cTrait);
        float sp = now.speed[i] / 255f * 3f, stride = Mathf.Min(1f, sp * Mathf.Pow(Mathf.Max(now.body[i], 0.0001f), 1f / 3f));
        Stat(x0, y, k++, T("이동 속도", "Move speed"), stride, stride > 0f ? string.Format(T("한 칸 {0:0.0}턴", "{0:0.0} turns/cell"), 1f / stride) : "", cTrait);
        float ng = now.night[i] / 255f, dd = (DayLight() - nightLight) / Mathf.Max(1e-6f, 1f - nightLight);
        float vis = version >= 19 ? nightLight + (1f - nightLight) * ((1f - ng) * dd + ng * (1f - dd)) : 1f;
        Stat(x0, y, k++, T("시력", "Sight"), vis, Pct(vis), cTrait);
        float sc = now.scent[i] / 255f, mt = now.meat[i] / 255f;
        Stat(x0, y, k++, T("몸 냄새", "Body scent"), sc, string.Format("{0:0.00}", sc * 3f), cTrait);
        Stat(x0, y, k++, T("살 냄새", "Meat scent"), mt, Pct(mt), cTrait);
        float dt = now.diet[i] / 255f, fromPlant = Mathf.Exp(-(dt / 0.6f) * (dt / 0.6f)), fromMeat = Mathf.Exp(-((1f - dt) / 0.6f) * ((1f - dt) / 0.6f));
        Stat(x0, y, k++, T("풀 소화", "Plant digest"), fromPlant, Pct(fromPlant), cTrait);
        Stat(x0, y, k++, T("고기 소화", "Meat digest"), fromMeat, Pct(fromMeat), cTrait);
        float wk = now.weak[i] / 255f;
        Stat(x0, y, k++, T("출산 후유증", "Birth strain"), wk, wk > 0f ? Pct(wk) : "", cTrait);
        y += ((k + 1) / 2) * 21f + 6f; k = 0;

        Head(x0, y, T("유전자", "Genes")); y += 22f;
        for (int g = 0; g < GeneNames.Length; g++) { float v = Gene(i, g); Stat(x0, y, k++, GN(g), v, GeneText(g, v), cGene); }
        y += ((k + 1) / 2) * 21f + 6f;

        int wq = now.water[i] & 3;
        GUI.color = Color.white;
        GUI.Label(new Rect(x0, y, 410f, 22f), T("있는 곳: ", "Where: ") + (wq == 2 ? T("깊은 물 (헤엄)", "deep water (swimming)") : wq == 1 ? T("얕은 물", "shallow water") : T("땅", "land")) + ((now.water[i] & 4) != 0 ? T("   방금 물렸다!", "   just bitten!") : ""));

    }

    // 분포: 유전자마다 띠 하나. 밝을수록 그 값의 주민이 많다. 노란 금 = 고른 주민. 손잡이 둘 = 걸러 보는 범위.
    bool showDist = false;
    const int DistBins = 28, DistRows = 5;
    readonly int[] hist = new int[DistBins];
    void DrawDist(Rect r, int selIndex, bool input)
    {
        Event ev = Event.current;
        int cols = (GeneNames.Length + DistRows - 1) / DistRows;
        float colW = (r.width - 16f) / cols, bandW = Mathf.Max(40f, colW - 88f - 70f), pitch = (r.height - 36f) / DistRows;

        // 손잡이: 띠를 누르면 가까운 손잡이가 따라온다
        if (input && ev.button == 0)
        {
            if (ev.type == EventType.MouseDown)
                for (int g = 0; g < GeneNames.Length; g++)
                {
                    float bx0 = r.x + 8f + (g / DistRows) * colW + 88f, y0 = r.y + 36f + (g % DistRows) * pitch;
                    if (!new Rect(bx0 - 8f, y0 - 7f, bandW + 16f, 29f).Contains(ev.mousePosition)) continue;
                    float t0 = Mathf.Clamp01((ev.mousePosition.x - bx0) / bandW);
                    float dl = Mathf.Abs(t0 - fLo[g]), dh = Mathf.Abs(t0 - fHi[g]);
                    dragGene = g; dragHi = dh < dl || (dh == dl && t0 >= fHi[g]);
                }
            if (dragGene >= 0 && (ev.type == EventType.MouseDown || ev.type == EventType.MouseDrag))
            {
                float bx0 = r.x + 8f + (dragGene / DistRows) * colW + 88f;
                float t0 = Mathf.Clamp01((ev.mousePosition.x - bx0) / bandW);
                if (t0 < 0.02f) t0 = 0f; else if (t0 > 0.98f) t0 = 1f;   // 끝에 가까우면 끝에 붙는다
                if (dragHi) fHi[dragGene] = Mathf.Max(t0, fLo[dragGene]); else fLo[dragGene] = Mathf.Min(t0, fHi[dragGene]);
                filterOn = true;
                ev.Use();
            }
        }
        if (ev.type == EventType.MouseUp || ev.rawType == EventType.MouseUp) dragGene = -1;

        if (ev.type == EventType.Repaint)
        {
            Fill(r, new Color(0.05f, 0.05f, 0.06f, 0.94f));
            string head = T("분포  (주민 ", "Distribution  (") + now.n + T("마리)", " residents)");
            if (AnyFilter())
            {
                int m = 0;
                for (int i = 0; i < now.n; i++) if (InRanges(i)) m++;
                head += T("   ·   고른 범위 안 ", "   ·   in range ") + m + T("마리", "") + (filterOn ? "" : T("  (걸러 보기 꺼짐)", "  (filter off)"));
            }
            GUI.color = new Color(0.72f, 0.82f, 1f); GUI.Label(new Rect(r.x + 8f, r.y + 5f, r.width - 100f, 22f), head); GUI.color = Color.white;
            var dark = new Color(0.13f, 0.13f, 0.15f);
            float bw = bandW / DistBins;
            for (int g = 0; g < GeneNames.Length; g++)
            {
                float lx = r.x + 8f + (g / DistRows) * colW, y = r.y + 36f + (g % DistRows) * pitch, bx = lx + 88f;
                Array.Clear(hist, 0, DistBins);
                float sum = 0f; int top = 1;
                for (int i = 0; i < now.n; i++)
                {
                    float v = Mathf.Clamp01(Gene(i, g));
                    sum += v;
                    int bin = Mathf.Min(DistBins - 1, (int)(v * DistBins));
                    if (++hist[bin] > top) top = hist[bin];
                }
                GUI.color = Color.white;
                GUI.Label(new Rect(lx, y - 3f, 88f, 22f), GN(g));
                for (int k = 0; k < DistBins; k++)
                    Fill(new Rect(bx + k * bw, y, bw + 0.5f, 15f), hist[k] == 0 ? dark : Color.Lerp(new Color(0.22f, 0.2f, 0.38f), new Color(0.8f, 0.72f, 1f), Mathf.Sqrt(hist[k] / (float)top)));
                bool set = FilterSet(g);
                if (set)
                {
                    // 범위 밖은 어둡게 덮는다
                    Fill(new Rect(bx, y, fLo[g] * bandW, 15f), new Color(0f, 0f, 0f, 0.62f));
                    Fill(new Rect(bx + fHi[g] * bandW, y, (1f - fHi[g]) * bandW, 15f), new Color(0f, 0f, 0f, 0.62f));
                }
                if (selIndex >= 0) Fill(new Rect(bx + Mathf.Clamp01(Gene(selIndex, g)) * bandW - 1f, y - 2f, 2f, 19f), Color.yellow);
                var hc = set ? Color.white : new Color(0.5f, 0.5f, 0.54f);
                Fill(new Rect(bx + fLo[g] * bandW - 4f, y - 4f, 4f, 23f), hc);
                Fill(new Rect(bx + fHi[g] * bandW, y - 4f, 4f, 23f), hc);
                GUI.color = Color.white;
                if (now.n > 0) GUI.Label(new Rect(bx + bandW + 10f, y - 3f, 60f, 22f), GeneText(g, sum / now.n));
            }
            GUI.color = Color.white;
        }
        if (GUI.Button(new Rect(r.xMax - 78f, r.y + 6f, 70f, 20f), T("초기화", "Reset")))
        {
            for (int g = 0; g < fLo.Length; g++) { fLo[g] = 0f; fHi[g] = 1f; }
        }
    }

    // ---- 아이콘: 그림 파일 없이 코드로 그린다 (0~1 좌표에서 칠할 곳을 알려 주는 식을 받는다)
    Texture2D[] icons;
    const int IcPlay = 0, IcPause = 1, IcStart = 2, IcEnd = 3, IcLook = 4, IcHeat = 5, IcLeaf = 6, IcHill = 7, IcWhole = 8, IcNear = 9, IcBody = 10, IcMoon = 11, IcDist = 12, IcFilter = 13, IcGear = 14, IcCam = 15;

    static Texture2D MakeIcon(Func<float, float, bool> inside)
    {
        const int s = 32, ss = 4;
        var t = new Texture2D(s, s, TextureFormat.RGBA32, false);
        var px = new Color32[s * s];
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                int hit = 0;
                for (int j = 0; j < ss; j++)
                    for (int k = 0; k < ss; k++)
                        if (inside((x + (k + 0.5f) / ss) / s, (y + (j + 0.5f) / ss) / s)) hit++;
                px[(s - 1 - y) * s + x] = new Color32(255, 255, 255, (byte)(255 * hit / (ss * ss)));   // 그림은 아래가 0이라 뒤집어 담는다
            }
        t.SetPixels32(px);
        t.Apply(false);
        return t;
    }

    static float D(float x, float y, float cx, float cy) { return Mathf.Sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy)); }
    static bool TriR(float x, float y, float x0, float x1) { return x >= x0 && x <= x1 && Mathf.Abs(y - 0.5f) <= 0.3f * (x1 - x) / (x1 - x0); }   // 오른쪽을 가리키는 세모
    static bool TriL(float x, float y, float x0, float x1) { return x >= x0 && x <= x1 && Mathf.Abs(y - 0.5f) <= 0.3f * (x - x0) / (x1 - x0); }   // 왼쪽을 가리키는 세모

    void MakeIcons()
    {
        icons = new Texture2D[16];
        icons[IcFilter] = MakeIcon((x, y) => (y > 0.2f && y < 0.56f && Mathf.Abs(x - 0.5f) < 0.06f + 0.28f * (0.56f - y) / 0.36f) || (y >= 0.56f && y < 0.82f && Mathf.Abs(x - 0.5f) < 0.06f));
        icons[IcGear] = MakeIcon((x, y) =>
        {
            float d = D(x, y, 0.5f, 0.5f), a = Mathf.Atan2(y - 0.5f, x - 0.5f);
            return d > 0.12f && (d < 0.26f || (d < 0.37f && Mathf.Cos(a * 8f) > 0.15f));
        });
        icons[IcDist] = MakeIcon((x, y) => y < 0.8f && ((x > 0.2f && x < 0.34f && y > 0.5f) || (x > 0.43f && x < 0.57f && y > 0.22f) || (x > 0.66f && x < 0.8f && y > 0.38f)));
        icons[IcPlay] = MakeIcon((x, y) => TriR(x, y, 0.28f, 0.78f));
        icons[IcPause] = MakeIcon((x, y) => y > 0.22f && y < 0.78f && ((x > 0.26f && x < 0.42f) || (x > 0.58f && x < 0.74f)));
        icons[IcStart] = MakeIcon((x, y) => (x > 0.2f && x < 0.3f && y > 0.22f && y < 0.78f) || TriL(x, y, 0.34f, 0.8f));
        icons[IcEnd] = MakeIcon((x, y) => (x > 0.7f && x < 0.8f && y > 0.22f && y < 0.78f) || TriR(x, y, 0.2f, 0.66f));
        icons[IcLook] = MakeIcon((x, y) =>
        {
            float e = ((x - 0.5f) / 0.4f) * ((x - 0.5f) / 0.4f) + ((y - 0.5f) / 0.24f) * ((y - 0.5f) / 0.24f);
            return (e < 1f && e > 0.62f) || D(x, y, 0.5f, 0.5f) < 0.11f;
        });
        icons[IcHeat] = MakeIcon((x, y) => (Mathf.Abs(x - 0.5f) < 0.07f && y > 0.14f && y < 0.66f) || D(x, y, 0.5f, 0.74f) < 0.16f);
        icons[IcLeaf] = MakeIcon((x, y) =>
        {
            float u = ((x - 0.52f) - (y - 0.46f)) * 0.7071f, v = ((x - 0.52f) + (y - 0.46f)) * 0.7071f;
            bool blade = (u / 0.36f) * (u / 0.36f) + (v / 0.18f) * (v / 0.18f) < 1f && Mathf.Abs(v) > 0.015f;
            bool stem = Mathf.Abs(v) < 0.03f && u < -0.3f && u > -0.5f;
            return blade || stem;
        });
        icons[IcHill] = MakeIcon((x, y) => y < 0.8f && (y > 0.22f + Mathf.Abs(x - 0.4f) * 1.5f || y > 0.44f + Mathf.Abs(x - 0.72f) * 1.5f));
        icons[IcWhole] = MakeIcon((x, y) =>
        {
            float ax = Mathf.Abs(x - 0.5f), ay = Mathf.Abs(y - 0.5f);
            bool frame = Mathf.Max(ax, ay) < 0.34f && Mathf.Max(ax, ay) > 0.26f;
            return frame && (ax > 0.14f && ay > 0.14f);   // 네 귀퉁이만 남긴 틀
        });
        icons[IcNear] = MakeIcon((x, y) =>
        {
            float d = D(x, y, 0.42f, 0.42f);
            float t = ((x - 0.6f) + (y - 0.6f)) * 0.7071f, n = Mathf.Abs((x - 0.6f) - (y - 0.6f)) * 0.7071f;
            return (d < 0.28f && d > 0.2f) || (t > 0f && t < 0.3f && n < 0.05f);
        });
        icons[IcBody] = MakeIcon((x, y) => D(x, y, 0.5f, 0.52f) < 0.32f && D(x, y, 0.38f, 0.42f) > 0.08f && D(x, y, 0.62f, 0.42f) > 0.08f);
        icons[IcMoon] = MakeIcon((x, y) => D(x, y, 0.48f, 0.5f) < 0.32f && D(x, y, 0.62f, 0.4f) > 0.28f);
        icons[IcCam] = MakeIcon((x, y) =>
        {
            // 과녁: 고리, 가운데 점, 네 쪽의 눈금
            float d = D(x, y, 0.5f, 0.5f), ax = Mathf.Abs(x - 0.5f), ay = Mathf.Abs(y - 0.5f);
            bool ring = d < 0.3f && d > 0.22f, dot = d < 0.08f;
            bool tick = (ax < 0.04f && ay > 0.3f && ay < 0.42f) || (ay < 0.04f && ax > 0.3f && ax < 0.42f);
            return ring || dot || tick;
        });
    }

    // 아이콘 버튼. 켜진 것은 노란 테두리. 마우스를 올리면 이름이 뜬다.
    bool IconButton(Rect r, int icon, string tip, bool on)
    {
        bool hit = GUI.Button(r, new GUIContent("", tip));
        if (Event.current.type == EventType.Repaint)
        {
            float s = Mathf.Min(r.width, r.height) - 8f;
            GUI.color = on ? new Color(1f, 0.9f, 0.3f) : new Color(0.9f, 0.9f, 0.92f);
            GUI.DrawTexture(new Rect(r.center.x - s / 2f, r.center.y - s / 2f, s, s), icons[icon]);
            if (on) Outline(r, new Color(1f, 0.9f, 0.3f), 2f);
            GUI.color = Color.white;
        }
        return hit;
    }

    // 따라가는 주민의 뇌: 이번 턴에 본 것 → 가운데 층 → 행동마다의 확률
    void DrawBrain(int i, float side)
    {
        int b = i * MindSize;
        float x0 = 8f, y0 = side - 300f;
        Fill(new Rect(x0, y0, 410f, 292f), new Color(0.05f, 0.05f, 0.06f, 0.9f));
        GUI.color = Color.white;
        GUI.Label(new Rect(x0 + 8f, y0 + 4f, 400f, 22f), T("이 주민이 움직이기 전에 본 것  (흰 점 = 자기 자리, 위 = 북)", "What it saw before moving  (white dot = itself, up = north)"));

        var dark = new Color(0.16f, 0.16f, 0.17f);
        string[] names = { T("식물", "Plants"), T("다른 주민", "Others"), T("높낮이", "Height"), T("물", "Water") };
        int[] start = { 0, 25, 49, 74 };
        for (int g = 0; g < 4; g++)
        {
            float gx = x0 + 10f + g * 100f, gy = y0 + 50f;
            GUI.color = Color.white;
            GUI.Label(new Rect(gx, y0 + 27f, 98f, 22f), names[g]);
            for (int k = 0; k < 25; k++)
            {
                float v;
                if (g == 1) v = k == 12 ? 0f : (sbyte)now.mind[b + 25 + (k < 12 ? k : k - 1)] / 127f * 2f;   // 몸 크기
                else v = (sbyte)now.mind[b + start[g] + k] / 127f;
                Color c;
                if (g == 0) c = Color.Lerp(dark, new Color(0.25f, 0.85f, 0.25f), v);
                else if (g == 1) c = v <= 0f ? dark : Color.Lerp(new Color(0.5f, 0.2f, 0.4f), new Color(1f, 0.55f, 0.95f), Mathf.Clamp01(v));
                else if (g == 2) c = v >= 0f ? Color.Lerp(new Color(0.35f, 0.33f, 0.3f), new Color(1f, 0.55f, 0.15f), v) : Color.Lerp(new Color(0.35f, 0.33f, 0.3f), new Color(0.15f, 0.3f, 0.5f), -v);
                else c = Color.Lerp(dark, new Color(0.25f, 0.6f, 1f), v);
                Fill(new Rect(gx + (k % 5) * 17f, gy + (k / 5) * 17f, 16f, 16f), c);
            }
            Fill(new Rect(gx + 2 * 17f + 6f, gy + 2 * 17f + 6f, 4f, 4f), Color.white);
        }

        // 자기 몸
        float by = y0 + 142f;
        string[] me = { T("에너지", "Energy"), T("몸 크기", "Size"), T("수분", "Water"), T("살집", "Fat") };   // 살집: 가득 = 뼈대만큼 참, 빈 것 = 죽는 선
        int meCount = nIn - 99;
        float meStep = 396f / meCount;
        for (int k = 0; k < meCount; k++)
        {
            float v = Mathf.Clamp01((sbyte)now.mind[b + 99 + k] / 127f);
            float bx = x0 + 10f + k * meStep;
            GUI.color = Color.white;
            GUI.Label(new Rect(bx, by, 52f, 22f), me[k]);
            Fill(new Rect(bx + 50f, by + 6f, meStep - 60f, 10f), dark);
            Fill(new Rect(bx + 50f, by + 6f, (meStep - 60f) * v, 10f), k == 3 && v < 0.25f ? new Color(1f, 0.35f, 0.3f) : new Color(0.9f, 0.9f, 0.9f));
        }

        // 가운데 층 16개
        float hy = y0 + 170f;
        GUI.color = Color.white;
        GUI.Label(new Rect(x0 + 10f, hy, 80f, 22f), T("가운데 층", "Neural net"));
        for (int k = 0; k < 16; k++)
        {
            float v = (sbyte)now.mind[b + nIn + k] / 127f;
            Color c = v >= 0f ? Color.Lerp(dark, new Color(0.75f, 0.55f, 1f), v) : Color.Lerp(dark, new Color(0.2f, 0.8f, 0.7f), -v);
            Fill(new Rect(x0 + 92f + k * 19f, hy + 3f, 17f, 17f), c);
        }

        // 고르는 것: 걷기 8방향은 나침반 모양으로, 나머지는 막대로. 노란 테두리 = 실제로 고른 것.
        float ay = y0 + 200f;
        int chosen = now.action[i];
        GUI.color = Color.white;
        GUI.Label(new Rect(x0 + 10f, ay, 80f, 22f), T("걷기", "Walk"));
        int[] dx = { 0, 1, 1, 1, 0, -1, -1, -1 }, dy = { -1, -1, 0, 1, 1, 1, 0, -1 };
        float walk = 0f;
        for (int a = 0; a < 8; a++)
        {
            float p = now.mind[b + nIn + nHid + a] / 255f;
            walk += p;
            var r = new Rect(x0 + 62f + (dx[a] + 1) * 26f, ay + 4f + (dy[a] + 1) * 26f, 24f, 24f);
            if (chosen == a) Fill(new Rect(r.x - 2f, r.y - 2f, r.width + 4f, r.height + 4f), Color.yellow);
            Fill(r, Color.Lerp(dark, new Color(1f, 0.6f, 0.3f), Mathf.Sqrt(p)));
        }
        GUI.color = Color.white;
        GUI.Label(new Rect(x0 + 10f, ay + 24f, 50f, 22f), string.Format("{0:0}%", walk * 100f));
        string[] rest = { T("입에 넣기", "Mouth"), T("쉬기", "Rest"), T("번식", "Breed"), T("물기", "Bite") };
        for (int k = 0; k < nAct - 8; k++)
        {
            float p = now.mind[b + nIn + 24 + k] / 255f;
            float ry = ay + 4f + k * 21f;
            GUI.color = Color.white;
            GUI.Label(new Rect(x0 + 152f, ry - 3f, 70f, 22f), rest[k]);
            if (chosen == 8 + k) Fill(new Rect(x0 + 222f, ry - 2f, 134f, 18f), Color.yellow);
            Fill(new Rect(x0 + 224f, ry, 130f, 14f), dark);
            Fill(new Rect(x0 + 224f, ry, 130f * p, 14f), new Color(1f, 0.6f, 0.3f));
            GUI.color = Color.white;
            GUI.Label(new Rect(x0 + 360f, ry - 3f, 48f, 22f), string.Format("{0:0}%", p * 100f));
        }
        GUI.color = Color.white;
    }

    void SelectAt(Vector2 local, float frac)
    {
        float best = Mathf.Max(10f, cellPx);
        int pick = -1;
        for (int i = 0; i < now.n; i++)
        {
            float d = Vector2.Distance(ToScreen(Where(i, frac)), local);
            if (d < best) { best = d; pick = now.id[i]; }
        }
        selectedId = pick;
        if (pick < 0) spectate = false;   // 빈 곳을 누르면 관전 카메라도 끈다
    }

    // ---- 배치 (뷰어 2판): 위 띠, 지도 (왼쪽 아래 미니맵, 오른쪽 아래 버튼이 떠 있다), 맨 아래 시간 줄. 주민을 고르면 오른쪽에 세로 칸이 열린다.
    bool showHelp = false, showRuns = false, showMenu = false, showSettings = false;
    bool Modal { get { return showMenu || showSettings; } }   // 메뉴나 설정 창이 떠 있다: 뒤의 것은 눌리지 않는다
    int runTab = 0;   // 기록 고르기에서 보고 있는 종류
    float mainW = 64f, mainH = 64f, cellPx = 1f;   // 자세한 지도의 크기와 한 칸의 픽셀 수
    Vector2 infoScroll;

    void Outline(Rect r, Color c, float t)
    {
        Fill(new Rect(r.x, r.y, r.width, t), c);
        Fill(new Rect(r.x, r.yMax - t, r.width, t), c);
        Fill(new Rect(r.x, r.y, t, r.height), c);
        Fill(new Rect(r.xMax - t, r.y, t, r.height), c);
        GUI.color = Color.white;
    }

    void OnGUI()
    {
        Event ev = Event.current;
        if (!active) return;
        GUI.matrix = Matrix4x4.Scale(new Vector3(UiScale, UiScale, 1f));   // 화면 전체 (지도, 단추, 글)를 같은 배율로 키운다
        if (ev.type == EventType.Repaint) GUI.tooltip = "";   // 지난 그림에서 남은 단추 설명을 지운다 (마우스가 단추 위에 있으면 이번 그림에서 다시 적힌다)

        if (font != null)
        {
            // 글꼴 파일의 기본 크기와 상관없이 글씨 크기는 14로 맞춘다 (화면의 자리들이 이 크기에 맞춰져 있다)
            var sk = GUI.skin;
            sk.font = font;
            sk.label.fontSize = sk.button.fontSize = sk.box.fontSize = sk.textField.fontSize = sk.toggle.fontSize = FontSize;
        }

        const float pad = 8f, topH = 30f, timeH = 26f, sideFull = 432f, mmS = 200f;
        var panelCol = new Color(0.07f, 0.07f, 0.08f, 1f);
        var floatCol = new Color(0.05f, 0.05f, 0.06f, 0.88f);
        Fill(new Rect(0, 0, SW, SH), panelCol);
        GUI.color = Color.white;

        bool ready = fs != null && frameCount > 0;
        float frac = playing ? Mathf.Clamp01(pos - (int)pos) : 0f;

        // 고른 주민이 있을 때만 지도 오른쪽에 세로 칸이 열린다
        int selIndex = -1;
        if (!(ready && selectedId >= 0 && now.index.TryGetValue(selectedId, out selIndex))) selIndex = -1;
        float sideW = ready && selectedId >= 0 ? sideFull : 0f;

        var mainRect = new Rect(0f, topH, Mathf.Max(64f, SW - sideW), Mathf.Max(64f, SH - topH - timeH));
        mainW = mainRect.width; mainH = mainRect.height;
        if (ready) cellPx = zoom * Mathf.Max(mainW / width, mainH / height);   // 확대 1 = 세계가 화면을 꼭 채움 (되풀이되어 보이지 않게)
        float spanU = ready ? mainW / (cellPx * width) : 1f, spanV = ready ? mainH / (cellPx * height) : 1f;
        // 지도 구석에 떠 있는 것: 왼쪽 아래 미니맵, 오른쪽 아래 버튼
        var mm = new Rect(pad, mainRect.yMax - mmS - pad, mmS, mmS);
        const float bw = 44f, bh = 38f, bs = 49f;
        var tools = new Rect(mainRect.xMax - (4f * bs + 11f) - pad, mainRect.yMax - 192f - pad, 4f * bs + 11f, 192f);

        bool runsOpen = showRuns || fs == null;
        var popup = new Rect(mainRect.xMax - 468f, topH + 6f, 460f, runsOpen ? 250f : 640f);
        bool overPopup = Modal || ((runsOpen || showHelp) && popup.Contains(ev.mousePosition));
        var distRect = new Rect(mm.xMax + 12f, mm.y - 2f, Mathf.Max(360f, tools.x - mm.xMax - 24f), mmS + 4f);   // 미니맵과 버튼 사이를 꽉 채운다
        bool distOpen = ready && showDist && version >= 11;
        bool overFloat = ready && (mm.Contains(ev.mousePosition) || tools.Contains(ev.mousePosition) || (distOpen && distRect.Contains(ev.mousePosition)));

        // 따라가기: 고른 주민이 화면 가운데에 오게
        if (selIndex >= 0)
        {
            Vector2 c = Where(selIndex, frac);
            center = new Vector2((c.x + 0.5f) / width, 1f - (c.y + 0.5f) / height);
        }

        // ---- 입력
        if (ev.type == EventType.KeyDown && ev.keyCode == KeyCode.Escape)
        {
            // ESC: 열린 창이 있으면 닫고, 없으면 메뉴를 연다. 설정 창에서는 메뉴로 돌아간다
            if (showSettings) { showSettings = false; showMenu = true; }
            else if (showMenu) showMenu = false;
            else if (showHelp || (showRuns && fs != null)) { showHelp = false; showRuns = false; }
            else showMenu = true;
            ev.Use();
        }
        GUI.enabled = !Modal;   // 메뉴나 설정 창이 떠 있으면 뒤의 버튼은 눌리지 않는다
        if (ev.type == EventType.KeyDown && GUIUtility.keyboardControl == 0 && !Modal)
        {
            if (ev.keyCode == KeyCode.Space) { TogglePlay(); ev.Use(); }
            else if ((ev.keyCode == KeyCode.PageDown || ev.keyCode == KeyCode.PageUp) && IsPiece(path))
            {
                // 다음 조각 / 앞 조각
                string to = NeighborPiece(path, ev.keyCode == KeyCode.PageDown ? 1 : -1);
                if (to != null) { follow = false; SwitchPiece(to); }
                ev.Use();
            }
            else if (ev.keyCode == KeyCode.RightArrow) { playing = false; pos = Mathf.Min((int)pos + 1, frameCount - 1); ev.Use(); }
            else if (ev.keyCode == KeyCode.LeftArrow) { playing = false; follow = false; pos = Mathf.Max((int)pos - 1, 0); ev.Use(); }
            else if (ev.keyCode == KeyCode.G)   // 복사해 둔 주민 번호로 찾아 따라간다 (장면을 찾는 도구가 알려 준 번호를 붙여 쓰려고)
            {
                if (int.TryParse((GUIUtility.systemCopyBuffer ?? "").Trim(), out int want) && now.index.ContainsKey(want)) { selectedId = want; spectate = false; }
                ev.Use();
            }
            else if (ev.keyCode == KeyCode.Alpha1) { mode = 0; ev.Use(); }
            else if (ev.keyCode == KeyCode.Alpha2) { mode = 1; ev.Use(); }
            else if (ev.keyCode == KeyCode.Alpha3) { mode = 2; ev.Use(); }
            else if (ev.keyCode == KeyCode.Alpha4) { mode = 3; ev.Use(); }
        }
        if (ready && mainRect.Contains(ev.mousePosition) && !overPopup && !overFloat && dragGene < 0)
        {
            if (ev.type == EventType.ScrollWheel)
            {
                zoom = Mathf.Clamp(zoom * (ev.delta.y > 0 ? 1f / 1.25f : 1.25f), 1f, 64f);
                ev.Use();
            }
            else if (ev.type == EventType.MouseDown && ev.button == 0)
            {
                pressAt = ev.mousePosition;
            }
            else if (ev.type == EventType.MouseDrag && ev.button == 0)
            {
                selectedId = -1; spectate = false;   // 끌면 따라가기를 놓는다 (관전 카메라도 끈다)
                center.x = Mathf.Repeat(center.x - ev.delta.x / (cellPx * width), 1f);
                center.y = Mathf.Repeat(center.y + ev.delta.y / (cellPx * height), 1f);
                ev.Use();
            }
            else if (ev.type == EventType.MouseUp && ev.button == 0)
            {
                if (Vector2.Distance(pressAt, ev.mousePosition) < 4f)
                    SelectAt(ev.mousePosition - new Vector2(mainRect.x, mainRect.y), frac);
            }
        }
        // 미니맵을 누르거나 끌면 그 자리로 간다
        if (ready && mm.Contains(ev.mousePosition) && !overPopup && dragGene < 0 && ev.button == 0 && (ev.type == EventType.MouseDown || ev.type == EventType.MouseDrag))
        {
            selectedId = -1; spectate = false;
            center = new Vector2(Mathf.Clamp01((ev.mousePosition.x - mm.x) / mmS), 1f - Mathf.Clamp01((ev.mousePosition.y - mm.y) / mmS));
            ev.Use();
        }

        // ---- 지도
        Texture2D tex = mode == 0 ? viewTex : mode == 1 ? heatTex : mode == 2 ? kindTex : terrainTex;
        if (ready && ev.type == EventType.Repaint)
        {
            GUI.DrawTextureWithTexCoords(mainRect, tex, new Rect(center.x - spanU / 2f, center.y - spanV / 2f, spanU, spanV));
            if (day > 0 && showNight && mode == 0) { Fill(mainRect, new Color(0.02f, 0.03f, 0.10f, 0.72f * (1f - DayLight()))); GUI.color = Color.white; }   // 밤에는 어둡게
        }
        // 화면 밖으로 나가는 주민은 잘라 낸다. (묶음은 모든 이벤트에서 똑같이 열고 닫아야 다른 칸의 입력이 꼬이지 않는다)
        GUI.BeginGroup(mainRect);
        if (ready && ev.type == EventType.Repaint && showCreatures && now.n > 0) DrawCreatures(frac);
        if (ready && ev.type == EventType.Repaint && version >= 5 && version < 8 && selIndex >= 0) DrawBrain(selIndex, mainH);   // 옛 기록의 뇌 화면은 지도 위에 그대로
        GUI.EndGroup();
        // 따라가는 주민이 방금 낸 말: 머리 위에 떠서 조금 올라가다가 소리가 끝나면 옅어진다 (따라가는 주민은 언제나 지도 한가운데에 있다)
        if (ready && ev.type == EventType.Repaint && sfxOn && sayQ >= 0 && selIndex >= 0 && sayId == selectedId)
        {
            float t = Time.unscaledTime - sayAt, fade = 0.3f;
            if (t > sayLen + fade) sayQ = -1;
            else
            {
                float al = t < sayLen ? 1f : 1f - (t - sayLen) / fade;
                var st = new GUIStyle(GUI.skin.label) { fontSize = 20, alignment = TextAnchor.MiddleCenter };
                string say = T(SayKo[sayQ], SayEn[sayQ]);
                var sr = new Rect(mainRect.center.x - 100f, mainRect.center.y - Mathf.Max(cellPx * 0.9f, 16f) - 30f - 10f * Mathf.Clamp01(t / (sayLen + fade)), 200f, 30f);
                GUI.color = new Color(0f, 0f, 0f, 0.85f * al);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dy = -1; dy <= 1; dy++)
                        if (dx != 0 || dy != 0) GUI.Label(new Rect(sr.x + dx * 2f, sr.y + dy * 2f, sr.width, sr.height), say, st);
                GUI.color = new Color(1f, 1f, 1f, al);
                GUI.Label(sr, say, st);
                GUI.color = Color.white;
            }
        }

        // ---- 위 띠: 지금이 언제인지, 주민 수, 기록·설명 버튼
        Fill(new Rect(0, 0, SW, topH), panelCol);
        GUI.color = Color.white;
        GUILayout.BeginArea(new Rect(pad, 3f, SW - 2f * pad, topH - 4f));
        GUILayout.BeginHorizontal();
        if (ready)
        {
            float prev = Mathf.Sin(2f * Mathf.PI * (step - 10) / Mathf.Max(1, year));
            string when = YearText(step);
            if (day > 0)
            {
                float hour = 24f * ((step % day) / (float)day) + 6f;   // 하루는 해 뜰 녘(6시)에 시작한다
                if (hour >= 24f) hour -= 24f;
                when += string.Format(T("  ·  {0}일째 {1:00}시쯤 ({2})", "  ·  day {0}, about {1:00}h ({2})"), (lifeStart >= 0 && step >= lifeStart ? step - lifeStart : step) / day + 1, Mathf.Floor(hour), DayName());
            }
            when += T("  ·  북쪽 ", "  ·  north ") + SeasonName(season, prev) + T(" / 남쪽 ", " / south ") + SeasonName(-season, -prev);
            GUILayout.Label(when, GUILayout.ExpandWidth(false));
            GUILayout.Space(24f);
            if (version >= 3) GUILayout.Label(T("주민 ", "Residents ") + now.n + T("마리", ""), GUILayout.ExpandWidth(false));
            GUILayout.Space(24f);
            GUILayout.Label(string.Format(T("확대 {0:0.0}배", "Zoom {0:0.0}x"), zoom), GUILayout.ExpandWidth(false));
        }
        else GUILayout.Label(T("누리 — 세계", "Nuri — world"), GUILayout.ExpandWidth(false));
        GUILayout.FlexibleSpace();
        if (fs != null) GUILayout.Label(RunName(path), GUILayout.ExpandWidth(false));
        GUILayout.Space(122f);   // 관전 카메라, 전체 보기, 가까이 버튼의 자리
        GUILayout.EndHorizontal();
        GUILayout.EndArea();
        if (ready)
        {
            if (version >= 3 && IconButton(new Rect(SW - pad - 110f, 2f, 34f, 26f), IcCam, T("관전 카메라 (알아서 주민을 골라 따라가고, 죽으면 다른 주민으로 옮겨 간다)", "Spectator camera (picks a resident to follow, moves on when it dies)"), spectate))
            {
                spectate = !spectate; specGoneAt = -1f;
                // 켤 때 가까이 당긴다: 주민의 몸짓과 머리 위의 말이 보이게 한 칸이 40픽셀쯤 되도록 (이미 더 가까우면 그대로)
                if (spectate && width > 0) zoom = Mathf.Clamp(Mathf.Max(zoom, 40f / Mathf.Max(mainW / width, mainH / height)), 1f, 64f);
                if (spectate && !now.index.ContainsKey(selectedId)) selectedId = -1;   // 죽은 주민을 붙들고 있었으면 바로 새로 고른다
            }
            if (IconButton(new Rect(SW - pad - 72f, 2f, 34f, 26f), IcWhole, T("전체 보기", "Whole world"), false)) { zoom = 1f; center = new Vector2(0.5f, 0.5f); selectedId = -1; spectate = false; }
            if (IconButton(new Rect(SW - pad - 34f, 2f, 34f, 26f), IcNear, T("가까이", "Zoom in"), false)) zoom = Mathf.Max(zoom, 6f);
        }

        if (ready)
        {
            // ---- 맨 아래: 시간 줄
            float ty = mainRect.yMax;
            var barRect = new Rect(pad + 196f, ty + 7f, SW - 2f * pad - 196f, 14f);
            if (IsLapse)
            {
                // 타임랩스: 반 해에 한 장이라 두 철이 번갈아 나온다. 한 철만 골라 볼 수 있다 (이름은 장면에서 읽는다)
                const float lw = 104f;
                barRect.width -= 3f * lw + 12f;
                string[] names = { T("둘 다", "both"), LapseName(0), LapseName(1) };
                for (int k = 0; k < 3; k++)
                {
                    if (names[k] == "") continue;
                    var r = new Rect(barRect.xMax + 12f + k * lw, ty + 1f, lw - 4f, 24f);
                    GUI.color = lapsePick == k ? Color.white : new Color(1f, 1f, 1f, 0.55f);
                    if (GUI.Button(r, names[k])) lapsePick = k;
                    GUI.color = Color.white;
                }
            }
            if (pieceAt >= 0 && pieceList.Count > 1)
            {
                // 조각으로 쌓인 세계: 막대 하나가 조각 전부를 덮는다. 지워진 해는 건너뛰고 있는 조각만 이어 붙인다
                int per = Mathf.Max(1, Mathf.Max(frameCount, year / 4));   // 조각 하나의 장면 수 (반 해, 주민은 2턴마다)
                float all = pieceAt * per + Mathf.Min(pos, per - 1);
                // 마지막 조각은 덜 찬 것일 수 있다 (세상이 반 해의 중간에서 멈췄다). 그 조각을 열고 있으면 실제 장면 수로 센다
                int total = pieceAt == pieceList.Count - 1 ? pieceAt * per + frameCount : pieceList.Count * per;
                GUI.Label(new Rect(pad, ty + 2f, 190f, 22f), string.Format(T("프레임 {0} / {1}", "Frame {0} / {1}"), (int)all + 1, total));
                float na = GUI.HorizontalSlider(barRect, all, 0f, total - 1);
                if (Mathf.Abs(na - all) > 0.001f)
                {
                    playing = false; follow = false;
                    int to = Mathf.Clamp((int)(na / per), 0, pieceList.Count - 1);
                    float inside = na - to * per;
                    if (to != pieceAt) SwitchPiece(pieceList[to]);
                    if (fs != null) pos = Mathf.Clamp(inside, 0f, Mathf.Max(0, frameCount - 1));
                }
            }
            else
            {
                GUI.Label(new Rect(pad, ty + 2f, 190f, 22f), string.Format(T("프레임 {0} / {1}", "Frame {0} / {1}"), (int)pos + 1, frameCount));
                float np = GUI.HorizontalSlider(barRect, pos, 0f, Mathf.Max(1, frameCount - 1));
                if (Mathf.Abs(np - pos) > 0.001f) { pos = np; playing = false; follow = false; }
            }

            // ---- 지도 왼쪽 아래: 미니맵 (세계 전체). 흰 네모 = 지도가 보는 자리.
            if (ev.type == EventType.Repaint)
            {
                Fill(new Rect(mm.x - 2f, mm.y - 2f, mm.width + 4f, mm.height + 4f), new Color(0f, 0f, 0f, 0.9f));
                GUI.color = Color.white;
                GUI.DrawTextureWithTexCoords(mm, tex, new Rect(0f, 0f, 1f, 1f));
            }
            GUI.BeginGroup(mm);
            if (ev.type == EventType.Repaint)
            {
                if (showCreatures)
                {
                    for (int i = 0; i < now.n; i++)
                    {
                        if (now.id[i] == selectedId) continue;
                        Fill(new Rect((now.x[i] + 0.5f) / width * mmS - 1f, (now.y[i] + 0.5f) / height * mmS - 1f, 2f, 2f), Pass(i) ? new Color(1f, 0.55f, 0.95f, 0.9f) : GrayCol);
                    }
                    if (selIndex >= 0) Fill(new Rect((now.x[selIndex] + 0.5f) / width * mmS - 3f, (now.y[selIndex] + 0.5f) / height * mmS - 3f, 6f, 6f), Color.yellow);
                }
                if (spanU < 0.999f || spanV < 0.999f)
                {
                    float rw = spanU * mmS, rh = spanV * mmS, cx = center.x * mmS, cy = (1f - center.y) * mmS;
                    for (int oy = -1; oy <= 1; oy++)
                        for (int ox = -1; ox <= 1; ox++)   // 세계의 끝은 반대쪽과 이어진다
                            Outline(new Rect(cx - rw / 2f + ox * mmS, cy - rh / 2f + oy * mmS, rw, rh), Color.white, 2f);
                }
                GUI.color = Color.white;
            }
            GUI.EndGroup();

            // ---- 지도 오른쪽 아래: 아이콘 버튼 (마우스를 올리면 이름이 뜬다)
            if (ev.type == EventType.Repaint) { Fill(tools, floatCol); GUI.color = Color.white; }
            float bx = tools.x + 8f, by = tools.y + 8f;
            if (IconButton(new Rect(bx, by, bw, bh), playing ? IcPause : IcPlay, playing ? T("정지 (스페이스)", "Pause (space)") : T("재생 (스페이스)", "Play (space)"), false)) TogglePlay();
            if (IconButton(new Rect(bx + bs, by, bw, bh), IcStart, T("처음으로", "To start"), false)) { if (pieceAt > 0) SwitchPiece(pieceList[0]); pos = 0f; follow = false; }
            if (IconButton(new Rect(bx + 2f * bs, by, bw, bh), IcEnd, T("끝 따라가기 (돌고 있는 기록의 맨 끝을 본다)", "Follow the end (of a world still running)"), follow)) follow = !follow;
            if (version >= 11 && IconButton(new Rect(bx + 3f * bs, by, bw, bh), IcDist, T("분포 보기 (유전자마다 주민들이 어디에 몰려 있나)", "Distribution (where residents cluster, per gene)"), showDist)) showDist = !showDist;
            if (distOpen) DrawDist(distRect, selIndex, !Modal);
            else dragGene = -1;
            GUI.Label(new Rect(bx, by + 41f, 4f * bs, 22f), string.Format(T("빠르기: 초당 {0:0.#} 프레임", "Speed: {0:0.#} frames/s"), Mathf.Pow(2f, speedExp)));
            speedExp = GUI.HorizontalSlider(new Rect(bx, by + 64f, 4f * bs - 5f, 14f), speedExp, 0f, 10f);
            string[] modeTip = { T("1 모습", "1 Look"), T("2 기온", "2 Temperature"), T("3 식물의 종류", "3 Plant kinds"), T("4 지형", "4 Terrain") };
            for (int k = 0; k < 4; k++)
                if (IconButton(new Rect(bx + k * bs, by + 86f, bw, bh), IcLook + k, modeTip[k], mode == k)) mode = k;
            if (version >= 3 && IconButton(new Rect(bx, by + 132f, bw, bh), IcBody, T("주민 보이기", "Show residents"), showCreatures)) showCreatures = !showCreatures;
            if (day > 0 && IconButton(new Rect(bx + bs, by + 132f, bw, bh), IcMoon, string.Format(T("밤에 화면을 어둡게 (지금 밝기 {0:0}%)", "Darken at night (light now {0:0}%)"), DayLight() * 100f), showNight)) showNight = !showNight;
            if (version >= 11 && IconButton(new Rect(bx + 2f * bs, by + 132f, bw, bh), IcFilter, T("걸러 보기 (분포 창의 손잡이로 범위를 잡는다. 범위 밖은 회색)", "Filter (set ranges with the handles in Distribution; the rest turn gray)"), filterOn && AnyFilter()))
            {
                if (!AnyFilter()) showDist = true;   // 잡아 둔 범위가 없으면 분포 창을 연다
                else filterOn = !filterOn;
            }
            if (IconButton(new Rect(bx + 3f * bs, by + 132f, bw, bh), IcGear, T("메뉴 (ESC)", "Menu (ESC)"), false)) showMenu = true;

            // ---- 지도 오른쪽: 고른 주민 (골랐을 때만 열린다). 위는 뇌, 아래는 나머지.
            if (sideW > 0f)
            {
                float sx = mainRect.xMax + 10f, sy = topH + 4f, sw = sideW - 20f;
                if (selIndex >= 0)
                {
                    GUI.Label(new Rect(sx, sy, 300f, 22f), T("주민 #", "Resident #") + now.id[selIndex] + T("   세대 ", "   gen ") + now.gen[selIndex] + (version >= 21 ? (now.grown[selIndex] / 255f < reproGrown ? T("   미성년", "   juvenile") : T("   성체", "   adult")) : ""));
                    if (GUI.Button(new Rect(sx + sw - 74f, sy, 74f, 20f), T("놓기", "Release"))) { selectedId = -1; spectate = false; }
                    // 뇌 (시각·신경망·행동·기억·후각), 그 아래 막대들. 창이 낮으면 세로로 굴린다.
                    float contentH = (version >= 8 ? BrainH + 8f : 0f) + (version >= 11 ? StatsH : 30f);
                    var view = new Rect(mainRect.xMax + 2f, sy + 28f, sideW - 2f, mainRect.yMax - sy - 28f);
                    infoScroll = GUI.BeginScrollView(view, infoScroll, new Rect(0f, 0f, sideW - 22f, contentH));
                    if (ev.type == EventType.Repaint)
                    {
                        float yy = 0f;
                        if (version >= 8) { DrawBrain8(selIndex, 8f, 0f); yy = BrainH + 8f; }
                        if (version >= 11) DrawStats(selIndex, 8f, yy);
                        else GUI.Label(new Rect(8f, yy, 400f, 22f), string.Format(T("몸 크기 {0:0.00}   에너지 {1:0}%", "Size {0:0.00}   energy {1:0}%"), now.body[selIndex], now.energy[selIndex] / 255f * 100f));
                    }
                    GUI.EndScrollView();
                }
                else
                {
                    GUI.Label(new Rect(sx, sy, sw, 22f), T("따라가던 주민 #", "Resident #") + selectedId + T(" 은(는) 죽었다", " has died"));
                    if (GUI.Button(new Rect(sx, sy + 26f, 56f, 20f), T("확인", "OK"))) selectedId = -1;
                }
            }
        }

        // ---- 멸망 화면 (주민이 하나도 없을 때. 관전 카메라가 꺼져 있어도 뜬다): 세계 전체 위에 글
        if (ready && overPhase == 2)
        {
            // 타임랩스를 트는 동안: 아래쪽에 무엇을 보고 있는지 한 줄
            var cap = new GUIStyle(GUI.skin.label) { fontSize = 22, alignment = TextAnchor.MiddleCenter };
            var cr = new Rect(mainRect.center.x - 220f, mainRect.yMax - 64f, 440f, 40f);
            if (ev.type == EventType.Repaint) { Fill(cr, new Color(0f, 0f, 0f, 0.6f)); GUI.color = Color.white; }
            GUI.Label(cr, string.Format(T("이 세상의 타임랩스 · {0:0.0}해", "Timelapse of this world · year {0:0.0}"), NuriYear(step)), cap);
        }
        // 멸망 글은 다음 일이 정해질 때까지 내내 떠 있다 (사용자). 타임랩스가 뒤에서 도는 동안에는 지도가 보이게 위쪽으로 올리고 글 뒤만 어둡게 한다
        if (ready && (overPhase >= 2 && path == overLapse || overPhase < 2 && specOver && now.n == 0))
        {
            var big = new GUIStyle(GUI.skin.label) { fontSize = 40, alignment = TextAnchor.MiddleCenter };
            var mid = new GUIStyle(GUI.skin.label) { fontSize = 22, alignment = TextAnchor.MiddleCenter };
            bool up = overPhase >= 2 && IsLapse;
            float cy = up ? mainRect.y + 126f : mainRect.center.y;
            if (ev.type == EventType.Repaint)
            {
                if (!up) Fill(mainRect, new Color(0f, 0f, 0f, 0.55f));   // 타임랩스가 뒤에서 돌 때는 덮지 않는다
                else
                {
                    // 네모 대신 가장자리가 흐린 음영을 글 뒤에만 깐다 (사용자: 음영이 있으면 더 잘 보이겠다)
                    float shw = Mathf.Min(mainRect.width, 980f);
                    GUI.color = new Color(1f, 1f, 1f, 0.6f);
                    GUI.DrawTexture(new Rect(mainRect.center.x - shw / 2f, cy - 190f, shw, 330f), shade);
                }
                GUI.color = Color.white;
            }
            EdgeLabel(new Rect(mainRect.x, cy - 96f, mainRect.width, 56f), T("세상이 멸망하였습니다", "This world has ended"), big, 3f);
            float lived = overLived;
            string line = overGen > 0 ? string.Format(T("{0:0.0}해를 살았고, {1}세대까지 이어졌습니다", "It lived {0:0.0} years and reached generation {1}"), lived, overGen)
                                      : string.Format(T("{0:0.0}해를 살았습니다", "It lived {0:0.0} years"), lived);
            EdgeLabel(new Rect(mainRect.x, cy - 30f, mainRect.width, 34f), line, mid, 2f);
            EdgeLabel(new Rect(mainRect.x, cy + 8f, mainRect.width, 34f), T("다음 세상을 기대하세요", "A new world will follow"), mid, 2f);
            // "종료하기" 단추는 두지 않는다: 끝내기는 ESC 메뉴에 있다 (사용자)
        }

        // ---- 알림 띠: 조각의 이름과 안의 턴이 어긋날 때 (지도 위쪽에 가로로)
        if (fs != null && pieceWarn != "")
        {
            var band = new Rect(mainRect.x, topH, mainRect.width, 28f);
            Fill(band, new Color(0.32f, 0.22f, 0.02f, 0.94f));
            Fill(new Rect(band.x, band.yMax - 2f, band.width, 2f), new Color(1f, 0.78f, 0.2f));
            GUI.color = new Color(1f, 0.86f, 0.4f);
            GUI.Label(new Rect(band.x + 12f, band.y + 1f, band.width - 24f, 24f), pieceWarn);
            GUI.color = Color.white;
        }

        // ---- 떠 있는 창: 기록 고르기 / 설명 (지도 위, 오른쪽 위)
        if (runsOpen)
        {
            Fill(popup, new Color(0.05f, 0.05f, 0.06f, 0.96f));
            Outline(popup, new Color(0.4f, 0.4f, 0.42f), 1f);
            GUILayout.BeginArea(new Rect(popup.x + 8f, popup.y + 6f, popup.width - 16f, popup.height - 12f));
            GUILayout.BeginHorizontal();
            GUILayout.Label(T("기록 고르기 (새것이 위)", "Pick a recording (newest first)"));
            if (GUILayout.Button(T("목록 새로 읽기", "Refresh"), GUILayout.Width(110))) FindRuns();
            if (fs != null && GUILayout.Button(T("닫기", "Close"), GUILayout.Width(52))) showRuns = false;
            GUILayout.EndHorizontal();
            var tabCount = new int[4];
            for (int i = 0; i < runs.Count; i++) tabCount[RunKind(runs[i])]++;
            runTab = GUILayout.Toolbar(runTab, new string[] {
                T("최근 기록", "Recent") + " " + tabCount[0], T("표본", "Samples") + " " + tabCount[1],
                T("타임랩스", "Timelapse") + " " + tabCount[2], T("그 밖", "Other") + " " + tabCount[3] }, GUILayout.Height(22));
            runsScroll = GUILayout.BeginScrollView(runsScroll, GUILayout.Height(126f));
            for (int i = 0; i < runs.Count; i++)
            {
                if (RunKind(runs[i]) != runTab) continue;
                bool cur = fs != null && (runs[i] == path || (IsPiece(runs[i]) && IsPiece(path) && InSamples(runs[i]) == sampleMode && (sampleMode ? PieceGroup(runs[i]) == PieceGroup(path) : WorldRoot(runs[i]) == WorldRoot(path))));
                if (GUILayout.Button((cur ? "▶ " : "") + RunName(runs[i]), GUILayout.Height(20)) && !cur)
                {
                    path = runs[i];
                    sampleMode = IsPiece(path) && InSamples(path);
                    Open();
                    active = true;
                    showRuns = false;
                }
            }
            if (runs.Count == 0) GUILayout.Label(T("runs 폴더에 기록이 없다", "No recordings in the runs folder"));
            else if (tabCount[runTab] == 0) GUILayout.Label(T("이 종류의 기록은 없다", "No recordings of this kind"));
            GUILayout.EndScrollView();
            GUILayout.BeginHorizontal();
            path = GUILayout.TextField(path);
            if (GUILayout.Button(T("열기", "Open"), GUILayout.Width(50))) { Open(); active = true; }
            GUILayout.EndHorizontal();
            if (error != "") GUILayout.Label(T("오류: ", "Error: ") + error);
            GUILayout.EndArea();
        }
        else if (showHelp)
        {
            Fill(popup, new Color(0.05f, 0.05f, 0.06f, 0.96f));
            Outline(popup, new Color(0.4f, 0.4f, 0.42f), 1f);
            GUILayout.BeginArea(new Rect(popup.x + 8f, popup.y + 6f, popup.width - 16f, popup.height - 12f));
            if (english)
            {
                GUILayout.Label("Controls\nSpace = play / pause,  ← → = one frame\nWheel = zoom,  drag = move,  click the minimap = go there\nClick a resident = follow it (its panel opens on the right)\n1~4 = change the view,  ESC = menu (settings are inside)\nTarget button (top right) = spectator camera: picks a resident to follow and moves on when it dies");
                GUILayout.Space(6f);
                if (mode == 0)
                    GUILayout.Label("View now: Look\nGreen = plants, sand = dry ground, brown = wet soil,\ngray = rock, blue = rivers and lakes, white = snow and ice");
                else if (mode == 1)
                    GUILayout.Label("View now: Temperature\nPurple / blue = below zero, white = around 0°,\ngreen = cool, yellow = warm, red = hot");
                else if (mode == 2)
                    GUILayout.Label("View now: Plants\nPlant genes shown as color. Red = likes heat,\ngreen = thirsty, blue = tolerates a wide range.");
                else
                    GUILayout.Label("View now: Terrain\nOrange = steep (hard to cross),\nred = cliff (cannot cross), dark blue = deep sea");
                GUILayout.Space(6f);
                GUILayout.Label("Residents\nBright pink = fed, dark red = starving, circle size = body size\nSky-blue edge = swimming, pale blue = wading\nThick red edge = just bitten,  red haze = smells of meat\nRed stain on the ground = corpse (darkens as it rots)\nEyes = facing, yellow cells = what the followed resident sees\nGray = outside the filter ranges\nMinimap: pink dot = resident, yellow = followed, white box = current view");
                GUILayout.Space(6f);
                GUILayout.Label("Resident panel\nSight: plants, bodies, height and water it sees. White dot = itself, up = facing\nNeural net: the middle step from senses to action. Color = how active\nActions: bar = chance of choosing it, yellow edge = the one chosen\nMemory: cells written last turn and read this turn\nSmell: scent from 8 directions. White dot = itself, up = ahead\nNow = as it is, Traits = current values, Genes = inherited\nSight (trait) = how well the eyes work in this light\nPlant / Meat digest = share of energy recovered from food (set by diet)\nBirth strain = weakness for a while after giving birth\nDistribution: brighter = more residents at that value. Yellow line = followed,\nnumber = average. Drag the two handles to set a range; Reset clears all.");
            }
            else
            {
                GUILayout.Label("조작\n스페이스 = 재생·정지,  ← → = 한 프레임씩\n휠 = 확대·축소,  끌기 = 이동,  미니맵 누르기 = 그 자리로\n주민 누르기 = 따라가기 (오른쪽에 그 주민의 칸이 열린다)\n1~4 = 보기 바꾸기,  ESC = 메뉴 (설정은 그 안에)\n과녁 단추 (오른쪽 위) = 관전 카메라: 알아서 주민을 골라 따라가고, 죽으면 다른 주민으로 옮겨 간다");
                GUILayout.Space(6f);
                if (mode == 0)
                    GUILayout.Label("지금 보기: 모습\n초록 = 식물, 모래색 = 메마른 땅, 갈색 = 젖은 흙,\n회색 = 바위, 파랑 = 강과 호수, 흰색 = 눈과 얼음");
                else if (mode == 1)
                    GUILayout.Label("지금 보기: 기온\n보라·파랑 = 영하, 흰색 = 0도 안팎,\n초록 = 선선함, 노랑 = 따뜻함, 빨강 = 더움");
                else if (mode == 2)
                    GUILayout.Label("지금 보기: 식물\n식물의 유전자를 색으로 본 것. 빨강 = 더위를 좋아함,\n초록 = 물 욕심이 큼, 파랑 = 넓은 기온을 견딤.");
                else
                    GUILayout.Label("지금 보기: 지형\n주황 = 가파른 곳 (가기 힘듦),\n빨강 = 절벽 (못 감), 짙은 파랑 = 깊은 바다");
                GUILayout.Space(6f);
                GUILayout.Label("주민\n밝은 분홍 = 배부름, 어두운 붉은색 = 굶주림, 동그라미의 크기 = 몸 크기\n하늘색 테두리 = 헤엄치는 중, 옅은 파랑 = 물을 걷는 중\n굵은 빨간 테두리 = 방금 물렸다,  붉은 기운 = 살 냄새가 나는 주민\n땅의 붉은 얼룩 = 주검 (썩으면 거무스름)\n눈 = 향한 쪽, 노란 칸 = 따라가는 주민의 눈이 보는 칸\n회색 = 걸러 보기의 범위 밖\n미니맵: 분홍 점 = 주민, 노란 점 = 따라가는 주민, 흰 네모 = 지금 보는 자리");
                GUILayout.Space(6f);
                GUILayout.Label("고른 주민의 칸\n시각: 식물, 주민과 주검, 높낮이, 물을 본 것. 흰 점 = 자기, 위 = 향한 쪽\n신경망: 본 것과 맡은 것이 행동으로 바뀌는 중간 단계. 색 = 칸이 켜진 정도\n행동: 막대 = 그 행동을 고를 확률, 노란 테두리 = 실제로 고른 것\n기억: 지난 턴에 적어 두고 이번 턴에 읽는 칸\n후각: 둘레 8방향에서 오는 냄새. 흰 점 = 자기, 위 = 앞\n지금 = 있는 그대로, 특징 = 현재 값, 유전자 = 물려받은 것\n시력 = 지금 밝기에서 눈이 보이는 정도 (낮눈은 밤에 떨어진다)\n풀 소화·고기 소화 = 먹은 것에서 에너지를 건지는 비율 (식성이 정한다)\n출산 후유증 = 낳은 뒤 한동안 약해진 정도\n분포: 밝을수록 그 값의 주민이 많다. 노란 금 = 고른 주민, 오른쪽 숫자 = 평균\n손잡이 둘을 끌어 범위를 잡는다. 초기화 = 모두 풀기");
            }
            GUILayout.EndArea();
            if (GUI.Button(new Rect(popup.xMax - 60f, popup.y + 6f, 52f, 20f), T("닫기", "Close"))) showHelp = false;
        }

        // ---- 메뉴 (ESC 또는 톱니 버튼): 화면 가운데. 설정들은 따로 "설정" 창에 모은다
        GUI.enabled = true;
        var dimCol = new Color(0f, 0f, 0f, 0.5f); var winCol = new Color(0.07f, 0.07f, 0.08f, 0.98f); var edgeCol = new Color(0.45f, 0.45f, 0.48f); var onCol = new Color(1f, 0.9f, 0.3f);
        if (showMenu)
        {
            var mr = new Rect(SW / 2f - 140f, SH / 2f - 115f, 280f, 230f);
            Fill(new Rect(0, 0, SW, SH), dimCol);
            Fill(mr, winCol);
            Outline(mr, edgeCol, 1f);
            Head(mr.x + 16f, mr.y + 10f, T("메뉴", "Menu"));
            float my = mr.y + 40f, mw = mr.width - 32f;
            if (GUI.Button(new Rect(mr.x + 16f, my, mw, 30f), T("기록 고르기", "Pick a recording"))) { showMenu = false; showHelp = false; showRuns = true; FindRuns(); if (fs != null) runTab = RunKind(path); }
            if (GUI.Button(new Rect(mr.x + 16f, my + 36f, mw, 30f), T("설명", "Help"))) { showMenu = false; showRuns = false; showHelp = true; }
            if (GUI.Button(new Rect(mr.x + 16f, my + 72f, mw, 30f), T("설정", "Settings"))) { showMenu = false; showSettings = true; }
            if (GUI.Button(new Rect(mr.x + 16f, my + 108f, mw, 30f), T("뷰어 끝내기", "Quit viewer")))
            {
#if UNITY_EDITOR
                UnityEditor.EditorApplication.isPlaying = false;
#else
                Application.Quit();
#endif
            }
            if (GUI.Button(new Rect(mr.x + 16f, my + 144f, mw, 30f), T("닫기 (ESC)", "Close (ESC)"))) showMenu = false;
        }

        // ---- 설정 창 (메뉴의 "설정"): 설정들만 모아 놓는다. 세상의 설정 (TOML)도 나중에 여기에
        if (showSettings)
        {
            var sr = new Rect(SW / 2f - 190f, SH / 2f - 330f, 380f, 660f);
            Fill(new Rect(0, 0, SW, SH), dimCol);
            Fill(sr, winCol);
            Outline(sr, edgeCol, 1f);
            Head(sr.x + 16f, sr.y + 10f, T("설정", "Settings"));
            float x1 = sr.x + 16f, y0 = sr.y + 40f, sw = sr.width - 32f, hw = sw / 2f - 3f, x2 = x1 + sw / 2f + 3f;

            GUI.Label(new Rect(x1, y0, sw, 22f), T("말", "Language"));
            var koR = new Rect(x1, y0 + 22f, hw, 30f); var enR = new Rect(x2, y0 + 22f, hw, 30f);
            if (GUI.Button(koR, "한국어")) { english = false; PlayerPrefs.SetInt(LangKey, 0); }
            if (GUI.Button(enR, "English")) { english = true; PlayerPrefs.SetInt(LangKey, 1); }
            if (ev.type == EventType.Repaint) Outline(english ? enR : koR, onCol, 2f);

            Head(x1, y0 + 66f, T("관전 카메라", "Spectator camera"));
            GUI.Label(new Rect(x1, y0 + 92f, sw, 22f), T("고르는 주민", "Picks"));
            var pe = new Rect(x1, y0 + 114f, hw, 30f); var pr = new Rect(x2, y0 + 114f, hw, 30f);
            if (GUI.Button(pe, new GUIContent(T("에너지", "Energy"), T("다 자란 주민 가운데 에너지가 가장 많은 주민", "The adult with the most energy")))) { specPick = 0; PlayerPrefs.SetInt(SpecPickKey, 0); }
            if (GUI.Button(pr, new GUIContent(T("랜덤", "Random"), T("살아 있는 주민 가운데 아무나", "Any living resident")))) { specPick = 1; PlayerPrefs.SetInt(SpecPickKey, 1); }
            if (ev.type == EventType.Repaint) Outline(specPick == 1 ? pr : pe, onCol, 2f);

            GUI.Label(new Rect(x1, y0 + 150f, sw, 22f), T("옮기는 때", "Moves on"));
            var td = new Rect(x1, y0 + 172f, hw, 30f); var tt = new Rect(x2, y0 + 172f, hw, 30f);
            if (GUI.Button(td, new GUIContent(T("죽을 때만", "On death"), T("따라가던 주민이 죽으면 잠깐 머문 뒤 옮긴다", "Stays a moment after the resident dies, then moves on")))) { specTimed = false; PlayerPrefs.SetInt(SpecTimedKey, 0); }
            if (GUI.Button(tt, new GUIContent(T("시간으로도", "Also by time"), T("죽지 않아도 아래의 시간을 따라갔으면 다른 주민으로 옮긴다", "Also moves on after following one resident for the time below")))) { specTimed = true; PlayerPrefs.SetInt(SpecTimedKey, 1); specSince = Time.unscaledTime; }
            if (ev.type == EventType.Repaint) Outline(specTimed ? tt : td, onCol, 2f);

            // 숫자 둘: 막대로 바꾼다 (머무는 시간은 0.5초 단위, 따라가는 시간은 1분 단위)
            GUI.Label(new Rect(x1, y0 + 210f, sw, 22f), string.Format(T("죽은 자리에 머무는 시간: {0:0.#}초", "Stay where it died: {0:0.#} s"), specStay));
            float ns = Mathf.Round(GUI.HorizontalSlider(new Rect(x1, y0 + 236f, sw, 14f), specStay, 0f, 10f) * 2f) / 2f;
            if (ns != specStay) { specStay = ns; PlayerPrefs.SetFloat(SpecStayKey, ns); }
            GUI.color = specTimed ? Color.white : new Color(1f, 1f, 1f, 0.45f);   // "죽을 때만"이면 쓰이지 않는 값이라 흐리게
            GUI.Label(new Rect(x1, y0 + 258f, sw, 22f), string.Format(T("한 주민을 따라가는 시간: {0:0}분", "Follow one resident for: {0:0} min"), specTurnMin));
            float nt = Mathf.Round(GUI.HorizontalSlider(new Rect(x1, y0 + 284f, sw, 14f), specTurnMin, 1f, 30f));
            if (nt != specTurnMin) { specTurnMin = nt; PlayerPrefs.SetFloat(SpecTurnKey, nt); specSince = Time.unscaledTime; }
            GUI.color = Color.white;

            // 멸망 뒤: 멸망 글을 띄워 두는 시간 (1초 단위)과 그 뒤에 한 번 트는 타임랩스의 빠르기 (초당 장면 수)
            GUI.Label(new Rect(x1, y0 + 306f, sw, 22f), string.Format(T("멸망 뒤 타임랩스를 틀기까지: {0:0}초", "Timelapse starts after: {0:0} s"), overWait));
            float nw = Mathf.Round(GUI.HorizontalSlider(new Rect(x1, y0 + 332f, sw, 14f), overWait, 3f, 60f));
            if (nw != overWait) { overWait = nw; PlayerPrefs.SetFloat(OverWaitKey, nw); }
            GUI.Label(new Rect(x1, y0 + 354f, sw, 22f), string.Format(T("멸망 뒤 타임랩스: 1초에 {0:0}장 ({1:0.#}해)", "Timelapse after the ending: {0:0} frames/s ({1:0.#} years)"), lapseFps, lapseFps / 2f));
            float nf = Mathf.Round(GUI.HorizontalSlider(new Rect(x1, y0 + 380f, sw, 14f), lapseFps, 1f, 32f));
            if (nf != lapseFps) { lapseFps = nf; PlayerPrefs.SetFloat(LapseFpsKey, nf); }

            var lo = new Rect(x1, y0 + 404f, hw, 30f); var ll = new Rect(x2, y0 + 404f, hw, 30f);
            if (GUI.Button(lo, new GUIContent(T("한 번", "Once"), T("타임랩스를 한 번 틀고 마지막 장면에 멈춘다", "Plays the timelapse once and stops on its last frame")))) { lapseLoop = false; PlayerPrefs.SetInt(LapseLoopKey, 0); }
            if (GUI.Button(ll, new GUIContent(T("되풀이", "Loop"), T("타임랩스를 끝까지 틀면 처음부터 다시 튼다", "Starts the timelapse over when it reaches the end")))) { lapseLoop = true; PlayerPrefs.SetInt(LapseLoopKey, 1); if (overPhase == 3 && IsLapse) { overPhase = 2; playing = true; pos = 0f; } }
            if (ev.type == EventType.Repaint) Outline(lapseLoop ? ll : lo, onCol, 2f);

            // 화면의 크기: 단추와 글의 배율 (화면 세로에 맞춘 값에 곱한다). 끄는 동안 화면이 같이 움직이지 않게 막대가 아니라 단추로
            GUI.Label(new Rect(x1, y0 + 448f, sw - 96f, 30f), string.Format(T("단추와 글의 크기: {0:0.##}배 (지금 {1:0.##}배)", "Size of buttons and text: x{0:0.##} (now x{1:0.##})"), uiUser, UiScale));
            if (GUI.Button(new Rect(x1 + sw - 92f, y0 + 448f, 44f, 30f), "-")) { uiUser = Mathf.Max(0.5f, uiUser - 0.25f); PlayerPrefs.SetFloat(UiScaleKey, uiUser); }
            if (GUI.Button(new Rect(x1 + sw - 44f, y0 + 448f, 44f, 30f), "+")) { uiUser = Mathf.Min(2f, uiUser + 0.25f); PlayerPrefs.SetFloat(UiScaleKey, uiUser); }

            // 주민의 소리: 따라가는 주민이 한 일에 맞춰 짧은 소리를 낸다
            GUI.Label(new Rect(x1, y0 + 488f, sw, 22f), T("따라가는 주민의 소리", "Sounds of the followed resident"));
            float tw = (sw - 12f) / 3f;
            var s0 = new Rect(x1, y0 + 510f, tw, 30f); var s1 = new Rect(x1 + tw + 6f, y0 + 510f, tw, 30f); var s2 = new Rect(x1 + 2f * (tw + 6f), y0 + 510f, tw, 30f);
            string sfxTip = T("입에 넣기, 삼키기, 뱉기, 물기, 번식, 쉬기, 킁킁에 소리가 난다", "Mouth, swallow, spit, bite, breed, rest and sniff make a sound");
            if (GUI.Button(s0, T("끔", "Off"))) { sfxOn = false; PlayerPrefs.SetInt(SfxKey, 0); }
            if (GUI.Button(s1, new GUIContent(T("효과음", "Effects"), sfxTip))) { sfxOn = true; sfxKind = 0; sfxClips = null; PlayerPrefs.SetInt(SfxKey, 1); PlayerPrefs.SetInt(SfxKindKey, 0); }
            if (GUI.Button(s2, new GUIContent(T("목소리", "Voice"), sfxTip))) { sfxOn = true; sfxKind = 1; sfxClips = null; PlayerPrefs.SetInt(SfxKey, 1); PlayerPrefs.SetInt(SfxKindKey, 1); }
            if (ev.type == EventType.Repaint) Outline(!sfxOn ? s0 : sfxKind == 1 ? s2 : s1, onCol, 2f);

            if (GUI.Button(new Rect(x1, y0 + 566f, hw, 30f), T("뒤로 (ESC)", "Back (ESC)"))) { showSettings = false; showMenu = true; }
            if (GUI.Button(new Rect(x2, y0 + 566f, hw, 30f), T("닫기", "Close"))) showSettings = false;
        }

        // 마우스를 올린 버튼의 이름
        if (ev.type == EventType.Repaint && !string.IsNullOrEmpty(GUI.tooltip))
        {
            Vector2 sz = GUI.skin.label.CalcSize(new GUIContent(GUI.tooltip));
            var tr = new Rect(Mathf.Min(ev.mousePosition.x, SW - sz.x - 18f), ev.mousePosition.y - 28f, sz.x + 12f, 24f);
            Fill(tr, new Color(0f, 0f, 0f, 0.95f));
            GUI.color = Color.white;
            GUI.Label(new Rect(tr.x + 6f, tr.y + 1f, sz.x + 4f, 22f), GUI.tooltip);
        }
    }
}
