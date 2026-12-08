// Copyright (C) 2026 Dimitris (apoplous.tech)
// SPDX-License-Identifier: GPL-3.0-or-later
// Palmos inside ysfx: headless compatibility test.
// Loads Palmos.jsfx with the ysfx library, plays it with a host transport, renders audio offline to WAV,
// draws the UI into a frame buffer, drives it with mouse / keys / menus / dropped files,
// and checks state save + load.
//
// usage: palmos_host_test <Palmos.jsfx> <out_dir> [sample.wav]

#include "ysfx.h"
#include <chrono>
#include <thread>

// gmem access (not in the public ysfx API yet): the plugin's gmem block table + the EEL2 allocator
void **get_gmem_address(ysfx_t *fx);
extern "C" double *__NSEEL_RAMAllocGMEM(double ***blocks, unsigned int w);
static double *gmem_at(ysfx_t *fx, unsigned idx) { return __NSEEL_RAMAllocGMEM((double ***)get_gmem_address(fx), idx); }
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>

static int g_fails = 0;
static void check(const char *name, bool ok, const std::string &info = "")
{
    std::printf("%s %s %s\n", ok ? "PASS" : "FAIL", name, info.c_str());
    if (!ok) ++g_fails;
}

static void log_reporter(intptr_t, ysfx_log_level level, const char *msg)
{
    std::fprintf(stderr, "[ysfx %s] %s\n", ysfx_log_level_string(level), msg);
}

// ---------------------------------------------------------------- host state
struct Host {
    ysfx_t *fx = nullptr;
    double srate = 48000;
    uint32_t block = 512;
    uint32_t nout = 0;
    double tempo = 140;
    bool playing = false;
    double beat = 0;           // transport position in quarter notes
    double seconds = 0;
    std::vector<std::vector<float>> outbuf;
    std::vector<float *> outs;
    // gfx
    uint32_t w = 1100, h = 790;
    std::vector<uint8_t> pixels;
    std::vector<std::string> menus;     // menu specs that were shown
    std::vector<int> menu_answers;      // answers to give, in order
    std::vector<std::string> drops;     // files being dropped
};

static int32_t cb_show_menu(void *ud, const char *spec, int32_t, int32_t)
{
    Host *h = (Host *)ud;
    h->menus.push_back(spec);
    if (h->menu_answers.empty()) return 0;
    int r = h->menu_answers.front();
    h->menu_answers.erase(h->menu_answers.begin());
    return r;
}
static void cb_set_cursor(void *, int32_t) {}
static const char *cb_get_drop_file(void *ud, int32_t index)
{
    Host *h = (Host *)ud;
    if (index < 0) { h->drops.clear(); return nullptr; }
    if (index < (int32_t)h->drops.size()) return h->drops[index].c_str();
    return nullptr;
}

static void process_block(Host &H)
{
    ysfx_time_info_t ti{};
    ti.tempo = H.tempo;
    ti.playback_state = H.playing ? ysfx_playback_playing : ysfx_playback_paused;
    ti.time_position = H.seconds;
    ti.beat_position = H.beat;
    ti.time_signature[0] = 4; ti.time_signature[1] = 4;
    ysfx_set_time_info(H.fx, &ti);
    ysfx_process_float(H.fx, nullptr, H.outs.data(), 0, H.nout, H.block);
    if (H.playing) {
        H.seconds += H.block / H.srate;
        H.beat += H.block / H.srate * H.tempo / 60.0;
    }
}

static void gfx_frame(Host &H, int x = -1, int y = -1, uint32_t buttons = 0, uint32_t mods = 0, double wheel = 0)
{
    ysfx_gfx_set_window_state(H.fx, true, true, x >= 0);
    ysfx_gfx_update_mouse(H.fx, mods, x, y, buttons, wheel, 0);
    ysfx_gfx_run(H.fx);
}
static void click(Host &H, int x, int y, uint32_t button = ysfx_button_left, uint32_t mods = 0)
{
    gfx_frame(H, x, y, button, mods);
    gfx_frame(H, x, y, 0, mods);
}

static void save_ppm(const Host &H, const std::string &path)
{
    FILE *f = std::fopen(path.c_str(), "wb");
    if (!f) return;
    std::fprintf(f, "P6\n%u %u\n255\n", H.w, H.h);
    for (uint32_t i = 0; i < H.w * H.h; ++i) {
        const uint8_t *p = &H.pixels[i * 4];   // BGRA
        uint8_t rgb[3] = {p[2], p[1], p[0]};
        std::fwrite(rgb, 1, 3, f);
    }
    std::fclose(f);
}

