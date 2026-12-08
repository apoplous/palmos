// Palmos Standalone for Windows: a native window around the Palmos engine.
//  - top bar: FILE menu, PLAY / STOP, tempo, meter, position, level, audio device, MIDI input
//  - below: Palmos itself (its own UI, drawn by ysfx into a frame buffer)
//  - portable: settings and the pattern library live next to the .exe (or in %APPDATA%\Palmos
//    when that folder is read-only); Palmos.jsfx is built into the .exe
#ifndef UNICODE
#define UNICODE
#endif
#define NOMINMAX
#include <windows.h>
#include <windowsx.h>
#include <commdlg.h>
#include <shellapi.h>
#include <mmsystem.h>
#include <shlobj.h>

#include "engine.hpp"
#include "miniaudio.h"
#include "palmos_jsfx.h"
#include "version.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>

using palmos::Engine;

// ---------------------------------------------------------------- small helpers
static std::wstring widen(const std::string &s)
{
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], n);
    return w;
}
static std::string narrow(const std::wstring &w)
{
    if (w.empty()) return "";
    int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, 0);
    WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), &s[0], n, nullptr, nullptr);
    return s;
}
static std::wstring dir_of(const std::wstring &p) { size_t k = p.find_last_of(L"\\/"); return k == std::wstring::npos ? L"." : p.substr(0, k); }
static std::wstring file_of(const std::wstring &p) { size_t k = p.find_last_of(L"\\/"); return k == std::wstring::npos ? p : p.substr(k + 1); }

// ---------------------------------------------------------------- app state
struct App {
    HWND wnd = nullptr;
    HINSTANCE inst = nullptr;
    Engine engine;
    float dpi = 1.f;
    int bar_h = 44;                      // top bar height (pixels, after DPI)
    // Palmos frame buffer
    std::vector<uint8_t> pixels;
    int fb_w = 1100, fb_h = 790;
    bool in_gfx = false;
    bool gfx_dirty = true;
    std::vector<std::string> drops;
    HCURSOR cursor = nullptr;
    // mouse
    int mx = 0, my = 0;
    uint32_t buttons = 0;
    bool palmos_capture = false;
    bool mouse_in = false;
    // audio
    ma_context ctx{};
    bool ctx_ok = false;
    ma_device dev{};
    bool dev_ok = false;
    std::vector<ma_device_info> devices;
    std::wstring dev_name;
    int buffer = 256;
    std::vector<float> bl, br;
    std::string audio_error;
    // MIDI
    HMIDIIN midi = nullptr;
    std::wstring midi_name;
    // files
    std::wstring settings_dir, ini, project;   // project: current .palmos path ("" = untitled)
    bool modified = false;
    DWORD last_mod_check = 0;
    // top bar
    struct Hot { RECT r; int id; };
    std::vector<Hot> hots;
    int hot = 0, pressed = 0;
    HWND bpm_edit = nullptr;
    bool bpm_drag = false;
    int bpm_drag_y = 0;
    double bpm_drag_v = 0;
    // export
    std::thread render_thread;
    std::atomic<bool> rendering{false};
    std::atomic<double> render_progress{0};
    std::atomic<bool> render_cancel{false};
    std::string render_error;
    std::wstring render_path;
    bool render_ok = false;
    std::wstring status;
    DWORD status_until = 0;
    HFONT font = nullptr, font_bold = nullptr, font_big = nullptr;
};
static App A;

enum { H_FILE = 1, H_PLAY, H_BPM, H_METER, H_AUDIO, H_MIDI, H_POS };
enum { TIMER_FRAME = 1 };
static const UINT WM_APP_RENDER_DONE = WM_APP + 1;

static void set_status(const std::wstring &s, DWORD ms = 4000) { A.status = s; A.status_until = GetTickCount() + ms; InvalidateRect(A.wnd, nullptr, FALSE); }

// ---------------------------------------------------------------- settings (ini next to the exe)
static std::wstring ini_get(const wchar_t *sec, const wchar_t *key, const wchar_t *def = L"")
{
    wchar_t buf[2048];
    GetPrivateProfileStringW(sec, key, def, buf, 2048, A.ini.c_str());
    return buf;
}
static int ini_int(const wchar_t *sec, const wchar_t *key, int def) { return GetPrivateProfileIntW(sec, key, def, A.ini.c_str()); }
static void ini_set(const wchar_t *sec, const wchar_t *key, const std::wstring &v) { WritePrivateProfileStringW(sec, key, v.c_str(), A.ini.c_str()); }

static void find_settings_dir()
{
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring d = dir_of(exe);
    std::wstring probe = d + L"\\.palmos_write_test";
    HANDLE h = CreateFileW(probe.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, nullptr);
    if (h != INVALID_HANDLE_VALUE) { CloseHandle(h); A.settings_dir = d; }
    else {
        wchar_t app[MAX_PATH];
        SHGetFolderPathW(nullptr, CSIDL_APPDATA, nullptr, 0, app);
        A.settings_dir = std::wstring(app) + L"\\Palmos";
        CreateDirectoryW(A.settings_dir.c_str(), nullptr);
    }
    A.ini = A.settings_dir + L"\\Palmos.ini";
}

