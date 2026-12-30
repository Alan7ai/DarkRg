#include <windows.h>

#define COMMAND_CAPACITY 32768

static wchar_t folder[COMMAND_CAPACITY];
static wchar_t launcher[COMMAND_CAPACITY];
static wchar_t command[COMMAND_CAPACITY];
static STARTUPINFOW startup;
static PROCESS_INFORMATION child;

static const wchar_t *original_arguments(void);
static void failed(DWORD status)
{
    if (*original_arguments()) ExitProcess(status);
    MessageBoxW(NULL, L"无法打开游戏。请确认已完整解压游戏文件夹。",
        L"Dark 单人冒险", MB_OK | MB_ICONERROR);
    ExitProcess(status);
}

static DWORD append(wchar_t *target, DWORD start, const wchar_t *suffix)
{
    while (*suffix != L'\0') {
        if (start >= COMMAND_CAPACITY - 1) failed(ERROR_FILENAME_EXCED_RANGE);
        target[start++] = *suffix++;
    }
    target[start] = L'\0';
    return start;
}

static const wchar_t *original_arguments(void)
{
    const wchar_t *text = GetCommandLineW();
    BOOL quoted = FALSE;
    while (*text == L' ' || *text == L'\t') ++text;
    while (*text != L'\0') {
        if (*text == L'"') quoted = !quoted;
        else if (!quoted && (*text == L' ' || *text == L'\t')) break;
        ++text;
    }
    return text;
}

void mainCRTStartup(void)
{
    DWORD length = GetModuleFileNameW(NULL, folder, COMMAND_CAPACITY);
    if (length == 0) failed(GetLastError());
    if (length >= COMMAND_CAPACITY) failed(ERROR_FILENAME_EXCED_RANGE);
    while (length > 0 && folder[length - 1] != L'\\' && folder[length - 1] != L'/') --length;
    if (length == 0) failed(ERROR_BAD_PATHNAME);
    folder[length] = L'\0';

    length = append(launcher, 0, folder);
    append(launcher, length, L"Core\\Adventure.exe");
    length = append(command, 0, L"\"");
    length = append(command, length, launcher);
    length = append(command, length, L"\"");
    append(command, length, original_arguments());

    startup.cb = sizeof(startup);
    if (!CreateProcessW(launcher, command, NULL, NULL, FALSE, 0, NULL, folder, &startup, &child))
        failed(GetLastError());
    CloseHandle(child.hThread);
    DWORD status;
    if (WaitForSingleObject(child.hProcess, INFINITE) != WAIT_OBJECT_0 || !GetExitCodeProcess(child.hProcess, &status))
        status = GetLastError();
    CloseHandle(child.hProcess);
    ExitProcess(status);
}

