// TestMation Dashboard launcher: a small Windows program that starts the dashboard of the
// plugin it sits in and opens it in the default browser, without a console window.
//
// It lives in <plugin>/dashboard/TestMationDashboard.exe and runs
//     python "<plugin>/tm.py" dashboard --detach
// which starts (or reuses) the background server and opens the browser. If Python or the plugin
// environment is not set up yet, it offers to run setup/bootstrap-env.ps1 -InstallPackages.
//
// Build with build.ps1 -NoSign (or core/launcher.py) using C# 5 (.NET Framework 4 csc.exe).

using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("TestMation Dashboard")]
[assembly: AssemblyDescription("Opens the TestMation dashboard in the browser")]
[assembly: AssemblyCompany("TestMation")]
[assembly: AssemblyProduct("TestMation")]
[assembly: AssemblyCopyright("GNU AGPLv3")]
[assembly: AssemblyVersion("0.12.23.0")]
[assembly: AssemblyFileVersion("0.12.23.0")]

internal static class TestMationDashboard
{
    private const string Title = "TestMation Dashboard";
    private const int SetupNeeded = 3;  // tm.py's exit code when tm-setup has not finished
    private const int TimeoutMs = 180000;

    [STAThread]
    private static int Main()
    {
        string plugin = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, ".."));
        string launcher = Path.Combine(plugin, "tm.py");
        if (!File.Exists(launcher))
        {
            return Fail(
                "Không tìm thấy tm.py của plugin TestMation. Hãy để file này trong thư mục dashboard/ của plugin.\n" +
                "TestMation's tm.py was not found. Keep this file in the plugin's dashboard/ folder.\n\n" + launcher);
        }

        string python = FindPython();
        bool bootstrapped = false;
        if (python == null)
        {
            if (!OfferBootstrap(plugin,
                "Không tìm thấy Python. Bạn có muốn tự động tải uv + Python 3.13 và cài môi trường TestMation vào ~/.testmation/ ngay bây giờ không?\n\n" +
                "Python was not found. Download uv + Python 3.13 and set up TestMation in ~/.testmation/ automatically now?"))
            {
                return 0;
            }
            bootstrapped = true;
            python = FindPython();
            if (python == null)
            {
                return Fail(
                    "Cài đặt hoàn tất nhưng vẫn chưa tìm thấy Python. Hãy chạy skill tm-setup trong Claude Code hoặc Antigravity.\n" +
                    "Setup finished, but Python was still not found. Run the tm-setup skill in Claude Code or Antigravity.");
            }
        }

        int code;
        string output;
        if (!RunDashboard(python, plugin, launcher, out code, out output))
        {
            return 1;
        }

        if (code == SetupNeeded && !bootstrapped)
        {
            if (!OfferBootstrap(plugin,
                "TestMation chưa cài xong môi trường cho phiên bản này. Bạn có muốn tự động cài đặt ngay bây giờ không?\n\n" +
                "TestMation is not set up for this plugin version yet. Install the environment automatically now?"))
            {
                return 0;
            }
            python = FindPython() ?? python;
            if (!RunDashboard(python, plugin, launcher, out code, out output))
            {
                return 1;
            }
        }

        if (code == SetupNeeded)
        {
            return Fail(
                "TestMation chưa được cài đặt xong. Hãy chạy skill tm-setup trong Claude Code hoặc Antigravity.\n" +
                "TestMation is not set up yet. Run the tm-setup skill in Claude Code or Antigravity.\n\n" + output);
        }
        if (code != 0)
        {
            return Fail("Không mở được dashboard.\nThe dashboard could not be opened.\n\n" + output);
        }
        return 0;
    }

    private static bool RunDashboard(string python, string plugin, string launcher, out int exitCode, out string text)
    {
        exitCode = 1;
        text = "";
        var start = new ProcessStartInfo(python, Quote(launcher) + " dashboard --detach")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            WorkingDirectory = plugin,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        start.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";

        var output = new StringBuilder();
        try
        {
            using (Process process = Process.Start(start))
            {
                // Read both streams as they come, so a full pipe never blocks the child.
                process.OutputDataReceived += (sender, e) => { if (e.Data != null) lock (output) output.AppendLine(e.Data); };
                process.ErrorDataReceived += (sender, e) => { if (e.Data != null) lock (output) output.AppendLine(e.Data); };
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                if (!process.WaitForExit(TimeoutMs))
                {
                    Fail("Dashboard khởi động quá lâu.\nThe dashboard took too long to start.\n\n" + output);
                    return false;
                }
                process.WaitForExit();  // flush the asynchronous readers
                exitCode = process.ExitCode;
                text = output.ToString();
                return true;
            }
        }
        catch (System.ComponentModel.Win32Exception error)
        {
            Fail("Không chạy được Python.\nPython could not be started.\n\n" + python + "\n" + error.Message);
            return false;
        }
    }

    private static bool OfferBootstrap(string plugin, string prompt)
    {
        string script = Path.Combine(plugin, "setup", "bootstrap-env.ps1");
        if (!File.Exists(script))
        {
            Fail(prompt + "\n\n(Missing setup\\bootstrap-env.ps1; run skill tm-setup instead.)");
            return false;
        }
        DialogResult ans = MessageBox.Show(prompt, Title, MessageBoxButtons.YesNo, MessageBoxIcon.Question);
        if (ans != DialogResult.Yes)
        {
            return false;
        }

        string sysDir = Environment.GetFolderPath(Environment.SpecialFolder.System);
        string psExe = Path.Combine(sysDir, "WindowsPowerShell", "v1.0", "powershell.exe");
        if (!File.Exists(psExe)) psExe = "powershell.exe";

        var start = new ProcessStartInfo(
            psExe,
            "-NoProfile -ExecutionPolicy Bypass -File " + Quote(script) + " -InstallPackages")
        {
            UseShellExecute = false,
            CreateNoWindow = false,
            WorkingDirectory = plugin,
        };
        try
        {
            using (Process process = Process.Start(start))
            {
                process.WaitForExit();
                if (process.ExitCode != 0)
                {
                    Fail(
                        "Cài đặt tự động chưa thành công (mã thoát " + process.ExitCode + "). Hãy mở Claude Code hoặc Antigravity và chạy skill tm-setup.\n" +
                        "Automatic setup failed (exit code " + process.ExitCode + "). Open Claude Code or Antigravity and run the tm-setup skill.");
                    return false;
                }
                return true;
            }
        }
        catch (Exception error)
        {
            Fail("Không chạy được PowerShell.\nCould not start PowerShell.\n\n" + error.Message);
            return false;
        }
    }

    // The same order the skills use: `python` on PATH first, then the Python that tm-setup
    // installs into <data folder>/bin when the machine has none.
    private static string FindPython()
    {
        string path = Environment.GetEnvironmentVariable("PATH") ?? "";
        foreach (string folder in path.Split(Path.PathSeparator))
        {
            string dir = folder.Trim().Trim('"');
            // The WindowsApps "python.exe" only opens the Microsoft Store.
            if (dir.Length == 0 || dir.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0) continue;
            try
            {
                string candidate = Path.Combine(dir, "python.exe");
                if (File.Exists(candidate)) return candidate;
            }
            catch (ArgumentException)
            {
                // A PATH entry with characters that are not valid in a path: skip it.
            }
        }

        string home = Environment.GetEnvironmentVariable("TESTMATION_HOME");
        if (string.IsNullOrEmpty(home))
        {
            home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".testmation");
        }
        string installed = Path.Combine(home, "bin", "python.exe");
        return File.Exists(installed) ? installed : null;
    }

    private static string Quote(string value)
    {
        return "\"" + value + "\"";
    }

    private static int Fail(string text)
    {
        MessageBox.Show(text.Trim(), Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }
}
