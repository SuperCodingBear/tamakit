/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
/* TamaKit.exe: the Windows launcher. It opens the TamaKit app from the folder it sits in, using a Python 3 (3.10 or
   newer): python\pythonw.exe next to it if there is one, else the Python launcher (pyw -3), else pythonw on PATH.
   With none of them, it offers to fetch Python's official "embeddable" build (about 11 MB, from python.org) into
   python\ next to it, once: nothing is installed on the computer, and deleting the folder removes it.
   Python's messages go to tamakit-log.txt next to it; if the app stops with an error, the end of that log is shown.
   Build: x86_64-w64-mingw32-gcc -O2 -mwindows -o TamaKit.exe launcher.c tamakit.res -lurlmon (tools/win/build_windows.py) */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <urlmon.h>

static wchar_t dir[MAX_PATH], logpath[MAX_PATH];

static int run(const wchar_t *cmdline, DWORD *code) {
  SECURITY_ATTRIBUTES sa = { sizeof sa, NULL, TRUE };
  HANDLE log = CreateFileW(logpath, GENERIC_WRITE, FILE_SHARE_READ, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
  STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi;
  si.dwFlags = STARTF_USESTDHANDLES; si.hStdOutput = log; si.hStdError = log; si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
  wchar_t buf[2 * MAX_PATH + 64]; wcsncpy(buf, cmdline, sizeof buf / sizeof *buf - 1); buf[sizeof buf / sizeof *buf - 1] = 0;
  BOOL ok = CreateProcessW(NULL, buf, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, dir, &si, &pi);
  if (log != INVALID_HANDLE_VALUE) CloseHandle(log);
  if (!ok) return 0;
  WaitForSingleObject(pi.hProcess, INFINITE); GetExitCodeProcess(pi.hProcess, code);
  CloseHandle(pi.hProcess); CloseHandle(pi.hThread); return 1;
}

static void show_log_tail(void) {
  char tail[1601] = ""; FILE *f = _wfopen(logpath, L"rb");
  if (f) { fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, n > 1600 ? n - 1600 : 0, SEEK_SET); size_t r = fread(tail, 1, 1600, f); tail[r] = 0; fclose(f); }
  char msg[2200]; snprintf(msg, sizeof msg, "TamaKit stopped with an error.\n\nThe end of tamakit-log.txt (in the TamaKit folder):\n\n%s\n\n"
    "If it says Python is too old or missing, install Python 3.12 from python.org (tick \"Add python.exe to PATH\").", tail);
  MessageBoxA(NULL, msg, "TamaKit", MB_ICONERROR);
}

#define PY_VER L"3.12.8"
#define PY_URL L"https://www.python.org/ftp/python/" PY_VER L"/python-" PY_VER L"-embed-amd64.zip"

/* fetch the embeddable Python into dir\python: download, unpack with Windows' own PowerShell, and let it import the
   TamaKit folder (the embeddable build reads python312._pth instead of the current folder) */
static int fetch_python(void) {
  wchar_t zip[MAX_PATH], pyd[MAX_PATH], pth[MAX_PATH], cmd[3 * MAX_PATH];
  swprintf(zip, MAX_PATH, L"%ls\\python-embed.zip", dir); swprintf(pyd, MAX_PATH, L"%ls\\python", dir);
  if (URLDownloadToFileW(NULL, PY_URL, zip, 0, NULL) != S_OK) return 0;
  swprintf(cmd, 3 * MAX_PATH, L"powershell -NoProfile -NonInteractive -Command \"Expand-Archive -LiteralPath '%ls' -DestinationPath '%ls' -Force\"", zip, pyd);
  DWORD code = 1; int ok = run(cmd, &code) && code == 0;
  DeleteFileW(zip);
  if (!ok) return 0;
  swprintf(pth, MAX_PATH, L"%ls\\python312._pth", pyd);
  FILE *f = _wfopen(pth, L"wb"); if (!f) return 0;
  fputs("python312.zip\r\n.\r\n..\r\nimport site\r\n", f); fclose(f);     /* .. = the TamaKit folder */
  return 1;
}

int WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR c, int d) {
  SetEnvironmentVariableW(L"PYTHONUTF8", L"1");        /* text files as UTF-8, not the Windows code page */
  GetModuleFileNameW(NULL, dir, MAX_PATH); wchar_t *s = wcsrchr(dir, L'\\'); if (s) *s = 0;
  swprintf(logpath, MAX_PATH, L"%ls\\tamakit-log.txt", dir);
  wchar_t own[MAX_PATH + 64]; swprintf(own, MAX_PATH + 64, L"\"%ls\\python\\pythonw.exe\" -m tamakit app", dir);
  wchar_t ownexe[MAX_PATH]; swprintf(ownexe, MAX_PATH, L"%ls\\python\\pythonw.exe", dir);
  const wchar_t *tries[] = { GetFileAttributesW(ownexe) != INVALID_FILE_ATTRIBUTES ? own : NULL, L"pyw -3 -m tamakit app", L"pythonw -m tamakit app" };
  for (int i = 0; i < 3; i++) {
    DWORD code = 0; if (!tries[i] || !run(tries[i], &code)) continue;
    if (code != 0) show_log_tail();
    return (int)code;
  }
  if (MessageBoxA(NULL, "TamaKit runs on Python 3, and none was found on this computer.\n\n"
      "Fetch Python 3.12 for TamaKit now? It is Python's official embeddable build (about 11 MB, from python.org), "
      "put in the python folder next to TamaKit.exe. Nothing is installed on the computer; deleting the folder removes it.\n\n"
      "It takes a minute; TamaKit opens when it is done.", "TamaKit", MB_YESNO | MB_ICONQUESTION) == IDYES) {
    if (fetch_python()) {
      DWORD code = 0;
      if (run(own, &code)) { if (code != 0) show_log_tail(); return (int)code; }
    }
    MessageBoxA(NULL, "Python could not be fetched (is the computer online?).\n\n"
      "Install it from https://www.python.org/downloads/ instead (tick \"Add python.exe to PATH\"), then open TamaKit.exe again.", "TamaKit", MB_ICONERROR);
    return 1;
  }
  MessageBoxA(NULL, "TamaKit needs Python 3 (3.10 or newer).\n\n"
    "Install it from https://www.python.org/downloads/ (tick \"Add python.exe to PATH\"), then open TamaKit.exe again.\n\n"
    "Python is free; TamaKit needs nothing else.", "TamaKit", MB_ICONINFORMATION);
  return 1;
}