// Palmos.jsfx is built into the exe: write it to a temp folder for ysfx
static std::wstring write_jsfx()
{
    wchar_t tmp[MAX_PATH];
    GetTempPathW(MAX_PATH, tmp);
    std::wstring d = std::wstring(tmp) + L"Palmos-Standalone-" + widen(PALMOS_STANDALONE_VERSION);
    CreateDirectoryW(d.c_str(), nullptr);
    std::wstring p = d + L"\\Palmos.jsfx";
    HANDLE h = CreateFileW(p.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return L"";
    DWORD w = 0;
    WriteFile(h, palmos_jsfx, (DWORD)palmos_jsfx_len, &w, nullptr);
    CloseHandle(h);
    return w == palmos_jsfx_len ? p : L"";
}

// ---------------------------------------------------------------- audio (miniaudio, WASAPI)
static void audio_cb(ma_device *, void *out, const void *, ma_uint32 frames)
{
    float *o = (float *)out;
    if (A.bl.size() < frames) { std::fill(o, o + frames * 2, 0.f); return; }
    A.engine.process(A.bl.data(), A.br.data(), frames);
    for (ma_uint32 i = 0; i < frames; ++i) { o[2 * i] = A.bl[i]; o[2 * i + 1] = A.br[i]; }
}

static void audio_close()
{
    if (A.dev_ok) { ma_device_uninit(&A.dev); A.dev_ok = false; }
}

static void audio_scan()
{
    A.devices.clear();
    if (!A.ctx_ok) return;
    ma_device_info *pb = nullptr, *cap = nullptr;
    ma_uint32 npb = 0, ncap = 0;
    if (ma_context_get_devices(&A.ctx, &pb, &npb, &cap, &ncap) == MA_SUCCESS)
        for (ma_uint32 i = 0; i < npb; ++i) A.devices.push_back(pb[i]);
}

static void audio_open()
{
    audio_close();
    A.bl.assign(16384, 0.f); A.br.assign(16384, 0.f);
    A.audio_error.clear();
    if (!A.ctx_ok) { A.audio_error = "no audio system"; return; }
    ma_device_config c = ma_device_config_init(ma_device_type_playback);
    c.playback.format = ma_format_f32;
    c.playback.channels = 2;
    c.sampleRate = 0;                                    // the device's own rate
    c.periodSizeInFrames = (ma_uint32)A.buffer;
    c.periods = 2;
    c.performanceProfile = ma_performance_profile_low_latency;
    c.noPreSilencedOutputBuffer = MA_TRUE;
    c.dataCallback = audio_cb;
    for (auto &d : A.devices)
        if (!A.dev_name.empty() && widen(d.name) == A.dev_name) { c.playback.pDeviceID = &d.id; break; }
    if (ma_device_init(&A.ctx, &c, &A.dev) != MA_SUCCESS) {
        c.playback.pDeviceID = nullptr;                  // fall back to the default device
        if (ma_device_init(&A.ctx, &c, &A.dev) != MA_SUCCESS) { A.audio_error = "no audio device"; A.engine.set_audio_format(48000, 2048); return; }
    }
    A.dev_ok = true;
    A.engine.set_audio_format(A.dev.sampleRate, 2048);
    char name[256] = {0};
    ma_device_get_name(&A.dev, ma_device_type_playback, name, sizeof name, nullptr);
    if (A.dev_name.empty()) A.dev_name = L"";            // empty = system default
    if (ma_device_start(&A.dev) != MA_SUCCESS) { A.audio_error = "the audio device did not start"; audio_close(); }
}

// ---------------------------------------------------------------- MIDI input (winmm)
static void CALLBACK midi_cb(HMIDIIN, UINT msg, DWORD_PTR, DWORD_PTR p1, DWORD_PTR)
{
    if (msg != MIM_DATA) return;
    uint8_t b[3] = {(uint8_t)(p1 & 0xff), (uint8_t)((p1 >> 8) & 0x7f), (uint8_t)((p1 >> 16) & 0x7f)};
    if (b[0] < 0x80 || b[0] >= 0xF0) return;             // no running status / system messages
    uint32_t n = ((b[0] & 0xF0) == 0xC0 || (b[0] & 0xF0) == 0xD0) ? 2 : 3;
    A.engine.push_midi(b, n);
}
static void midi_close() { if (A.midi) { midiInStop(A.midi); midiInClose(A.midi); A.midi = nullptr; } }
static void midi_open(const std::wstring &name)
{
    midi_close();
    A.midi_name = L"";
    if (name.empty()) return;
    UINT n = midiInGetNumDevs();
    for (UINT i = 0; i < n; ++i) {
        MIDIINCAPSW caps;
        if (midiInGetDevCapsW(i, &caps, sizeof caps) != MMSYSERR_NOERROR || name != caps.szPname) continue;
        if (midiInOpen(&A.midi, i, (DWORD_PTR)midi_cb, 0, CALLBACK_FUNCTION) == MMSYSERR_NOERROR) {
            midiInStart(A.midi);
            A.midi_name = name;
        }
        return;
    }
}

// ---------------------------------------------------------------- Palmos UI (ysfx gfx) callbacks
static HMENU build_menu(const ysfx_menu_t *m, uint32_t &i)
{
    HMENU h = CreatePopupMenu();
    for (; i < m->insn_count; ++i) {
        const ysfx_menu_insn_t &in = m->insns[i];
        if (in.opcode == ysfx_menu_item) {
            UINT f = MF_STRING | ((in.item_flags & ysfx_menu_item_disabled) ? MF_GRAYED : 0) | ((in.item_flags & ysfx_menu_item_checked) ? MF_CHECKED : 0);
            AppendMenuW(h, f, in.id, widen(in.name ? in.name : "").c_str());
        } else if (in.opcode == ysfx_menu_separator) {
            AppendMenuW(h, MF_SEPARATOR, 0, nullptr);
        } else if (in.opcode == ysfx_menu_sub) {
            std::wstring nm = widen(in.name ? in.name : "");
            UINT fl = (in.item_flags & ysfx_menu_item_disabled) ? MF_GRAYED : 0;
            ++i;
            HMENU sub = build_menu(m, i);
            AppendMenuW(h, MF_POPUP | fl, (UINT_PTR)sub, nm.c_str());
        } else if (in.opcode == ysfx_menu_endsub) {
            return h;
        }
    }
    return h;
}

static int32_t cb_show_menu(void *, const char *spec, int32_t x, int32_t y)
{
    ysfx_menu_t *m = ysfx_parse_menu(spec);
    if (!m) return 0;
    uint32_t i = 0;
    HMENU h = build_menu(m, i);
    ysfx_menu_free(m);
    POINT pt = {x, y + A.bar_h};
    ClientToScreen(A.wnd, &pt);
    int r = (int)TrackPopupMenu(h, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY, pt.x, pt.y, 0, A.wnd, nullptr);
    DestroyMenu(h);
    // the mouse button went up while the menu was open
    A.buttons = 0;
    return r;
}
static void cb_set_cursor(void *, int32_t id)
{
    HCURSOR c = (id > 0) ? LoadCursorW(nullptr, MAKEINTRESOURCEW(id)) : nullptr;
    A.cursor = c ? c : LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW);
}
static const char *cb_get_drop_file(void *, int32_t index)
{
    if (index < 0) { A.drops.clear(); return nullptr; }
    return index < (int32_t)A.drops.size() ? A.drops[index].c_str() : nullptr;
}

static void gfx_setup()
{
    RECT rc = {0, 0, 1100, 790};
    if (!A.wnd || !A.engine.fx() || !GetClientRect(A.wnd, &rc)) return;
    A.fb_w = std::max(200L, rc.right - rc.left);
    A.fb_h = std::max(150L, rc.bottom - rc.top - A.bar_h);
    A.pixels.assign((size_t)A.fb_w * A.fb_h * 4, 0);
    ysfx_gfx_config_t gc{};
    gc.user_data = &A;
    gc.pixel_width = (uint32_t)A.fb_w;
    gc.pixel_height = (uint32_t)A.fb_h;
    gc.pixel_stride = (uint32_t)A.fb_w * 4;
    gc.pixels = A.pixels.data();
    gc.scale_factor = 1.0;
    gc.show_menu = cb_show_menu;
    gc.set_cursor = cb_set_cursor;
    gc.get_drop_file = cb_get_drop_file;
    ysfx_gfx_setup(A.engine.fx(), &gc);
    A.gfx_dirty = true;
}

static uint32_t key_mods()
{
    uint32_t m = 0;
    if (GetKeyState(VK_SHIFT) < 0) m |= ysfx_mod_shift;
    if (GetKeyState(VK_CONTROL) < 0) m |= ysfx_mod_ctrl;
    if (GetKeyState(VK_MENU) < 0) m |= ysfx_mod_alt;
    if (GetKeyState(VK_LWIN) < 0 || GetKeyState(VK_RWIN) < 0) m |= ysfx_mod_super;
    return m;
}
static void palmos_mouse(double wheel = 0, double hwheel = 0)
{
    if (!A.engine.fx() || A.rendering) return;
    ysfx_gfx_update_mouse(A.engine.fx(), key_mods(), A.mx, A.my - A.bar_h, A.buttons, wheel, hwheel);
}
static void palmos_frame()
{
    if (A.in_gfx || !A.engine.fx()) return;
    A.in_gfx = true;
    ysfx_gfx_set_window_state(A.engine.fx(), GetForegroundWindow() == A.wnd, true, A.mouse_in && A.my >= A.bar_h);
    if (ysfx_gfx_run(A.engine.fx())) A.gfx_dirty = true;
    A.in_gfx = false;
    if (A.gfx_dirty) {
        RECT r = {0, A.bar_h, A.fb_w, A.bar_h + A.fb_h};
        InvalidateRect(A.wnd, &r, FALSE);
    }
}

// ---------------------------------------------------------------- title, files
static void update_title()
{
    std::wstring t = (A.project.empty() ? L"untitled" : file_of(A.project)) + (A.modified ? L" *" : L"") + L"  -  Palmos " + widen(PALMOS_STANDALONE_VERSION);
    SetWindowTextW(A.wnd, t.c_str());
}

