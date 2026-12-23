---
name: tm-dashboard
description: Open, check or stop the TestMation dashboard - a local web page to manage exam projects, settings, previews, Testywhere pages, themes and AI prompts in the browser. Use for /tm-dashboard, "mở dashboard TestMation", "bật giao diện quản lý đề", "tắt dashboard", "open the TestMation dashboard", "tạo shortcut dashboard ngoài desktop", "create desktop shortcut".
argument-hint: '<optional: status | stop | shortcut>'
---

# tm-dashboard: open and manage the TestMation local web dashboard

This skill starts, checks, or stops the TestMation local web dashboard in the user's
browser. It works in any folder, inside or outside an exam folder, and needs no exam
template.

Talk to the user in the language they write in.

## 1. Find the plugin and check that it is set up

1. The plugin folder is the folder two levels above this skill's own folder; it contains
   `tm.py`. Below, `<plugin folder>` means its full path, written with forward slashes `/`
   and kept inside double quotes.
2. Always run this first, before any other command:

   ```
   python "<plugin folder>/tm.py" config get language
   ```

3. Read the result:
   - Exit code 0: the plugin is ready. Continue with section 2 or 3.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

## 2. Start and open the dashboard

1. Run:

   ```
   python "<plugin folder>/tm.py" dashboard --detach
   ```

   - The command starts (or reuses) the background server, opens the default browser, and
     prints the access URL.
   - Pass `--no-open` if you only need to start or reuse the server without launching the
     browser automatically.
   - The launch URL carries a private per-session token (`http://127.0.0.1:<port>/?token=<token>`);
     opening it exchanges the token for an `HttpOnly` cookie and strips it from the address bar.
     **Never paste the token-bearing launch URL into chat.**

2. Report only that the dashboard opened (or show the plain `http://127.0.0.1:<port>/`
   address without `?token=...`), and briefly mention what the user can do on the
   dashboard (manage exam projects, open existing projects located in other folders, run
   Sync/Build/Check/Convert/Preview/Testywhere, delete a project to the Windows Recycle
   Bin, edit settings, manage templates and Word reference files, customize Testywhere
   themes in Theme Studio, run AI prompts, and check system health).

## 3. Check status or stop the dashboard

- To check whether the dashboard is running (never paste the `?token=...` query into chat):

  ```
  python "<plugin folder>/tm.py" dashboard --status
  ```

- To stop the running background dashboard:

  ```
  python "<plugin folder>/tm.py" dashboard --stop
  ```

## 4. Create or remove a Desktop shortcut

When the user asks to create a Desktop shortcut for the TestMation dashboard ("tạo shortcut dashboard trên desktop", "đưa dashboard ra màn hình chính", `/tm-dashboard shortcut`):

```
python "<plugin folder>/tm.py" dashboard --shortcut
```

- Ensures `dashboard/TestMationDashboard.exe` is built (falling back to `pythonw` if needed) and creates `TestMation Dashboard.lnk` on the user's real Windows Desktop (including OneDrive-redirected Desktop).
- Report the exact shortcut path printed by the command.
- To remove the Desktop shortcut:

```
python "<plugin folder>/tm.py" dashboard --remove-shortcut
```

## 5. Delete an exam project

When the user asks to delete (xóa) an exam project, confirm the project name with them first,
then move its whole folder to the Windows Recycle Bin (never delete files yourself):

```
python "<plugin folder>/tm.py" delete "<project name>"
```

A bare name means a project in the projects folder; `.\name` or a full path means that
folder. Exit code `1` means nothing was deleted (not a project, a link, the projects folder,
or a drive whose Recycle Bin cannot take it): show the message to the user.

## Rules

- Never expose, proxy, or tunnel the dashboard outside `127.0.0.1`. It is strictly a
  loopback-only local tool authenticated with a per-session token.
- Never paste the token-bearing launch URL (`/?token=...`) into chat replies or logs.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/` or the plugin
  folder. Ask the user to allow the command to run outside the sandbox, then run it
  again. Never work around the block.
- Never edit `tm_settings.json` or a template's `settings.json` directly; all setting
  changes go through `config set` or the dashboard's Settings tab.