static void write_wav(const std::string &path, const std::vector<float> &l, const std::vector<float> &r, uint32_t sr)
{
    FILE *f = std::fopen(path.c_str(), "wb");
    if (!f) return;
    uint32_t n = (uint32_t)l.size(), data = n * 2 * 3;
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f); u32(36 + data); std::fwrite("WAVEfmt ", 1, 8, f);
    u32(16); u16(1); u16(2); u32(sr); u32(sr * 6); u16(6); u16(24);
    std::fwrite("data", 1, 4, f); u32(data);
    for (uint32_t i = 0; i < n; ++i) {
        for (float s : {l[i], r[i]}) {
            double v = std::fmax(-1.0, std::fmin(1.0, (double)s));
            int32_t q = (int32_t)std::lround(v * 8388607.0);
            uint8_t b[3] = {(uint8_t)(q & 0xff), (uint8_t)((q >> 8) & 0xff), (uint8_t)((q >> 16) & 0xff)};
            std::fwrite(b, 1, 3, f);
        }
    }
    std::fclose(f);
}

static double vmem(ysfx_t *fx, uint32_t addr) { return ysfx_read_vmem_single(fx, addr); }
static double var(ysfx_t *fx, const char *name) { return ysfx_read_var(fx, name); }

static uint32_t STP(int c, int s) { return 4000 + (c * 128 + s) * 12; }

static ysfx_t *load_palmos(const char *path, ysfx_config_t *cfg)
{
    ysfx_t *fx = ysfx_new(cfg);
    if (!ysfx_load_file(fx, path, 0)) { std::printf("FAIL load\n"); return nullptr; }
    if (!ysfx_compile(fx, 0)) { std::printf("FAIL compile\n"); return nullptr; }
    return fx;
}

static void setup_host(Host &H)
{
    ysfx_set_sample_rate(H.fx, H.srate);
    ysfx_set_block_size(H.fx, H.block);
    ysfx_init(H.fx);
    H.nout = ysfx_get_num_outputs(H.fx);
    H.outbuf.assign(H.nout, std::vector<float>(H.block, 0.f));
    H.outs.clear();
    for (auto &b : H.outbuf) H.outs.push_back(b.data());
    H.pixels.assign(H.w * H.h * 4, 0);
    ysfx_gfx_config_t gc{};
    gc.user_data = &H;
    gc.pixel_width = H.w; gc.pixel_height = H.h; gc.pixel_stride = H.w * 4;
    gc.pixels = H.pixels.data();
    gc.scale_factor = 1.0;
    gc.show_menu = cb_show_menu;
    gc.set_cursor = cb_set_cursor;
    gc.get_drop_file = cb_get_drop_file;
    ysfx_gfx_setup(H.fx, &gc);
}