static std::wstring file_dialog(bool save, const wchar_t *filter, const wchar_t *defext, const std::wstring &initial)
{
    wchar_t buf[MAX_PATH * 4] = {0};
    if (!initial.empty()) wcsncpy(buf, initial.c_str(), MAX_PATH * 4 - 1);
    OPENFILENAMEW of{};
    of.lStructSize = sizeof of;
    of.hwndOwner = A.wnd;
    of.lpstrFilter = filter;
    of.lpstrFile = buf;
    of.nMaxFile = MAX_PATH * 4;
    of.lpstrDefExt = defext;
    of.Flags = OFN_EXPLORER | (save ? OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST : OFN_FILEMUSTEXIST);
    BOOL ok = save ? GetSaveFileNameW(&of) : GetOpenFileNameW(&of);
    return ok ? std::wstring(buf) : L"";
}

static bool save_as();
static bool save()
{
    if (A.project.empty()) return save_as();
    std::string err;
    if (!A.engine.save_project(narrow(A.project), err)) { MessageBoxW(A.wnd, widen(err).c_str(), L"Palmos - save", MB_ICONERROR); return false; }
    A.modified = false;
    ini_set(L"project", L"last", A.project);
    update_title();
    set_status(L"saved " + file_of(A.project));
    return true;
}
static bool save_as()
{
    std::wstring p = file_dialog(true, L"Palmos project (*.palmos)\0*.palmos\0All files\0*.*\0", L"palmos", A.project.empty() ? L"My beat.palmos" : A.project);
    if (p.empty()) return false;
    A.project = p;
    return save();
}
// asks to save changes; false = the user cancelled
static bool confirm_discard()
{
    A.modified = A.engine.modified();
    if (!A.modified) return true;
    int r = MessageBoxW(A.wnd, L"Save the changes to this beat first?", L"Palmos", MB_YESNOCANCEL | MB_ICONQUESTION);
    if (r == IDCANCEL) return false;
    if (r == IDYES) return save();
    return true;
}
static void open_project(const std::wstring &path)
{
    std::string err;
    if (!A.engine.load_project(narrow(path), err)) { MessageBoxW(A.wnd, widen(err).c_str(), L"Palmos - open", MB_ICONERROR); return; }
    A.project = path;
    A.modified = false;
    ini_set(L"project", L"last", A.project);
    update_title();
    InvalidateRect(A.wnd, nullptr, FALSE);
}
static void new_project()
{
    if (!confirm_discard()) return;
    std::string err;
    if (!A.engine.new_project(err)) { MessageBoxW(A.wnd, widen(err).c_str(), L"Palmos", MB_ICONERROR); return; }
    gfx_setup();
    A.project.clear();
    A.modified = false;
    update_title();
}

// ---------------------------------------------------------------- export audio
struct ExportDlg { HWND wnd, r_pat, r_song, e_rep, e_tail, c_stems, cb_rate, cb_bits; bool done, ok; palmos::RenderOptions opt; };
static ExportDlg *g_dlg = nullptr;

