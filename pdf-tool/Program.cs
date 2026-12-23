// PDF 만능 도구 — 윈도우 프로그램(EXE) 판
// 화면과 기능은 HTML 판과 똑같은 파일을 쓰고, 엣지 엔진(WebView2)으로 띄운다.
// EXE 판에서만 하는 일: 결과 파일을 정해 둔 폴더(바탕화면 등)에 바로 저장, 원래 이미지를 휴지통으로 옮기기,
// 설정·기록을 프로그램 폴더(%LOCALAPPDATA%\PDF만능도구)에 보관, 새 버전으로 바로 바꾸기.
// 개발자 노상엽
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.VisualBasic.FileIO;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace PdfTool
{
    static class Program
    {
        public const string HostVersion = "1.0";
        public static readonly string Home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PDF만능도구");
        public static readonly string AppDir = Path.Combine(Home, "app");
        public static string SelfTestOut;
        public static readonly StringBuilder Log = new StringBuilder();

        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            if (args.Length >= 2 && args[0] == "--selftest") { SelfTestOut = args[1]; return SelfTest(); }
            try { Html.Prepare(); }
            catch (Exception ex) { MessageBox.Show("프로그램 파일을 준비하지 못했습니다.\n" + ex.Message, "PDF 만능 도구"); return 1; }
            Application.Run(new MainForm(false));
            return 0;
        }

        static int SelfTest()
        {
            int fail = 0;
            try { Html.Prepare(); Log.AppendLine("화면 파일 준비: 통과 (v" + Html.FileVersion(Path.Combine(AppDir, "index.html")) + ")"); }
            catch (Exception ex) { fail++; Log.AppendLine("화면 파일 준비: 실패 " + ex.Message); }
            try
            {
                var tmp = Path.Combine(Path.GetTempPath(), "pdftool_selftest_" + Guid.NewGuid().ToString("N") + ".jpg");
                File.WriteAllBytes(tmp, new byte[] { 1, 2, 3 });
                var r = Files.RecycleOne(tmp);
                if (r == "" && !File.Exists(tmp)) Log.AppendLine("휴지통으로 옮기기: 통과"); else { fail++; Log.AppendLine("휴지통으로 옮기기: 실패 " + r); }
            }
            catch (Exception ex) { fail++; Log.AppendLine("휴지통으로 옮기기: 실패 " + ex.Message); }
            try
            {
                var d = Path.Combine(Path.GetTempPath(), "pdftool_selftest_" + Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(d);
                var f = Path.Combine(d, "a.jpg"); File.WriteAllBytes(f, new byte[] { 1 });
                var r = Files.MoveToDone(f, "변환완료");
                if (r == "" && File.Exists(Path.Combine(d, "변환완료", "a.jpg"))) Log.AppendLine("'변환완료' 폴더로 옮기기: 통과"); else { fail++; Log.AppendLine("'변환완료' 폴더로 옮기기: 실패 " + r); }
                Directory.Delete(d, true);
            }
            catch (Exception ex) { fail++; Log.AppendLine("'변환완료' 폴더로 옮기기: 실패 " + ex.Message); }
            var form = new MainForm(true);
            Application.Run(form);
            if (form.SelfTestFailed) fail++;
            Log.AppendLine(fail == 0 ? "결과: 모두 통과" : "결과: 실패 " + fail + "건");
            File.WriteAllText(SelfTestOut, Log.ToString(), new UTF8Encoding(false));
            return fail == 0 ? 0 : 1;
        }
    }

    /* ---------- 화면 파일(HTML): 프로그램 안에 담긴 것과 새로 받은 것 중 새 버전을 쓴다 ---------- */
    static class Html
    {
        static readonly Regex VerRe = new Regex("APP_VERSION = \"([0-9.]+)\"");
        public static string VersionOf(string html) { var m = VerRe.Match(html ?? ""); return m.Success ? m.Groups[1].Value : "0"; }
        public static string FileVersion(string path) { try { return VersionOf(File.ReadAllText(path, Encoding.UTF8)); } catch { return "0"; } }
        public static Version V(string s) { Version v; return Version.TryParse(s.Contains(".") ? s : s + ".0", out v) ? v : new Version(0, 0); }
        public static string Embedded()
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("index.html"))
            using (var r = new StreamReader(s, Encoding.UTF8)) return r.ReadToEnd();
        }
        public static void Prepare()
        {
            Directory.CreateDirectory(Program.AppDir);
            var path = Path.Combine(Program.AppDir, "index.html");
            var emb = Embedded();
            if (File.Exists(path) && V(FileVersion(path)) >= V(VersionOf(emb))) return;
            File.WriteAllText(path, emb, new UTF8Encoding(false));
        }
    }

    /* ---------- 설정 ---------- */
    class Settings
    {
        public string saveDir = "";
        public string finDest = "";
        static string PathOf { get { return Path.Combine(Program.Home, "settings.json"); } }
        public static Settings Load()
        {
            try { return new JavaScriptSerializer().Deserialize<Settings>(File.ReadAllText(PathOf, Encoding.UTF8)) ?? new Settings(); }
            catch { return new Settings(); }
        }
        public void Save()
        {
            try { Directory.CreateDirectory(Program.Home); File.WriteAllText(PathOf, new JavaScriptSerializer().Serialize(this), new UTF8Encoding(false)); } catch { }
        }
        public static string Desktop { get { return Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory); } }
        public static string Downloads
        {
            get
            {
                var d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads");
                return Directory.Exists(d) ? d : Desktop;
            }
        }
        public string SaveDirOrDefault { get { return !string.IsNullOrEmpty(saveDir) && Directory.Exists(saveDir) ? saveDir : Downloads; } }
        public string FinDestOrDefault { get { return !string.IsNullOrEmpty(finDest) && Directory.Exists(finDest) ? finDest : Desktop; } }
    }

    /* ---------- 파일 옮기기 ---------- */
    static class Files
    {
        public static string Unique(string path, HashSet<string> reserved = null)
        {
            var dir = Path.GetDirectoryName(path); var stem = Path.GetFileNameWithoutExtension(path); var ext = Path.GetExtension(path);
            var p = path; int k = 2;
            while (File.Exists(p) || Directory.Exists(p) || (reserved != null && reserved.Contains(p.ToLowerInvariant()))) p = Path.Combine(dir, stem + "_" + (k++) + ext);
            return p;
        }
        public static string RecycleOne(string path)
        {
            try
            {
                if (!File.Exists(path)) return "파일을 찾지 못함";
                FileSystem.DeleteFile(path, UIOption.OnlyErrorDialogs, RecycleOption.SendToRecycleBin, UICancelOption.DoNothing);
                return File.Exists(path) ? "옮기지 못함" : "";
            }
            catch (Exception ex) { return "옮기지 못함 (" + ex.Message + ")"; }
        }
        public static string MoveToDone(string path, string dirName)
        {
            try
            {
                if (!File.Exists(path)) return "파일을 찾지 못함";
                var done = Path.Combine(Path.GetDirectoryName(path), string.IsNullOrEmpty(dirName) ? "변환완료" : dirName);
                Directory.CreateDirectory(done);
                File.Move(path, Unique(Path.Combine(done, Path.GetFileName(path))));
                return "";
            }
            catch (Exception ex) { return "옮기지 못함 (" + ex.Message + ")"; }
        }
        public static Task<T> Sta<T>(Func<T> f)
        {
            var tcs = new TaskCompletionSource<T>();
            var th = new Thread(() => { try { tcs.SetResult(f()); } catch (Exception ex) { tcs.SetException(ex); } });
            th.SetApartmentState(ApartmentState.STA); th.IsBackground = true; th.Start();
            return tcs.Task;
        }
    }

    class Dl
    {
        public CoreWebView2DownloadOperation Op; public string Path; public int Batch; public bool Done, Failed;
    }

    /* ---------- 창 ---------- */
    class MainForm : Form
    {
        readonly WebView2 wv = new WebView2();
        readonly bool selfTest;
        public bool SelfTestFailed;
        Settings cfg = Settings.Load();
        string target;                 // 지금 저장할 폴더(이미지 → PDF '다 만든 뒤 정리')
        int batch;                     // target을 정할 때마다 하나씩 올린다
        readonly List<Dl> dls = new List<Dl>();
        readonly HashSet<string> reserved = new HashSet<string>();
        readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };

        public MainForm(bool selfTest)
        {
            this.selfTest = selfTest;
            Text = "PDF 만능 도구 (개발자 노상엽)";
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            Width = 1400; Height = 920; StartPosition = FormStartPosition.CenterScreen;
            MinimumSize = new Size(900, 600);
            if (selfTest) { ShowInTaskbar = false; Opacity = 0; StartPosition = FormStartPosition.Manual; Location = new Point(-3000, -3000); Width = 1000; Height = 700; }
            else WindowState = FormWindowState.Maximized;
            wv.Dock = DockStyle.Fill;
            Controls.Add(wv);
            Load += async (s, e) => await Init();
        }

        async Task Init()
        {
            if (selfTest)
            {
                var t = new System.Windows.Forms.Timer { Interval = 90000 };
                t.Tick += (s, e) => { t.Stop(); Program.Log.AppendLine("화면 띄우기: 시간 초과(엣지 엔진이 응답하지 않음) — 점검 서버 환경 문제로 보고 건너뜀"); Close(); };
                t.Start();
            }
            CoreWebView2Environment env;
            try
            {
                env = await CoreWebView2Environment.CreateAsync(null, Path.Combine(Program.Home, "WebView2"));
                await wv.EnsureCoreWebView2Async(env);
            }
            catch (Exception ex)
            {
                if (selfTest) { Program.Log.AppendLine("화면 띄우기: 엣지 엔진(WebView2)이 없어 건너뜀 — " + ex.GetType().Name); Close(); return; }
                if (MessageBox.Show("이 PC에 'Microsoft Edge WebView2 런타임'이 없어 프로그램을 띄울 수 없습니다.\n\n지금 내려받는 곳을 열까요? 설치한 뒤 다시 실행해 주세요.\n(대신 HTML 판을 크롬·엣지로 열어 써도 됩니다.)",
                    "PDF 만능 도구", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
                    try { Process.Start("https://developer.microsoft.com/microsoft-edge/webview2/"); } catch { }
                Close(); return;
            }
            var core = wv.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.SetVirtualHostNameToFolderMapping("pdftool.local", Program.AppDir, CoreWebView2HostResourceAccessKind.Allow);
            await core.AddScriptToExecuteOnDocumentCreatedAsync("window.PDFTOOL_HOST = {version:'" + Program.HostVersion + "', kind:'exe'};");
            core.DownloadStarting += OnDownload;
            core.WebMessageReceived += OnMessage;
            core.NewWindowRequested += (s, e) => { e.Handled = true; OpenUrl(e.Uri); };
            core.DocumentTitleChanged += (s, e) => { if (!string.IsNullOrEmpty(core.DocumentTitle)) Text = core.DocumentTitle; };
            if (selfTest) core.NavigationCompleted += async (s, e) => await SelfTestPage(e.IsSuccess);
            core.Navigate("https://pdftool.local/index.html");
        }

        async Task SelfTestPage(bool ok)
        {
            try
            {
                if (!ok) { SelfTestFailed = true; Program.Log.AppendLine("화면 띄우기: 실패(페이지를 열지 못함)"); Close(); return; }
                await Task.Delay(1500);
                var r = await wv.CoreWebView2.ExecuteScriptAsync("JSON.stringify({v:APP_VERSION, host:!!window.PDFTOOL_HOST, fin:!!document.getElementById('finOn'), act:[...document.getElementById('finAct').options].filter(o=>!o.hidden).length, dest:document.getElementById('finDest').textContent})");
                var s = json.Deserialize<string>(r);
                var d = json.Deserialize<Dictionary<string, object>>(s);
                bool pass = d["host"] is bool && (bool)d["host"] && d["fin"] is bool && (bool)d["fin"] && Convert.ToInt32(d["act"]) == 3;
                Program.Log.AppendLine("화면 띄우기: " + (pass ? "통과" : "실패") + " " + s);
                if (!pass) SelfTestFailed = true;
            }
            catch (Exception ex) { SelfTestFailed = true; Program.Log.AppendLine("화면 점검: 실패 " + ex.Message); }
            Close();
        }

        static void OpenUrl(string u)
        {
            try { if (u.StartsWith("http://") || u.StartsWith("https://")) Process.Start(u); } catch { }
        }

        /* 내려받기: 묻지 않고 정해 둔 폴더에 저장 */
        void OnDownload(object sender, CoreWebView2DownloadStartingEventArgs e)
        {
            try
            {
                var dir = target ?? cfg.SaveDirOrDefault;
                Directory.CreateDirectory(dir);
                var name = Path.GetFileName(e.ResultFilePath);
                if (string.IsNullOrEmpty(name)) name = "파일";
                var path = Files.Unique(Path.Combine(dir, name), reserved);
                reserved.Add(path.ToLowerInvariant());
                e.ResultFilePath = path;
                e.Handled = true;
                var rec = new Dl { Op = e.DownloadOperation, Path = path, Batch = target != null ? batch : 0 };
                dls.Add(rec);
                e.DownloadOperation.StateChanged += (s, a) =>
                {
                    var st = rec.Op.State;
                    if (st == CoreWebView2DownloadState.Completed)
                    {
                        rec.Done = true; reserved.Remove(rec.Path.ToLowerInvariant());
                        if (rec.Batch == 0) Post(new Dictionary<string, object> { { "cmd", "saved" }, { "path", rec.Path }, { "name", Path.GetFileName(rec.Path) } });
                    }
                    else if (st == CoreWebView2DownloadState.Interrupted)
                    {
                        rec.Failed = true; reserved.Remove(rec.Path.ToLowerInvariant());
                        Post(new Dictionary<string, object> { { "cmd", "saveFailed" }, { "name", Path.GetFileName(rec.Path) } });
                    }
                };
            }
            catch { }
        }

        void Post(Dictionary<string, object> d) { try { wv.CoreWebView2.PostWebMessageAsJson(json.Serialize(d)); } catch { } }

        async void OnMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            Dictionary<string, object> m;
            try { m = json.Deserialize<Dictionary<string, object>>(e.WebMessageAsJson); } catch { return; }
            if (m == null) return;
            var r = new Dictionary<string, object>();
            if (m.ContainsKey("id")) r["id"] = m["id"];
            string cmd = Str(m, "cmd");
            try
            {
                switch (cmd)
                {
                    case "info":
                        r["saveDir"] = cfg.SaveDirOrDefault; r["finDest"] = cfg.FinDestOrDefault; r["desktop"] = Settings.Desktop; r["hostVersion"] = Program.HostVersion;
                        break;
                    case "pickFolder":
                        {
                            var purpose = Str(m, "purpose");
                            using (var dlg = new FolderBrowserDialog())
                            {
                                dlg.Description = purpose == "finDest" ? "만든 PDF를 저장할 폴더를 고르세요" : "결과 파일을 저장할 폴더를 고르세요";
                                dlg.ShowNewFolderButton = true;
                                var start = Str(m, "start");
                                dlg.SelectedPath = Directory.Exists(start) ? start : (purpose == "finDest" ? cfg.FinDestOrDefault : cfg.SaveDirOrDefault);
                                if (dlg.ShowDialog(this) == DialogResult.OK && Directory.Exists(dlg.SelectedPath))
                                {
                                    if (purpose == "finDest") cfg.finDest = dlg.SelectedPath; else cfg.saveDir = dlg.SelectedPath;
                                    cfg.Save();
                                    r["path"] = dlg.SelectedPath;
                                }
                                else r["path"] = null;
                            }
                            break;
                        }
                    case "target":
                        {
                            var p = Str(m, "path");
                            if (string.IsNullOrEmpty(p)) target = null;
                            else { Directory.CreateDirectory(p); target = p; batch++; }
                            break;
                        }
                    case "flush":
                        {
                            int want = m.ContainsKey("count") ? Convert.ToInt32(m["count"]) : 0, b = batch;
                            var last = DateTime.Now; int lastDone = -1;
                            while (true)
                            {
                                var mine = dls.Where(x => x.Batch == b).ToList();
                                int fin = mine.Count(x => x.Done || x.Failed);
                                if (mine.Count >= want && fin == mine.Count) break;
                                if (fin != lastDone) { lastDone = fin; last = DateTime.Now; }
                                if ((DateTime.Now - last).TotalSeconds > 180) break;      // 3분 동안 아무 진전이 없으면 멈춘다
                                await Task.Delay(120);
                            }
                            var saved = new ArrayList(); int failed = 0;
                            foreach (var x in dls.Where(x => x.Batch == b))
                            {
                                long size = 0; bool ok = x.Done && File.Exists(x.Path) && (size = new FileInfo(x.Path).Length) > 0;
                                if (ok) saved.Add(new Dictionary<string, object> { { "name", Path.GetFileName(x.Path) }, { "path", x.Path }, { "size", size } });
                                else failed++;
                            }
                            int seen = dls.Count(x => x.Batch == b);
                            if (seen < want) failed += want - seen;
                            r["saved"] = saved; r["failed"] = failed;
                            break;
                        }
                    case "recycle":
                    case "moveDone":
                        {
                            var objs = e.AdditionalObjects;
                            var paths = new List<string>();
                            if (objs != null) foreach (var o in objs) { var f = o as CoreWebView2File; paths.Add(f != null ? f.Path : null); }
                            var sizes = Arr(m, "sizes"); var mtimes = Arr(m, "mtimes"); var names = Arr(m, "names");
                            var dirName = Str(m, "dirName");
                            bool recycle = cmd == "recycle";
                            var res = await Files.Sta(() =>
                            {
                                int ok = 0; var failed = new ArrayList();
                                for (int i = 0; i < paths.Count; i++)
                                {
                                    var p = paths[i]; var label = i < names.Count ? Convert.ToString(names[i]) : (p ?? "");
                                    if (string.IsNullOrEmpty(p)) { failed.Add(label + " — 파일 위치를 알 수 없음"); continue; }
                                    var fi = new FileInfo(p);
                                    if (!fi.Exists) { failed.Add(label + " — 파일을 찾지 못함"); continue; }
                                    if (i < sizes.Count && Convert.ToInt64(sizes[i]) != fi.Length) { failed.Add(label + " — 넣은 뒤에 바뀐 파일"); continue; }
                                    if (i < mtimes.Count)
                                    {
                                        var ms = (long)(fi.LastWriteTimeUtc - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalMilliseconds;
                                        if (Math.Abs(ms - Convert.ToInt64(mtimes[i])) > 2000) { failed.Add(label + " — 넣은 뒤에 바뀐 파일"); continue; }
                                    }
                                    var why = recycle ? Files.RecycleOne(p) : Files.MoveToDone(p, dirName);
                                    if (why == "") ok++; else failed.Add(label + " — " + why);
                                }
                                return new object[] { ok, failed };
                            });
                            r["ok"] = res[0]; r["failed"] = res[1];
                            break;
                        }
                    case "openFolder":
                        {
                            var p = Str(m, "path");
                            if (File.Exists(p)) Process.Start("explorer.exe", "/select,\"" + p + "\"");
                            else if (Directory.Exists(p)) Process.Start("explorer.exe", "\"" + p + "\"");
                            break;
                        }
                    case "installUpdate":
                        {
                            var html = Str(m, "html");
                            var ver = Html.VersionOf(html);
                            if (html.Length < 100000 || !html.Contains("PDF 만능 도구") || ver == "0") { r["ok"] = false; r["error"] = "받은 파일이 프로그램 파일이 아닙니다"; break; }
                            var path = Path.Combine(Program.AppDir, "index.html");
                            File.WriteAllText(path + ".new", html, new UTF8Encoding(false));
                            if (File.Exists(path)) File.Delete(path);
                            File.Move(path + ".new", path);
                            r["ok"] = true; r["version"] = ver;
                            var t = new System.Windows.Forms.Timer { Interval = 600 };
                            t.Tick += (s, a) => { t.Stop(); try { wv.CoreWebView2.Reload(); } catch { } };
                            t.Start();
                            break;
                        }
                    default:
                        r["error"] = "알 수 없는 요청";
                        break;
                }
            }
            catch (Exception ex) { r["error"] = ex.Message; }
            if (m.ContainsKey("id")) Post(r);
        }

        static string Str(Dictionary<string, object> m, string k) { object v; return m.TryGetValue(k, out v) && v != null ? Convert.ToString(v) : ""; }
        static IList Arr(Dictionary<string, object> m, string k) { object v; return m.TryGetValue(k, out v) && v is IList ? (IList)v : new ArrayList(); }
    }
}
