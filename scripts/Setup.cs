using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;

class Setup {
    static void Extract(string folder) {
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"))
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) {
            zip.ExtractToDirectory(folder);
        }
        foreach (string name in new[] {"setup.ps1","app.py","breeze_voice/preferences.py",
            "breeze_voice/learning.py","scripts/download_model.py","start_background.vbs"})
            if (!File.Exists(Path.Combine(folder,name))) throw new Exception(name);
    }

    [STAThread]
    static int Main(string[] args) {
        bool check = args.Length == 1 && args[0] == "--verify";
        try {
            if (check) {
                string temp = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString());
                try { Extract(temp); }
                finally { if (Directory.Exists(temp)) Directory.Delete(temp,true); }
                return 0;
            }
            Application.EnableVisualStyles();
            string title = "Breeze Voice Input";
            if (MessageBox.Show("請先安裝 Python 3.11 x64（含 Tcl/Tk）。\n安裝時會連網下載 Python 套件和模型，模型約 5.42 GB。\n請選擇上層資料夾，安裝程式會建立 BreezeVoiceInput 子資料夾。\n繼續安裝？",
                title,MessageBoxButtons.OKCancel) != DialogResult.OK) return 0;
            var picker = new FolderBrowserDialog();
            picker.Description = "選擇安裝位置（請選擇可寫入的本機資料夾）";
            picker.SelectedPath = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (picker.ShowDialog() != DialogResult.OK) return 0;
            string folder = Path.Combine(picker.SelectedPath,"BreezeVoiceInput");
            if (Directory.Exists(folder)) throw new Exception("資料夾已存在，請選擇其他位置。\n" + folder);
            Extract(folder);
            var proc = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile -ExecutionPolicy Bypass -File \"" + Path.Combine(folder,"setup.ps1") + "\"");
            proc.WorkingDirectory = folder;
            proc.UseShellExecute = false;
            using (var child = Process.Start(proc)) {
                child.WaitForExit();
                if (child.ExitCode != 0) throw new Exception("安裝未完成，請確認 Python 與網路，並從下列資料夾重跑 setup.ps1\n" + folder);
            }
            MessageBox.Show("安裝完成。請雙擊 start_background.vbs 啟動，再從系統匣開啟設定中心。",title);
            Process.Start("explorer.exe", "\"" + folder + "\"");
            return 0;
        } catch (Exception e) {
            if (!check) MessageBox.Show(e.Message,"Breeze 安裝失敗");
            return 1;
        }
    }
}