static LRESULT CALLBACK export_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    ExportDlg *d = g_dlg;
    switch (m) {
    case WM_COMMAND:
        if (LOWORD(w) == IDOK || LOWORD(w) == IDCANCEL) {
            if (LOWORD(w) == IDOK) {
                wchar_t b[64];
                d->opt.song = SendMessageW(d->r_song, BM_GETCHECK, 0, 0) == BST_CHECKED;
                GetWindowTextW(d->e_rep, b, 64); d->opt.repeats = std::max(1, std::min(256, _wtoi(b)));
                GetWindowTextW(d->e_tail, b, 64); d->opt.tail_seconds = std::max(0.0, std::min(60.0, _wtof(b)));
                d->opt.stems = SendMessageW(d->c_stems, BM_GETCHECK, 0, 0) == BST_CHECKED;
                int ri = (int)SendMessageW(d->cb_rate, CB_GETCURSEL, 0, 0);
                d->opt.sample_rate = ri == 0 ? 44100 : (ri == 2 ? 96000 : 48000);
                d->opt.bits = SendMessageW(d->cb_bits, CB_GETCURSEL, 0, 0) == 0 ? 16 : 24;
                d->ok = true;
            }
            d->done = true;
            return 0;
        }
        break;
    case WM_CLOSE: d->done = true; return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static bool export_dialog(palmos::RenderOptions &opt)
{
    static bool reg = false;
    if (!reg) {
        WNDCLASSW wc{};
        wc.lpfnWndProc = export_proc; wc.hInstance = A.inst; wc.lpszClassName = L"PalmosExportDlg";
        wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1); wc.hCursor = LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW);
        RegisterClassW(&wc);
        reg = true;
    }
    auto S = [](int v) { return (int)std::lround(v * A.dpi); };
    ExportDlg d{};
    g_dlg = &d;
    RECT wr = {0, 0, S(380), S(268)};
    AdjustWindowRect(&wr, WS_CAPTION | WS_SYSMENU, FALSE);
    RECT pr; GetWindowRect(A.wnd, &pr);
    int W = wr.right - wr.left, H = wr.bottom - wr.top;
    d.wnd = CreateWindowExW(WS_EX_DLGMODALFRAME, L"PalmosExportDlg", L"Export audio", WS_CAPTION | WS_SYSMENU | WS_POPUP,
                            pr.left + (pr.right - pr.left - W) / 2, pr.top + S(80), W, H, A.wnd, nullptr, A.inst, nullptr);
    HFONT f = A.font;
    auto mk = [&](const wchar_t *cls, const wchar_t *txt, DWORD st, int x, int y, int w, int h, int id = 0) {
        HWND c = CreateWindowExW(0, cls, txt, WS_CHILD | WS_VISIBLE | st, S(x), S(y), S(w), S(h), d.wnd, (HMENU)(INT_PTR)id, A.inst, nullptr);
        SendMessageW(c, WM_SETFONT, (WPARAM)f, TRUE);
        return c;
    };
    bool song_ok = A.engine.song_mode_on();
    mk(L"STATIC", L"What to export", 0, 16, 12, 340, 18);
    d.r_pat = mk(L"BUTTON", L"The current pattern,", BS_AUTORADIOBUTTON | WS_GROUP | WS_TABSTOP, 24, 34, 150, 22);
    d.e_rep = mk(L"EDIT", L"4", ES_NUMBER | WS_BORDER | WS_TABSTOP, 176, 34, 40, 22);
    mk(L"STATIC", L"times", 0, 222, 37, 60, 18);
    d.r_song = mk(L"BUTTON", song_ok ? L"The song (song mode)" : L"The song (turn on SONG MODE in Palmos first)", BS_AUTORADIOBUTTON | (song_ok ? 0 : WS_DISABLED), 24, 60, 330, 22);
    SendMessageW(song_ok ? d.r_song : d.r_pat, BM_SETCHECK, BST_CHECKED, 0);
    mk(L"STATIC", L"Tail after the end (seconds):", 0, 16, 98, 200, 18);
    d.e_tail = mk(L"EDIT", L"2", WS_BORDER | WS_TABSTOP, 222, 95, 50, 22);
    d.c_stems = mk(L"BUTTON", L"Stems: one file per Palmos output (OUTPUT knob)", BS_AUTOCHECKBOX | WS_TABSTOP, 16, 126, 350, 22);
    mk(L"STATIC", L"Sample rate:", 0, 16, 160, 90, 18);
    d.cb_rate = mk(L"COMBOBOX", L"", CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 110, 157, 100, 200);
    for (const wchar_t *s : {L"44100 Hz", L"48000 Hz", L"96000 Hz"}) SendMessageW(d.cb_rate, CB_ADDSTRING, 0, (LPARAM)s);
    SendMessageW(d.cb_rate, CB_SETCURSEL, ini_int(L"export", L"rate", 1), 0);
    mk(L"STATIC", L"Bit depth:", 0, 222, 160, 70, 18);
    d.cb_bits = mk(L"COMBOBOX", L"", CBS_DROPDOWNLIST | WS_TABSTOP, 292, 157, 70, 200);
    for (const wchar_t *s : {L"16-bit", L"24-bit"}) SendMessageW(d.cb_bits, CB_ADDSTRING, 0, (LPARAM)s);
    SendMessageW(d.cb_bits, CB_SETCURSEL, ini_int(L"export", L"bits24", 1), 0);
    if (ini_int(L"export", L"stems", 0)) SendMessageW(d.c_stems, BM_SETCHECK, BST_CHECKED, 0);
    SetWindowTextW(d.e_tail, ini_get(L"export", L"tail", L"2").c_str());
    SetWindowTextW(d.e_rep, ini_get(L"export", L"repeats", L"4").c_str());
    mk(L"BUTTON", L"Export...", BS_DEFPUSHBUTTON | WS_TABSTOP, 176, 222, 90, 28, IDOK);
    mk(L"BUTTON", L"Cancel", WS_TABSTOP, 272, 222, 90, 28, IDCANCEL);
    ShowWindow(d.wnd, SW_SHOW);
    EnableWindow(A.wnd, FALSE);
    MSG msg;
    while (!d.done && GetMessageW(&msg, nullptr, 0, 0)) {
        if (!IsDialogMessageW(d.wnd, &msg)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    EnableWindow(A.wnd, TRUE);
    DestroyWindow(d.wnd);
    SetForegroundWindow(A.wnd);
    g_dlg = nullptr;
    if (d.ok) {
        opt = d.opt;
        ini_set(L"export", L"rate", std::to_wstring(opt.sample_rate == 44100 ? 0 : (opt.sample_rate == 96000 ? 2 : 1)));
        ini_set(L"export", L"bits24", opt.bits == 24 ? L"1" : L"0");
        ini_set(L"export", L"stems", opt.stems ? L"1" : L"0");
        ini_set(L"export", L"tail", std::to_wstring(opt.tail_seconds));
        ini_set(L"export", L"repeats", std::to_wstring(opt.repeats));
    }
    return d.ok;
}

static void export_audio()
{
    if (A.rendering) return;
    palmos::RenderOptions opt;
    if (!export_dialog(opt)) return;
    std::wstring base = A.project.empty() ? L"Palmos beat" : file_of(A.project).substr(0, file_of(A.project).size() - (file_of(A.project).size() > 7 ? 7 : 0));
    std::wstring p = file_dialog(true, L"WAV audio (*.wav)\0*.wav\0", L"wav", (A.project.empty() ? L"" : dir_of(A.project) + L"\\") + base + L".wav");
    if (p.empty()) return;
    if (A.render_thread.joinable()) A.render_thread.join();
    A.rendering = true; A.render_cancel = false; A.render_progress = 0; A.render_path = p;
    A.render_thread = std::thread([opt, p]() {
        std::string err;
        bool ok = A.engine.render(opt, narrow(p), [](double v) { A.render_progress = v; return !A.render_cancel.load(); }, err);
        A.render_ok = ok; A.render_error = err;
        PostMessageW(A.wnd, WM_APP_RENDER_DONE, 0, 0);
    });
}

static void midi_export_if_asked()
{
    palmos::MidiExport ex;
    if (!A.engine.take_midi_export(ex)) return;
    std::wstring p = file_dialog(true, L"MIDI file (*.mid)\0*.mid\0", L"mid", (A.project.empty() ? std::wstring(L"Palmos") : dir_of(A.project) + L"\\Palmos") + (ex.mode == 2 ? L" tracks.mid" : L".mid"));
    if (p.empty()) return;
    std::string err;
    if (palmos::Engine::write_midi_file(ex, narrow(p), err)) set_status(L"MIDI file written: " + file_of(p));
    else MessageBoxW(A.wnd, widen(err).c_str(), L"Palmos - MIDI export", MB_ICONERROR);
}

// ---------------------------------------------------------------- top bar
static COLORREF rgb(double r, double g, double b) { return RGB((int)(r * 255), (int)(g * 255), (int)(b * 255)); }
static void fill(HDC dc, const RECT &r, COLORREF c) { HBRUSH b = CreateSolidBrush(c); FillRect(dc, &r, b); DeleteObject(b); }
static void round_fill(HDC dc, const RECT &r, COLORREF c, int rad)
{
    HBRUSH b = CreateSolidBrush(c); HPEN p = CreatePen(PS_SOLID, 1, c);
    HGDIOBJ ob = SelectObject(dc, b), op = SelectObject(dc, p);
    RoundRect(dc, r.left, r.top, r.right, r.bottom, rad, rad);
    SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(b); DeleteObject(p);
}
static void text(HDC dc, const std::wstring &s, RECT r, COLORREF c, HFONT f, UINT fmt = DT_CENTER)
{
    SelectObject(dc, f); SetTextColor(dc, c); SetBkMode(dc, TRANSPARENT);
    DrawTextW(dc, s.c_str(), (int)s.size(), &r, fmt | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX | DT_END_ELLIPSIS);
}

static std::wstring meter_text() { return std::to_wstring(A.engine.meter_num()) + L"/" + std::to_wstring(A.engine.meter_den()); }
static std::wstring bpm_text() { wchar_t b[32]; swprintf(b, 32, L"%.1f", A.engine.tempo()); return b; }

static void draw_bar(HDC dc, int w)
{
    auto S = [](double v) { return (int)std::lround(v * A.dpi); };
    RECT all = {0, 0, w, A.bar_h};
    fill(dc, all, rgb(0.085, 0.09, 0.105));
    RECT line = {0, A.bar_h - 1, w, A.bar_h};
    fill(dc, line, rgb(0.17, 0.18, 0.2));
    A.hots.clear();
    int y = S(8), h = A.bar_h - S(16), x = S(10);
    auto button = [&](int id, int bw, const std::wstring &label, bool active, COLORREF on = 0) {
        RECT r = {x, y, x + bw, y + h};
        COLORREF bg = active ? on : (A.hot == id ? rgb(0.24, 0.25, 0.28) : rgb(0.155, 0.165, 0.185));
        round_fill(dc, r, bg, S(6));
        text(dc, label, r, active ? rgb(0.05, 0.05, 0.06) : rgb(0.85, 0.86, 0.89), A.font_bold);
        A.hots.push_back({r, id});
        x += bw + S(8);
        return r;
    };
    auto label = [&](const std::wstring &s, int lw) {
        RECT r = {x, y, x + lw, y + h};
        text(dc, s, r, rgb(0.5, 0.52, 0.57), A.font, DT_RIGHT);
        x += lw + S(6);
    };
    button(H_FILE, S(64), L"FILE  \x25BE", false);
    x += S(6);
    bool pl = A.engine.is_playing();
    button(H_PLAY, S(86), pl ? L"\x25A0  STOP" : L"\x25B6  PLAY", pl, rgb(0.42, 0.85, 0.55));
    label(L"BPM", S(30));
    RECT br = button(H_BPM, S(66), bpm_text(), false);
    if (A.bpm_edit) MoveWindow(A.bpm_edit, br.left + S(4), br.top + S(4), br.right - br.left - S(8), br.bottom - br.top - S(8), TRUE);
    label(L"METER", S(46));
    button(H_METER, S(58), meter_text() + L" \x25BE", false);
    // position
    {
        double qn = A.engine.position_qn();
        double barq = A.engine.meter_num() * 4.0 / A.engine.meter_den();
        int bar = (int)std::floor(qn / barq) + 1, beat = (int)std::floor(std::fmod(qn, barq) / (4.0 / A.engine.meter_den())) + 1;
        wchar_t b[32]; swprintf(b, 32, L"%d . %d", bar, beat);
        RECT r = {x, y, x + S(80), y + h};
        round_fill(dc, r, rgb(0.06, 0.065, 0.075), S(6));
        text(dc, b, r, rgb(0.85, 0.86, 0.89), A.font_big);
        x += S(88);
        // level
        float pk = A.engine.peak_level();
        RECT lr = {x, y + h / 2 - S(3), x + S(70), y + h / 2 + S(3)};
        fill(dc, lr, rgb(0.06, 0.065, 0.075));
        double db = pk > 1e-5 ? 20 * std::log10(pk) : -100;
        int lw = (int)(S(70) * std::max(0.0, std::min(1.0, (db + 48) / 48)));
        RECT lv = {lr.left, lr.top, lr.left + lw, lr.bottom};
        fill(dc, lv, pk >= 1.0f ? rgb(0.95, 0.3, 0.3) : rgb(0.42, 0.85, 0.55));
        x += S(80);
    }
    // right side: status / audio / midi
    int rx = w - S(10);
    auto rbutton = [&](int id, int bw, const std::wstring &lab) {
        RECT r = {rx - bw, y, rx, y + h};
        round_fill(dc, r, A.hot == id ? rgb(0.24, 0.25, 0.28) : rgb(0.155, 0.165, 0.185), S(6));
        RECT t = r; t.left += S(8); t.right -= S(8);
        text(dc, lab, t, rgb(0.85, 0.86, 0.89), A.font, DT_LEFT);
        A.hots.push_back({r, id});
        rx -= bw + S(8);
    };
    rbutton(H_MIDI, S(150), L"MIDI IN: " + (A.midi_name.empty() ? std::wstring(L"none") : A.midi_name));
    std::wstring an = !A.audio_error.empty() ? L"AUDIO: " + widen(A.audio_error) :
                      L"AUDIO: " + (A.dev_name.empty() ? std::wstring(L"default") : A.dev_name) + L"  " + std::to_wstring(A.dev_ok ? A.dev.sampleRate / 1000 : 0) + L"k";
    rbutton(H_AUDIO, S(220), an);
    std::wstring st;
    if (A.rendering) { wchar_t b[96]; swprintf(b, 96, L"exporting audio %d%%   (Esc: cancel)", (int)(A.render_progress * 100)); st = b; }
    else if (GetTickCount() < A.status_until) st = A.status;
    if (!st.empty()) {
        RECT r = {x, y, rx, y + h};
        text(dc, st, r, rgb(0.95, 0.75, 0.35), A.font, DT_RIGHT);
    }
}

static int hit(int x, int y)
{
    for (auto &hh : A.hots) if (x >= hh.r.left && x < hh.r.right && y >= hh.r.top && y < hh.r.bottom) return hh.id;
    return 0;
}

static void bpm_edit_end(bool commit)
{
    if (!A.bpm_edit) return;
    if (commit) {
        wchar_t b[32]; GetWindowTextW(A.bpm_edit, b, 32);
        double v = _wtof(b);
        if (v >= 20 && v <= 400) { A.engine.set_tempo(v); ini_set(L"transport", L"tempo", std::to_wstring(v)); }
    }
    HWND e = A.bpm_edit; A.bpm_edit = nullptr;
    DestroyWindow(e);
    SetFocus(A.wnd);
    InvalidateRect(A.wnd, nullptr, FALSE);
}
static WNDPROC g_edit_proc = nullptr;
static LRESULT CALLBACK bpm_edit_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    if (m == WM_KEYDOWN && w == VK_RETURN) { bpm_edit_end(true); return 0; }
    if (m == WM_KEYDOWN && w == VK_ESCAPE) { bpm_edit_end(false); return 0; }
    if (m == WM_KILLFOCUS) { LRESULT r = CallWindowProcW(g_edit_proc, h, m, w, l); bpm_edit_end(true); return r; }
    if (m == WM_CHAR && (w == VK_RETURN || w == VK_ESCAPE)) return 0;
    return CallWindowProcW(g_edit_proc, h, m, w, l);
}
static void bpm_edit_begin()
{
    if (A.bpm_edit) return;
    A.bpm_edit = CreateWindowExW(0, L"EDIT", bpm_text().c_str(), WS_CHILD | WS_VISIBLE | ES_CENTER | ES_AUTOHSCROLL, 0, 0, 10, 10, A.wnd, nullptr, A.inst, nullptr);
    SendMessageW(A.bpm_edit, WM_SETFONT, (WPARAM)A.font_bold, TRUE);
    g_edit_proc = (WNDPROC)SetWindowLongPtrW(A.bpm_edit, GWLP_WNDPROC, (LONG_PTR)bpm_edit_proc);
    InvalidateRect(A.wnd, nullptr, FALSE);
    UpdateWindow(A.wnd);
    SetFocus(A.bpm_edit);
    SendMessageW(A.bpm_edit, EM_SETSEL, 0, -1);
}

