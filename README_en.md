<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="img/TestMation-Cover-Dark.png">
    <source media="(prefers-color-scheme: light)" srcset="img/TestMation-Cover-Light.png">
    <img src="img/TestMation-Cover-Light.png" alt="TestMation" width="300">
  </picture>
</p>

<h1 align="center">TestMation</h1>
<p align="center">
  <strong>From a photo, PDF or old Word file to a ready-to-use online exam, in 3 steps</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL_v3-blue?style=for-the-badge&logo=gnu&logoColor=white" alt="License: GNU AGPLv3"></a>
  <img src="https://img.shields.io/badge/Plugin-v.0.12.23-informational?style=for-the-badge" alt="Plugin: v.0.12.23">
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude_Code-supported-D97757?style=for-the-badge&logo=claude&logoColor=white" alt="Agent: Claude Code"></a>
  <a href="https://antigravity.google"><img src="https://img.shields.io/badge/Antigravity-supported-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Agent: Antigravity"></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python: 3.13"></a>
  <a href="https://docs.astral.sh/uv/"><img src="https://img.shields.io/badge/uv-0.13.10-DE5FE9?style=for-the-badge&logo=uv&logoColor=white" alt="uv: 0.13.10"></a>
</p>
<p align="center">
  <a href="https://azota.vn"><img src="https://img.shields.io/badge/Platform-Azota-0066FF?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDRoOGEzIDMgMCAwIDEgMyAzdjE0YTIuNSAyLjUgMCAwIDAtMi41LTIuNUgxek0yMyA0aC04YTMgMyAwIDAgMC0zIDN2MTRhMi41IDIuNSAwIDAgMSAyLjUtMi41SDIzeiIvPjwvc3ZnPg%3D%3D&logoColor=white" alt="Platform: Azota"></a>
  <a href="https://olm.vn"><img src="https://img.shields.io/badge/Platform-OLM-00A859?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDRoOGEzIDMgMCAwIDEgMyAzdjE0YTIuNSAyLjUgMCAwIDAtMi41LTIuNUgxek0yMyA0aC04YTMgMyAwIDAgMC0zIDN2MTRhMi41IDIuNSAwIDAgMSAyLjUtMi41SDIzeiIvPjwvc3ZnPg%3D%3D&logoColor=white" alt="Platform: OLM"></a>
</p>

<p align="center">
  <a href="README.md"><b>Tiếng Việt</b></a> &nbsp;|&nbsp; <a href="README_en.md"><b>English</b></a>
</p>

<p align="center">
  <a href="#3-way-a-use-a-web-ai-cloud-template"><b>Cloud Template</b></a> &nbsp;|&nbsp; <a href="#4-way-b-plugin-for-ai-coding-agents-pluginstestmation"><b>Agent Template (Plugin)</b></a>
</p>

---

## 1. What is TestMation?

**Build online exams faster, with less hassle.** Putting one exam on an online exam platform can eat up a whole afternoon: retyping every question from a photo or PDF, cropping each figure, fixing every equation, then marking the answers in the platform's own syntax. With TestMation, AI does that tedious work for you. Just hand over the exam you already have (a photo, a scanned PDF or an old Word file) and get back a Word file (`.docx`) in the right format, ready to upload and assign.

The file you get:

- **Optimized for and 100% compatible** with the supported online exam platforms.
- **Native Word equations:** sharp on screen and still easy to edit.
- **Figures and detailed worked solutions** for every question.

## 2. Ways to use it

There are two ways, and both give the same result. Pick the one that feels right for you:

| | Way A: Web AI | Way B: Plugin for AI coding agents |
|---|---|---|
| Where | Right on the ChatGPT, Claude, Gemini or DeepSeek website | Claude Code or Antigravity on your computer |
| Install | Nothing to install | Install the plugin once and you're set |
| Best for | Teachers who want to start right away | People who make many exams and need drawn figures or offline test pages |
| Guides | [Azota guide](tutorial/HuongDan_Azota.md) · [PDF](tutorial/HuongDan_Azota.pdf)<br>[OLM guide](tutorial/HuongDan_OLM.md) · [PDF](tutorial/HuongDan_OLM.pdf) | [Plugin guide](plugins/testmation/README.md#english) · [Tiếng Việt](plugins/testmation/README.md#tiếng-việt) |

The Azota and OLM guides (in Vietnamese) show every step with screenshots, with red boxes marking exactly where to click. Each one has separate Test and Practice branches.

---

## 3. Way A: Use a web AI (`cloud-template/`)

This way needs nothing installed, just a web browser. You use a prompt file (a ready-made set of instructions that tells the AI what to do). These prompts are kept as they are and are no longer updated alongside the plugin.

<p align="center">
  <img src="img/README/en/TestMation-3-Steps.png" alt="3 steps to an online exam" width="480">
</p>

### Step 1. Get the free templates

<p align="center">
  <img src="img/README/en/TestMation-Step-1-Download.png" alt="Step 1: download the template from GitHub" width="420">
</p>

The template is the prompt file. Pick the one for your platform and exam type:

| Exam type | Azota | OLM |
|---|---|---|
| Regular exam (Vietnamese prompt) | [`AzotaMation.md`](cloud-template/Azota/AzotaMation.md) | [`OLMation.md`](cloud-template/OLM/OLMation.md) |
| Regular exam (English prompt) | [`AzotaMation_EN.md`](cloud-template/Azota/AzotaMation_EN.md) | [`OLMation_EN.md`](cloud-template/OLM/OLMation_EN.md) |
| VNU Hanoi aptitude test (HSA): 150 questions, 4-option multiple choice mixed with fill-in answers | [`AzotaMation_HSA.md`](cloud-template/Azota/AzotaMation_HSA.md) | [`OLMation_HSA.md`](cloud-template/OLM/OLMation_HSA.md) |
| VNU-HCM aptitude test (V-ACT): 120 questions, all 4-option multiple choice | [`AzotaMation_VACT.md`](cloud-template/Azota/AzotaMation_VACT.md) | [`OLMation_VACT.md`](cloud-template/OLM/OLMation_VACT.md) |

The HSA and V-ACT versions also handle grouped questions (several questions sharing one passage or one data table).

How to download: open the [TestMation release page](https://github.com/Vyhettien/TestMation/releases/tag/TestMation), scroll down to **Assets** and click the file name. That page has the four regular-exam files (`AzotaMation.md`, `AzotaMation_EN.md`, `OLMation.md`, `OLMation_EN.md`). For the other specialized files, click the file name in the table, then click the download button (Download raw file). Please don't copy the file's text and paste it into the chat box: long text is easily cut off or loses its formatting.

### Step 2. Let AI rewrite your exam

<p align="center">
  <img src="img/README/en/TestMation-Step-2-AI.png" alt="Step 2: send the template and your exam to an AI, get a Word file" width="420">
</p>

1. Open a new chat with the AI you usually use. Click **+** to attach the prompt file you just downloaded, and add a short message such as "Load this template for me". Wait for the AI to say it is ready.
2. Attach the source exam (a photo, PDF or Word file all work), then type these commands one at a time:
   - `P1`: the AI reads the exam, counts the questions and notes where the figures are.
   - `P2`: the AI arranges the questions, options and answers to fit the platform's template.
   - `P3`: the AI writes the solutions and exports the `.docx` file.

Long exam made the AI stop midway? Type `P1.2`, `P2.2` or `P3.2` and it will pick up where it left off.

> [!TIP]
> Choose an AI that can run Python code (a Code Sandbox: a place where the AI runs code itself), such as ChatGPT or Claude with code execution: Word equations come out best. The prompts also work with Google Docs/Drive. If the AI has neither, it will report an error and stop.

### Step 3. Upload to the platform

<p align="center">
  <img src="img/README/en/TestMation-Step-3-Upload.png" alt="Step 3: import the Word file into the exam platform" width="420">
</p>

Download the `.docx` file and import it into the online exam platform. The platform picks up every question and answer, so you only need to assign it to your class. The [Azota guide](tutorial/HuongDan_Azota.md) and [OLM guide](tutorial/HuongDan_OLM.md) (in Vietnamese) show the import step by step.

---

## 4. Way B: Plugin for AI coding agents (`plugins/testmation/`)

Want the whole job done for you? The plugin turns an AI coding agent (an AI assistant that runs on your computer and opens files and runs commands by itself) into your own exam assistant. Just say which exam you need, and the agent handles the rest.

- **One sentence, one finished exam:** the agent reads the source exam on your computer, rewrites it to the platform's template, builds the Word file, checks it for mistakes, then writes a `report.md` pointing out what you should look over.
- **Crisp figures:** draws geometry and graphs with TikZ, PGFPlots and Matplotlib; it can even make animations.
- **Tests without internet:** builds Testywhere pages so students can take the exam right on a phone or computer, offline.

The plugin currently supports **Claude Code** and **Antigravity** on Windows; other agents and operating systems will be supported in upcoming updates.

<p align="center">
  <img src="img/README/en/TestMation-Plugin-3-Steps.png" alt="3 steps with the plugin" width="480">
</p>

### Step 1. Install the plugin

<p align="center">
  <img src="img/README/en/TestMation-Plugin-Step-1-Install.png" alt="Step 1: type two commands to install the plugin" width="420">
</p>

On Claude Code: type these two lines inside Claude Code.

```text
/plugin marketplace add Vyhettien/TestMation
/plugin install testmation@testmation
```

On Antigravity: open PowerShell and run these two commands.

```powershell
git clone https://github.com/Vyhettien/TestMation
agy plugin install TestMation/plugins/testmation
```

After installing, the first time you open the agent it checks your computer and downloads the resources it needs. It always asks you before installing anything.

### Step 2. Say what you need

<p align="center">
  <img src="img/README/en/TestMation-Plugin-Step-2-Requests.png" alt="Step 2: ask the agent in plain words" width="420">
</p>

No commands to memorize: ask in plain words and the agent picks the right job. A few common requests:

| You say | What the agent does |
|---|---|
| "Download the OLM template" (or "Download the Azota template") | Downloads the platform's official exam template to your computer. Needed only once per computer. |
| "Make an OLM exam from D:/Exams/math.pdf" | Makes a whole exam: a Word file with answers and solutions, plus a `report.md` listing what to look over. |
| "Draw the graph of y = x^2 - 2x with TikZ" | Draws the figure and gives you a `.png` image to put in the exam. |
| "Make an offline test page from this exam" | Builds a Testywhere page: one `.html` file students can take the exam in without internet. |
| "Open the TestMation dashboard" | Opens a web dashboard to manage your exams, settings and themes. |

The first time you make an exam for a platform, if its exam template is not on your computer yet, the agent asks whether to download it.

### Step 3. Upload to the platform

<p align="center">
  <img src="img/README/en/TestMation-Step-3-Upload.png" alt="Step 3: import the Word file into the exam platform" width="420">
</p>

Open the exam's folder (by default inside `Documents/TestMation`) and read `report.md`: the agent lists what it did and what you should check yourself, such as a source exam with missing answers or an unclear figure. To change a question, just ask the agent, for example "fix question 12: the answer is B".

When you're happy with it, import the `.docx` file into your online exam platform. The platform picks up every question and answer, so you only need to assign it to your class.

### Dashboard: point and click

Say "Open the TestMation dashboard" to open a web page on your computer: see your exams, click Sync or Build, make the Testywhere page, run prompts for the agent and pick a theme, without typing commands.

<p align="center">
  <img src="img/README/en/Dashboard-Projects.png" alt="Dashboard: the list of exams" width="400">
  <img src="img/README/en/Dashboard-Project.png" alt="Dashboard: one exam with the Sync, Build and Check buttons" width="400">
</p>

Settings, managing exam templates and all 11 skills (the jobs the plugin can do): see the [plugin guide](plugins/testmation/README.md#english) ([Tiếng Việt](plugins/testmation/README.md#tiếng-việt)).

---

## 5. Project structure

The table below lists only the main folders you need to know. The other folders (such as `img/`) hold project assets.

| Folder | What's inside |
|---|---|
| `cloud-template/` | Prompt files to download and attach in a web AI (Way A) |
| `plugins/testmation/` | Plugin for Claude Code and Antigravity (Way B) |
| `agent-template/` | Official OLM and Azota exam templates; the plugin loads them from here when you need one |
| `testywhere-themes/` | Sample themes for Testywhere offline test pages (including `default/` for reference and customization) |
| `vercel/` | Multi-page static TestMation website ready to deploy on Vercel |
| `tutorial/` | Step-by-step illustrated guides |
| `test-exams/` | Sample exams for trying out the tool: the Ministry of Education's 2025 reference exams (12 subjects, in PDF and Word) |

## 6. License

The project uses two licenses:

- **GNU AGPLv3** ([LICENSE](LICENSE)): covers the whole project, except the Testywhere themes.
- **SIL Open Font License 1.1 (OFL)**: covers the fonts in the Testywhere themes (`plugins/testmation/testywhere/themes/`, `testywhere-themes/`) and the `vercel/` website. Copyright details for each font are in the `OFL.txt` or `README.md` file in every `fonts/` folder.

## 7. Contact

- Email: [xxorleans0@gmail.com](mailto:xxorleans0@gmail.com)