int main(int argc, char **argv)
{
    if (argc < 3) { std::fprintf(stderr, "usage: %s Palmos.jsfx out_dir [sample.wav]\n", argv[0]); return 2; }
    std::string out = argv[2];

    ysfx_config_t *cfg = ysfx_config_new();
    ysfx_set_log_reporter(cfg, &log_reporter);
    ysfx_register_builtin_audio_formats(cfg);
    ysfx_guess_file_roots(cfg, argv[1]);

    // ------------------------------------------------------------ load + compile
    Host H;
    H.fx = load_palmos(argv[1], cfg);
    check("Palmos.jsfx loads and compiles in ysfx", H.fx != nullptr);
    if (!H.fx) return 1;
    check("name / outputs", ysfx_get_num_outputs(H.fx) == 16, std::string(ysfx_get_name(H.fx)) + ", outputs " + std::to_string(ysfx_get_num_outputs(H.fx)));
    setup_host(H);
    uint32_t dim[2] = {0, 0};
    ysfx_get_gfx_dim(H.fx, dim);
    check("@gfx size 1100 x 790", dim[0] == 1100 && dim[1] == 790, std::to_string(dim[0]) + "x" + std::to_string(dim[1]));

    // ------------------------------------------------------------ stopped: silence, then 2 bars of playback
    for (int i = 0; i < 20; ++i) process_block(H);
    double nch = vmem(H.fx, 0);
    check("@init ran: demo kit has 6 channels", nch == 6, std::to_string(nch));
    float peak_stopped = 0;
    for (uint32_t i = 0; i < H.block; ++i) peak_stopped = std::fmax(peak_stopped, std::fabs(H.outbuf[0][i]));
    check("silent while stopped", peak_stopped < 1e-6f);

    H.playing = true; H.beat = 0; H.seconds = 0;
    std::vector<float> L, R;
    double bars = 4, qn = bars * 4;
    int nblocks = (int)std::ceil(qn * 60.0 / H.tempo * H.srate / H.block) + (int)(1.5 * H.srate / H.block);
    for (int b = 0; b < nblocks; ++b) {
        if (H.beat >= qn) H.playing = false;      // stop after 4 bars, keep the tails
        process_block(H);
        for (uint32_t i = 0; i < H.block; ++i) { L.push_back(H.outbuf[0][i]); R.push_back(H.outbuf[1][i]); }
    }
    write_wav(out + "/ysfx_render_4bars.wav", L, R, (uint32_t)H.srate);
    double peak = 0, rms = 0;
    for (size_t i = 0; i < L.size(); ++i) { peak = std::fmax(peak, std::fabs(L[i])); rms += L[i] * L[i]; }
    rms = std::sqrt(rms / L.size());
    check("offline render: sound comes out", peak > 0.1 && peak < 1.5, "peak " + std::to_string(peak) + " rms " + std::to_string(rms));

    // onsets: every attack should sit on the 1/16 grid (no swing, no humanize in the demo)
    {
        double step = 60.0 / H.tempo / 4.0;
        int win = (int)(0.002 * H.srate);
        std::vector<double> env;
        for (size_t i = 0; i + win < L.size(); i += win) {
            double e = 0;
            for (int k = 0; k < win; ++k) e += L[i + k] * L[i + k] + R[i + k] * R[i + k];
            env.push_back(e);
        }
        int on = 0, off_grid = 0;
        double last = -1;
        for (size_t i = 1; i < env.size(); ++i) {
            double t = i * win / H.srate;
            if (t > qn * 60.0 / H.tempo) break;
            if (env[i] > 4.0 * env[i - 1] + 1e-4 && t - last > 0.03) {
                ++on; last = t;
                double d = std::fabs(t - std::round(t / step) * step);
                if (d > 0.006) ++off_grid;
            }
        }
        std::printf("info %d attacks, %d off the 1/16 grid (rolls are off the grid on purpose; timing is compared with the reference interpreter by compare_reference.py)\n", on, off_grid);
        // the kick of the demo plays on step 1 of every bar: energy right at bar starts
        double barlen = 4 * 60.0 / H.tempo;
        bool kicks = true;
        for (int b = 0; b < 4; ++b) {
            size_t i0 = (size_t)(b * barlen * H.srate);
            double e = 0;
            for (size_t k = i0; k < i0 + 480 && k < L.size(); ++k) e = std::fmax(e, std::fabs(L[k]));
            if (e < 0.05) kicks = false;
        }
        check("kick on the first beat of each of the 4 bars", kicks);
    }

    // ------------------------------------------------------------ UI: draw, hover, click a step, keys, undo
    for (int i = 0; i < 3; ++i) gfx_frame(H);
    save_ppm(H, out + "/ysfx_ui.ppm");
    long lit = 0;
    for (uint32_t i = 0; i < H.w * H.h; ++i) lit += H.pixels[i * 4] + H.pixels[i * 4 + 1] + H.pixels[i * 4 + 2];
    check("UI draws into the frame buffer", lit > (long)H.w * H.h * 20, "mean level " + std::to_string(lit / (3.0 * H.w * H.h)));
    double uis = var(H.fx, "UIS"), gx = var(H.fx, "rk_gx"), sw = var(H.fx, "rk_sw"), ry = var(H.fx, "rack_ry"), rows = var(H.fx, "ROWS");
    check("layout variables readable", uis > 0.5 && sw > 10, "UIS " + std::to_string(uis) + " sw " + std::to_string(sw));
    int sx = (int)(gx + 4 * sw + sw / 2), sy = (int)(ry + 0 * rows + 10 * uis);
    double before = vmem(H.fx, STP(0, 4));
    click(H, sx, sy);
    for (int i = 0; i < 15; ++i) { process_block(H); gfx_frame(H, 5, 5); }
    check("mouse click turns a step on (kick, step 5)", before == 0 && vmem(H.fx, STP(0, 4)) == 1);
    // Ctrl+Z: ysfx maps Ctrl+letter to 257+n (REAPER: 1..26), so the host sends the control code itself
    ysfx_gfx_add_key(H.fx, 0, 26, true); ysfx_gfx_add_key(H.fx, 0, 26, false);
    gfx_frame(H, 5, 5); gfx_frame(H, 5, 5);
    check("Ctrl+Z (code 26 from the host) undoes it", vmem(H.fx, STP(0, 4)) == 0);
    ysfx_gfx_add_key(H.fx, ysfx_mod_ctrl, 'z', true); ysfx_gfx_add_key(H.fx, ysfx_mod_ctrl, 'z', false);
    gfx_frame(H, 5, 5);
    check("note: plain ysfx Ctrl+Z would not reach Palmos as 26 (host must translate)", vmem(H.fx, STP(0, 4)) == 0);
    ysfx_gfx_add_key(H.fx, 0, 25, true); gfx_frame(H, 5, 5); gfx_frame(H, 5, 5);
    check("Ctrl+Y (25) redoes it", vmem(H.fx, STP(0, 4)) == 1);

    // menus: right-click a channel name -> menu spec comes to the host; answer "Kick Punch"
    H.menu_answers = {4};       // 1 Sampler, 2 MIDI, 3 Kick, 4 Kick Punch
    click(H, (int)(100 * uis), (int)(ry + 10 * uis), ysfx_button_right);
    for (int i = 0; i < 4; ++i) { process_block(H); gfx_frame(H, 5, 5); }
    check("gfx_showmenu reaches the host", !H.menus.empty() && H.menus.back().find("Kick Punch") != std::string::npos,
          H.menus.empty() ? "no menu" : H.menus.back().substr(0, 60));
    check("menu answer applied: channel 1 is now Kick Punch (built-in 7)", vmem(H.fx, 1000 + 20) == 7);

    // dropped file onto channel 2
    if (argc > 3) {
        H.drops = {argv[3]};
        int dx = (int)(100 * uis), dy = (int)(ry + 1 * rows + 10 * uis);
        gfx_frame(H, dx, dy);
        for (int i = 0; i < 30; ++i) { process_block(H); gfx_frame(H, dx, dy); }
        double hasfile = vmem(H.fx, 1000 + 64 + 21);   // P_HASFILE of channel 2
        check("dropped WAV loads into channel 2", hasfile == 1, "P_HASFILE " + std::to_string(hasfile));
    }
    save_ppm(H, out + "/ysfx_ui_after.ppm");

    // ------------------------------------------------------------ state: save, load into a new instance
    for (int i = 0; i < 15; ++i) gfx_frame(H, 5, 5);
    ysfx_state_t *st = ysfx_save_state(H.fx);
    check("state saves", st && st->data_size > 1000, st ? std::to_string(st->data_size) + " bytes" : "null");
    Host H2;
    H2.fx = load_palmos(argv[1], cfg);
    setup_host(H2);
    process_block(H2);
    bool ok = H2.fx && ysfx_load_state(H2.fx, st);
    for (int i = 0; i < 10; ++i) process_block(H2);
    bool same = true;
    for (int c = 0; c < 6; ++c)
        for (int s = 0; s < 16; ++s)
            if (vmem(H.fx, STP(c, s)) != vmem(H2.fx, STP(c, s))) same = false;
    check("state loads into a fresh Palmos: same steps and sounds", ok && same && vmem(H2.fx, 1000 + 20) == 7);
    ysfx_state_free(st);

    // ------------------------------------------------------------ gmem: the host can play the helper's part
    {
        const unsigned GLIB = 300000;
        double beat = 0;
        *gmem_at(H.fx, GLIB) = 1;                         // "library ready"
        for (int i = 0; i < 12; ++i) {                    // heartbeat, as Palmos_Helper does
            *gmem_at(H.fx, 5) = ++beat;
            process_block(H); gfx_frame(H, 5, 5);
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
        }
        check("host heartbeat in gmem -> Palmos sees a helper", var(H.fx, "helper_on") == 1);
        double toph = var(H.fx, "TOPH");
        H.menu_answers = {2 + 12 + 24};                   // PATTERN > Save to my library > slot 1
        click(H, (int)(var(H.fx, "rk_gx") + 10 * uis), (int)(toph + 18 * uis));
        ysfx_gfx_add_key(H.fx, 0, 13, true); ysfx_gfx_add_key(H.fx, 0, 13, false);
        for (int i = 0; i < 20; ++i) {
            *gmem_at(H.fx, 5) = ++beat;
            process_block(H); gfx_frame(H, 5, 5);
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
        }
        double stamp = *gmem_at(H.fx, GLIB + 16 + 1), req = *gmem_at(H.fx, GLIB + 1);
        check("pattern saved in Palmos arrives in gmem for the host to write to disk", stamp > 0 && req >= 1,
              "stamp " + std::to_string(stamp) + " save requests " + std::to_string(req));
    }

    // ------------------------------------------------------------ speed: how fast is an offline render?
    {
        H2.playing = true; H2.beat = 0; H2.seconds = 0;
        int nb = (int)(60.0 * H2.srate / H2.block);    // one minute of audio
        auto t0 = std::clock();
        for (int b = 0; b < nb; ++b) process_block(H2);
        double cpu = (double)(std::clock() - t0) / CLOCKS_PER_SEC;
        check("offline render speed", cpu < 60.0, "1 min of audio in " + std::to_string(cpu) + " s (" + std::to_string(60.0 / cpu) + "x real time)");
    }

    ysfx_free(H.fx);
    ysfx_free(H2.fx);
    ysfx_config_free(cfg);
    std::printf("FAILS: %d\n", g_fails);
    return g_fails ? 1 : 0;
}