static void popup_at(HMENU m, int id_for_pos, std::vector<std::wstring> *, int *result)
{
    RECT r{};
    for (auto &h : A.hots) if (h.id == id_for_pos) r = h.r;
    POINT pt = {r.left, r.bottom};
    ClientToScreen(A.wnd, &pt);
    *result = (int)TrackPopupMenu(m, TPM_RETURNCMD | TPM_NONOTIFY, pt.x, pt.y, 0, A.wnd, nullptr);
    DestroyMenu(m);
}

static void file_menu()
{
    HMENU m = CreatePopupMenu();
    AppendMenuW(m, MF_STRING, 1, L"New beat\tCtrl+N");
    AppendMenuW(m, MF_STRING, 2, L"Open...\tCtrl+O");
    AppendMenuW(m, MF_STRING, 3, L"Save\tCtrl+S");
    AppendMenuW(m, MF_STRING, 4, L"Save as...\tCtrl+Shift+S");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING | (A.rendering ? MF_GRAYED : 0), 5, L"Export audio (WAV)...\tCtrl+E");
    AppendMenuW(m, MF_STRING | MF_GRAYED, 0, L"Export MIDI: use EXPORT in Palmos");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING, 6, L"Open the settings folder");
    AppendMenuW(m, MF_STRING, 7, L"About Palmos");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING, 8, L"Exit");
    int r = 0;
    popup_at(m, H_FILE, nullptr, &r);
    if (r == 1) new_project();
    if (r == 2 && confirm_discard()) { std::wstring p = file_dialog(false, L"Palmos project (*.palmos)\0*.palmos\0All files\0*.*\0", L"palmos", L""); if (!p.empty()) open_project(p); }
    if (r == 3) save();
    if (r == 4) save_as();
    if (r == 5) export_audio();
    if (r == 6) ShellExecuteW(A.wnd, L"open", A.settings_dir.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
    if (r == 7) {
        std::wstring about = L"Palmos Standalone " + widen(PALMOS_STANDALONE_VERSION) + L"\nwith Palmos " + widen(PALMOS_VERSION) +
                             L"\n\napoplous.tech\n\nBuilt on ysfx (Apache-2.0, Jean Pierre Cimalando and contributors), WDL / EEL2 (Cockos, zlib licence) and miniaudio (public domain / MIT-0)."
                             L"\n\nSettings and the pattern library are kept in:\n" + A.settings_dir;
        MessageBoxW(A.wnd, about.c_str(), L"About Palmos", MB_ICONINFORMATION);
    }
    if (r == 8) PostMessageW(A.wnd, WM_CLOSE, 0, 0);
}

static void meter_menu()
{
    static const int M[][2] = {{2, 4}, {3, 4}, {4, 4}, {5, 4}, {6, 4}, {7, 4}, {3, 8}, {5, 8}, {6, 8}, {7, 8}, {9, 8}, {12, 8}, {5, 16}, {7, 16}};
    HMENU m = CreatePopupMenu();
    for (int i = 0; i < 14; ++i) {
        std::wstring s = std::to_wstring(M[i][0]) + L"/" + std::to_wstring(M[i][1]);
        bool cur = A.engine.meter_num() == M[i][0] && A.engine.meter_den() == M[i][1];
        AppendMenuW(m, MF_STRING | (cur ? MF_CHECKED : 0), i + 1, s.c_str());
    }
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING | MF_GRAYED, 0, L"Palmos follows this when its METER is PROJECT");
    int r = 0;
    popup_at(m, H_METER, nullptr, &r);
    if (r >= 1 && r <= 14) {
        A.engine.set_meter(M[r - 1][0], M[r - 1][1]);
        ini_set(L"transport", L"meter", meter_text());
    }
}

static void audio_menu()
{
    audio_scan();
    HMENU m = CreatePopupMenu();
    AppendMenuW(m, MF_STRING | (A.dev_name.empty() ? MF_CHECKED : 0), 1, L"System default device");
    for (size_t i = 0; i < A.devices.size(); ++i) {
        std::wstring n = widen(A.devices[i].name);
        AppendMenuW(m, MF_STRING | (n == A.dev_name ? MF_CHECKED : 0), 100 + (UINT)i, n.c_str());
    }
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    HMENU b = CreatePopupMenu();
    for (int v : {64, 128, 256, 512, 1024, 2048}) {
        double ms = A.dev_ok ? v * 1000.0 / A.dev.sampleRate : 0;
        wchar_t s[64]; swprintf(s, 64, L"%d samples  (%.1f ms)", v, ms);
        AppendMenuW(b, MF_STRING | (v == A.buffer ? MF_CHECKED : 0), 10 + v, s);
    }
    AppendMenuW(m, MF_POPUP, (UINT_PTR)b, L"Buffer size (smaller = less delay, more CPU)");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING, 2, L"Restart audio");
    int r = 0;
    popup_at(m, H_AUDIO, nullptr, &r);
    if (r == 1) { A.dev_name.clear(); }
    else if (r >= 100 && r < 100 + (int)A.devices.size()) A.dev_name = widen(A.devices[r - 100].name);
    else if (r > 10 && r <= 10 + 2048) A.buffer = r - 10;
    else if (r != 2) return;
    ini_set(L"audio", L"device", A.dev_name);
    ini_set(L"audio", L"buffer", std::to_wstring(A.buffer));
    audio_open();
    InvalidateRect(A.wnd, nullptr, FALSE);
}

static void midi_menu()
{
    HMENU m = CreatePopupMenu();
    AppendMenuW(m, MF_STRING | (A.midi_name.empty() ? MF_CHECKED : 0), 1, L"None");
    UINT n = midiInGetNumDevs();
    std::vector<std::wstring> names;
    for (UINT i = 0; i < n; ++i) {
        MIDIINCAPSW caps;
        if (midiInGetDevCapsW(i, &caps, sizeof caps) != MMSYSERR_NOERROR) continue;
        names.push_back(caps.szPname);
        AppendMenuW(m, MF_STRING | (names.back() == A.midi_name ? MF_CHECKED : 0), 100 + (UINT)names.size() - 1, caps.szPname);
    }
    if (names.empty()) AppendMenuW(m, MF_STRING | MF_GRAYED, 0, L"(no MIDI inputs found)");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING | MF_GRAYED, 0, L"Play Palmos channels: turn on KEYS in Palmos");
    int r = 0;
    popup_at(m, H_MIDI, nullptr, &r);
    if (r == 1) midi_open(L"");
    else if (r >= 100 && r < 100 + (int)names.size()) midi_open(names[r - 100]);
    else return;
    ini_set(L"midi", L"input", A.midi_name);
    InvalidateRect(A.wnd, nullptr, FALSE);
}

static void bar_click(int id)
{
    switch (id) {
    case H_FILE: file_menu(); break;
    case H_PLAY: A.engine.toggle(); break;
    case H_METER: meter_menu(); break;
    case H_AUDIO: audio_menu(); break;
    case H_MIDI: midi_menu(); break;
    }
    InvalidateRect(A.wnd, nullptr, FALSE);
}

// ---------------------------------------------------------------- window procedure
static void paint(HWND h)
{
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(h, &ps);
    RECT rc; GetClientRect(h, &rc);
    // top bar through a back buffer (no flicker)
    HDC mem = CreateCompatibleDC(dc);
    HBITMAP bmp = CreateCompatibleBitmap(dc, rc.right, A.bar_h);
    HGDIOBJ ob = SelectObject(mem, bmp);
    draw_bar(mem, rc.right);
    BitBlt(dc, 0, 0, rc.right, A.bar_h, mem, 0, 0, SRCCOPY);
    SelectObject(mem, ob); DeleteObject(bmp); DeleteDC(mem);
    // Palmos frame buffer (BGRA, top-down)
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = A.fb_w;
    bi.bmiHeader.biHeight = -A.fb_h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    if (!A.pixels.empty())
        SetDIBitsToDevice(dc, 0, A.bar_h, A.fb_w, A.fb_h, 0, 0, 0, A.fb_h, A.pixels.data(), &bi, DIB_RGB_COLORS);
    A.gfx_dirty = false;
    EndPaint(h, &ps);
}

static bool host_shortcut(WPARAM vk)
{
    bool ctrl = GetKeyState(VK_CONTROL) < 0, shift = GetKeyState(VK_SHIFT) < 0;
    if (!ctrl) return false;
    if (vk == 'S') { shift ? save_as() : save(); return true; }
    if (vk == 'O') { if (confirm_discard()) { std::wstring p = file_dialog(false, L"Palmos project (*.palmos)\0*.palmos\0All files\0*.*\0", L"palmos", L""); if (!p.empty()) open_project(p); } return true; }
    if (vk == 'N') { new_project(); return true; }
    if (vk == 'E') { export_audio(); return true; }
    return false;
}

static uint32_t special_key(WPARAM vk)
{
    switch (vk) {
    case VK_LEFT: return ysfx_key_left; case VK_RIGHT: return ysfx_key_right;
    case VK_UP: return ysfx_key_up; case VK_DOWN: return ysfx_key_down;
    case VK_DELETE: return ysfx_key_delete; case VK_HOME: return ysfx_key_home; case VK_END: return ysfx_key_end;
    case VK_PRIOR: return ysfx_key_page_up; case VK_NEXT: return ysfx_key_page_down; case VK_INSERT: return ysfx_key_insert;
    }
    if (vk >= VK_F1 && vk <= VK_F12) return ysfx_key_f1 + (uint32_t)(vk - VK_F1);
    return 0;
}

static LRESULT CALLBACK wnd_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_CREATE:
        A.wnd = h;
        DragAcceptFiles(h, TRUE);
        SetTimer(h, TIMER_FRAME, 30, nullptr);
        return 0;
    case WM_SIZE:
        if (A.engine.fx() && w != SIZE_MINIMIZED) { gfx_setup(); palmos_frame(); InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_GETMINMAXINFO: {
        MINMAXINFO *mm = (MINMAXINFO *)l;
        mm->ptMinTrackSize.x = (LONG)(820 * A.dpi); mm->ptMinTrackSize.y = (LONG)(560 * A.dpi);
        return 0;
    }
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: paint(h); return 0;
    case WM_TIMER: {
        static int tick = 0;
        static DWORD last_proc = GetTickCount();
        if (!A.dev_ok) {
            // no audio device: keep Palmos running anyway (tempo, sample loading, song position), output discarded
            DWORD now = GetTickCount();
            uint32_t frames = (uint32_t)std::min<DWORD>(now - last_proc, 200) * 48;
            last_proc = now;
            if (frames && A.bl.size() >= frames) A.engine.process(A.bl.data(), A.br.data(), frames);
        }
        if (A.rendering) { InvalidateRect(h, nullptr, FALSE); return 0; }
        palmos_frame();
        if (++tick % 3 == 0) {
            A.engine.helper_tick();
            midi_export_if_asked();
            RECT bar = {0, 0, 4000, A.bar_h};
            InvalidateRect(h, &bar, FALSE);
        }
        if (GetTickCount() - A.last_mod_check > 2000) {
            A.last_mod_check = GetTickCount();
            bool mod = A.engine.modified();
            if (mod != A.modified) { A.modified = mod; update_title(); }
        }
        return 0;
    }
    case WM_APP_RENDER_DONE:
        if (A.render_thread.joinable()) A.render_thread.join();
        A.rendering = false;
        if (A.render_ok) set_status(L"exported " + file_of(A.render_path), 6000);
        else if (A.render_error != "cancelled") MessageBoxW(h, widen(A.render_error).c_str(), L"Palmos - export audio", MB_ICONERROR);
        else set_status(L"export cancelled");
        return 0;
    case WM_MOUSEMOVE: {
        A.mx = GET_X_LPARAM(l); A.my = GET_Y_LPARAM(l);
        if (!A.mouse_in) { TRACKMOUSEEVENT t{sizeof t, TME_LEAVE, h, 0}; TrackMouseEvent(&t); A.mouse_in = true; }
        if (A.bpm_drag) {
            double d = (A.bpm_drag_y - A.my) * ((GetKeyState(VK_SHIFT) < 0) ? 0.05 : 0.5);
            A.engine.set_tempo(std::round((A.bpm_drag_v + d) * 10) / 10);
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        int ht = (A.my < A.bar_h && !A.palmos_capture) ? hit(A.mx, A.my) : 0;
        if (ht != A.hot) { A.hot = ht; RECT bar = {0, 0, 4000, A.bar_h}; InvalidateRect(h, &bar, FALSE); }
        palmos_mouse();
        return 0;
    }
    case WM_MOUSELEAVE:
        A.mouse_in = false; A.hot = 0;
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    case WM_LBUTTONDOWN: case WM_RBUTTONDOWN: case WM_MBUTTONDOWN:
    case WM_LBUTTONDBLCLK: case WM_RBUTTONDBLCLK: {
        A.mx = GET_X_LPARAM(l); A.my = GET_Y_LPARAM(l);
        SetFocus(h);
        if (A.rendering) return 0;
        if (A.my < A.bar_h && !A.palmos_capture) {
            int id = hit(A.mx, A.my);
            if (id == H_BPM) {
                if (m == WM_LBUTTONDBLCLK) { bpm_edit_begin(); return 0; }
                if (m == WM_LBUTTONDOWN) { A.bpm_drag = true; A.bpm_drag_y = A.my; A.bpm_drag_v = A.engine.tempo(); SetCapture(h); }
                return 0;
            }
            if (id && (m == WM_LBUTTONDOWN || m == WM_LBUTTONDBLCLK)) bar_click(id);
            return 0;
        }
        if (m == WM_LBUTTONDOWN || m == WM_LBUTTONDBLCLK) A.buttons |= ysfx_button_left;
        if (m == WM_RBUTTONDOWN || m == WM_RBUTTONDBLCLK) A.buttons |= ysfx_button_right;
        if (m == WM_MBUTTONDOWN) A.buttons |= ysfx_button_middle;
        A.palmos_capture = true;
        SetCapture(h);
        palmos_mouse();
        palmos_frame();
        return 0;
    }
    case WM_LBUTTONUP: case WM_RBUTTONUP: case WM_MBUTTONUP: {
        A.mx = GET_X_LPARAM(l); A.my = GET_Y_LPARAM(l);
        if (A.bpm_drag) {
            A.bpm_drag = false; ReleaseCapture();
            ini_set(L"transport", L"tempo", std::to_wstring(A.engine.tempo()));
            return 0;
        }
        if (m == WM_LBUTTONUP) A.buttons &= ~ysfx_button_left;
        if (m == WM_RBUTTONUP) A.buttons &= ~ysfx_button_right;
        if (m == WM_MBUTTONUP) A.buttons &= ~ysfx_button_middle;
        if (!A.buttons && A.palmos_capture) { A.palmos_capture = false; ReleaseCapture(); }
        palmos_mouse();
        palmos_frame();
        return 0;
    }
    case WM_MOUSEWHEEL: case WM_MOUSEHWHEEL: {
        POINT pt = {GET_X_LPARAM(l), GET_Y_LPARAM(l)};
        ScreenToClient(h, &pt);
        double d = GET_WHEEL_DELTA_WPARAM(w) / 120.0;
        if (pt.y < A.bar_h) {
            if (hit(pt.x, pt.y) == H_BPM && m == WM_MOUSEWHEEL) {
                A.engine.set_tempo(A.engine.tempo() + d * ((GetKeyState(VK_SHIFT) < 0) ? 0.1 : 1.0));
                ini_set(L"transport", L"tempo", std::to_wstring(A.engine.tempo()));
                InvalidateRect(h, nullptr, FALSE);
            }
            return 0;
        }
        A.mx = pt.x; A.my = pt.y;
        if (m == WM_MOUSEWHEEL) palmos_mouse(d, 0); else palmos_mouse(0, d);
        palmos_frame();
        return 0;
    }
    case WM_SETCURSOR:
        if (LOWORD(l) == HTCLIENT) {
            POINT pt; GetCursorPos(&pt); ScreenToClient(h, &pt);
            SetCursor(pt.y >= A.bar_h && A.cursor ? A.cursor : LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW));
            return TRUE;
        }
        break;
    case WM_KEYDOWN: case WM_SYSKEYDOWN: {
        if (A.rendering) { if (w == VK_ESCAPE) A.render_cancel = true; return 0; }
        if (host_shortcut(w)) return 0;
        uint32_t k = special_key(w);
        if (k && A.engine.fx()) { palmos_mouse(); ysfx_gfx_add_key(A.engine.fx(), key_mods() & ysfx_mod_shift, k, true); palmos_frame(); return 0; }
        if (m == WM_SYSKEYDOWN) break;
        return 0;
    }
    case WM_KEYUP: case WM_SYSKEYUP: {
        uint32_t k = special_key(w);
        if (k && A.engine.fx()) ysfx_gfx_add_key(A.engine.fx(), 0, k, false);
        if (m == WM_SYSKEYUP) break;
        return 0;
    }
    case WM_CHAR: {
        if (A.rendering || !A.engine.fx()) return 0;
        wchar_t c = (wchar_t)w;
        bool ctrl = GetKeyState(VK_CONTROL) < 0;
        if (ctrl && (c == 19 || c == 15 || c == 14 || c == 5)) return 0;     // host shortcuts (S, O, N, E)
        if (c == L' ' && !A.engine.typing_in_palmos()) { A.engine.toggle(); InvalidateRect(h, nullptr, FALSE); return 0; }
        if (c >= 256) return 0;                                               // ysfx keys are Latin-1
        palmos_mouse();
        // Ctrl + letter arrives as its control code (Ctrl+Z = 26), exactly what Palmos expects
        ysfx_gfx_add_key(A.engine.fx(), 0, (uint32_t)c, true);
        ysfx_gfx_add_key(A.engine.fx(), 0, (uint32_t)c, false);
        palmos_frame();
        return 0;
    }
    case WM_DROPFILES: {
        HDROP d = (HDROP)w;
        POINT pt; DragQueryPoint(d, &pt);
        UINT n = DragQueryFileW(d, 0xFFFFFFFF, nullptr, 0);
        A.drops.clear();
        for (UINT i = 0; i < n; ++i) {
            wchar_t p[MAX_PATH * 4];
            DragQueryFileW(d, i, p, MAX_PATH * 4);
            std::wstring s = p;
            std::wstring ext = s.size() > 7 ? s.substr(s.size() - 7) : L"";
            if (n == 1 && (ext == L".palmos" || ext == L".PALMOS")) { DragFinish(d); if (confirm_discard()) open_project(s); return 0; }
            A.drops.push_back(narrow(s));
        }
        DragFinish(d);
        A.mx = pt.x; A.my = pt.y;
        palmos_mouse();
        for (int i = 0; i < 3 && !A.drops.empty(); ++i) palmos_frame();
        A.drops.clear();
        return 0;
    }
    case WM_CLOSE:
        if (A.rendering) { A.render_cancel = true; if (A.render_thread.joinable()) A.render_thread.join(); A.rendering = false; }
        if (!confirm_discard()) return 0;
        {
            WINDOWPLACEMENT wp{sizeof wp};
            GetWindowPlacement(h, &wp);
            ini_set(L"window", L"x", std::to_wstring(wp.rcNormalPosition.left));
            ini_set(L"window", L"y", std::to_wstring(wp.rcNormalPosition.top));
            ini_set(L"window", L"w", std::to_wstring(wp.rcNormalPosition.right - wp.rcNormalPosition.left));
            ini_set(L"window", L"h", std::to_wstring(wp.rcNormalPosition.bottom - wp.rcNormalPosition.top));
            ini_set(L"window", L"max", wp.showCmd == SW_SHOWMAXIMIZED ? L"1" : L"0");
        }
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        KillTimer(h, TIMER_FRAME);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// ---------------------------------------------------------------- entry point
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR cmdline, int show)
{
    A.inst = inst;
    // per-monitor DPI (Windows 10+), loaded dynamically to run on older systems too
    if (HMODULE u = GetModuleHandleW(L"user32.dll")) {
        typedef BOOL(WINAPI * SetCtx)(HANDLE);
        if (auto f = (SetCtx)(void *)GetProcAddress(u, "SetProcessDpiAwarenessContext")) f((HANDLE)-4);
        else SetProcessDPIAware();
    }
    HDC sdc = GetDC(nullptr);
    A.dpi = GetDeviceCaps(sdc, LOGPIXELSX) / 96.f;
    ReleaseDC(nullptr, sdc);
    A.bar_h = (int)std::lround(44 * A.dpi);
    auto mkfont = [](int px, int weight) { return CreateFontW(-(int)std::lround(px * A.dpi), 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); };
    A.font = mkfont(13, FW_NORMAL); A.font_bold = mkfont(13, FW_SEMIBOLD); A.font_big = mkfont(16, FW_SEMIBOLD);

    find_settings_dir();
    std::wstring jsfx = write_jsfx();
    if (jsfx.empty()) { MessageBoxW(nullptr, L"Palmos could not write its files to the temp folder.", L"Palmos", MB_ICONERROR); return 1; }
    std::string err;
    if (!A.engine.load(narrow(jsfx), narrow(A.settings_dir + L"\\PalmosLibrary.txt"), err)) {
        MessageBoxW(nullptr, widen("Palmos did not start:\n" + err).c_str(), L"Palmos", MB_ICONERROR);
        return 1;
    }
    A.engine.set_tempo(_wtof(ini_get(L"transport", L"tempo", L"140").c_str()));
    {
        std::wstring mt = ini_get(L"transport", L"meter", L"4/4");
        int n = 4, d = 4; swscanf(mt.c_str(), L"%d/%d", &n, &d);
        A.engine.set_meter(n, d);
    }

    WNDCLASSEXW wc{sizeof wc};
    wc.style = CS_DBLCLKS;
    wc.lpfnWndProc = wnd_proc;
    wc.hInstance = inst;
    wc.hIcon = LoadIconW(inst, MAKEINTRESOURCEW(1));
    wc.hIconSm = wc.hIcon;
    wc.hCursor = LoadCursorW(nullptr, (LPCWSTR)IDC_ARROW);
    wc.lpszClassName = L"PalmosStandalone";
    RegisterClassExW(&wc);
    RECT r = {0, 0, (LONG)std::lround(1100 * A.dpi), (LONG)std::lround(790 * A.dpi) + A.bar_h};
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
    int ww = ini_int(L"window", L"w", r.right - r.left), wh = ini_int(L"window", L"h", r.bottom - r.top);
    int wx = ini_int(L"window", L"x", CW_USEDEFAULT), wy = ini_int(L"window", L"y", CW_USEDEFAULT);
    {   // keep the window on the screen (small laptop screens)
        RECT work;
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &work, 0);
        ww = std::min<int>(ww, work.right - work.left);
        wh = std::min<int>(wh, work.bottom - work.top);
        if (wx != CW_USEDEFAULT) {
            wx = std::max<int>(work.left, std::min<int>(wx, work.right - ww));
            wy = std::max<int>(work.top, std::min<int>(wy, work.bottom - wh));
        }
    }
    A.wnd = CreateWindowExW(WS_EX_ACCEPTFILES, wc.lpszClassName, L"Palmos", WS_OVERLAPPEDWINDOW, wx, wy, ww, wh, nullptr, nullptr, inst, nullptr);
    gfx_setup();

    // audio + MIDI
    ma_backend backends[] = {ma_backend_wasapi, ma_backend_dsound, ma_backend_winmm};
    A.ctx_ok = ma_context_init(backends, 3, nullptr, &A.ctx) == MA_SUCCESS;
    A.dev_name = ini_get(L"audio", L"device", L"");
    A.buffer = std::max(64, std::min(2048, ini_int(L"audio", L"buffer", 256)));
    audio_scan();
    audio_open();
    midi_open(ini_get(L"midi", L"input", L""));

    // a project given on the command line (double-click on a .palmos file), else the last one
    std::wstring arg = cmdline ? cmdline : L"";
    if (!arg.empty() && arg.front() == L'"') arg = arg.substr(1, arg.find(L'"', 1) - 1);
    std::wstring last = ini_get(L"project", L"last", L"");
    if (!arg.empty()) open_project(arg);
    else if (!last.empty() && GetFileAttributesW(last.c_str()) != INVALID_FILE_ATTRIBUTES) open_project(last);
    update_title();

    ShowWindow(A.wnd, ini_int(L"window", L"max", 0) ? SW_SHOWMAXIMIZED : show);
    UpdateWindow(A.wnd);
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0)) { TranslateMessage(&msg); DispatchMessageW(&msg); }

    audio_close();
    if (A.ctx_ok) ma_context_uninit(&A.ctx);
    midi_close();
    return 0;
}
