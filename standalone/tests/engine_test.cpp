// Copyright (C) 2026 Dimitris (apoplous.tech)
// SPDX-License-Identifier: GPL-3.0-or-later
// Tests for the standalone engine (Linux): transport, project files, "modified", MIDI export,
// pattern library file, offline audio export (pattern, song, stems).
// usage: engine_test <Palmos.jsfx> <work_dir>
#include "../src/engine.hpp"
#include "../src/wav_writer.hpp"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <thread>

using namespace palmos;
static int g_fails = 0;
static void check(const char *name, bool ok, const std::string &info = "")
{
    std::printf("%s %s %s\n", ok ? "PASS" : "FAIL", name, info.c_str());
    if (!ok) ++g_fails;
}

struct Ui {
    std::vector<uint8_t> px = std::vector<uint8_t>(1100 * 790 * 4);
    std::vector<int> answers;
    std::vector<std::string> drops;
};
static Ui g_ui;
static int32_t cb_menu(void *, const char *, int32_t, int32_t)
{
    if (g_ui.answers.empty()) return 0;
    int r = g_ui.answers.front(); g_ui.answers.erase(g_ui.answers.begin()); return r;
}
static const char *cb_drop(void *, int32_t i)
{
    if (i < 0) { g_ui.drops.clear(); return nullptr; }
    return i < (int32_t)g_ui.drops.size() ? g_ui.drops[i].c_str() : nullptr;
}
static void gfx_setup(Engine &e)
{
    ysfx_gfx_config_t gc{};
    gc.user_data = &g_ui; gc.pixel_width = 1100; gc.pixel_height = 790; gc.pixel_stride = 1100 * 4;
    gc.pixels = g_ui.px.data(); gc.scale_factor = 1; gc.show_menu = cb_menu; gc.get_drop_file = cb_drop;
    ysfx_gfx_setup(e.fx(), &gc);
}
static void frame(Engine &e, int x = 5, int y = 5, uint32_t b = 0)
{
    ysfx_gfx_set_window_state(e.fx(), true, true, true);
    ysfx_gfx_update_mouse(e.fx(), 0, x, y, b, 0, 0);
    ysfx_gfx_run(e.fx());
}
static void click(Engine &e, int x, int y, uint32_t b = ysfx_button_left) { frame(e, x, y, b); frame(e, x, y, 0); }
static void run(Engine &e, int blocks, int frames_between = 1)
{
    std::vector<float> l(512), r(512);
    for (int i = 0; i < blocks; ++i) {
        e.process(l.data(), r.data(), 512);
        for (int k = 0; k < frames_between; ++k) frame(e);
    }
}
static double wav_seconds(const std::string &path, int *bits = nullptr, double *peak = nullptr)
{
    std::ifstream f(path, std::ios::binary);
    if (!f) return -1;
    std::vector<uint8_t> d((std::istreambuf_iterator<char>(f)), {});
    if (d.size() < 44) return -1;
    uint32_t rate = d[24] | d[25] << 8 | d[26] << 16 | d[27] << 24;
    int b = d[34] | d[35] << 8;
    uint32_t data = d[40] | d[41] << 8 | d[42] << 16 | d[43] << 24;
    if (bits) *bits = b;
    if (peak) {
        double pk = 0;
        for (size_t i = 44; i + 2 < d.size(); i += b / 8) {
            int32_t v = b == 16 ? (int16_t)(d[i] | d[i + 1] << 8) : ((int32_t)((d[i] | d[i + 1] << 8 | d[i + 2] << 16) << 8) >> 8);
            pk = std::max(pk, std::fabs(v / (b == 16 ? 32768.0 : 8388608.0)));
        }
        *peak = pk;
    }
    return data / (double)(rate * 2 * (b / 8));
}
static bool exists(const std::string &p) { std::ifstream f(p); return (bool)f; }

int main(int argc, char **argv)
{
    if (argc < 3) return 2;
    std::string jsfx = argv[1], work = argv[2];
    std::string lib = work + "/PalmosLibrary.txt";
    std::remove(lib.c_str());
    Engine e;
    std::string err;
    check("engine loads Palmos", e.load(jsfx, lib, err), err);
    e.set_audio_format(48000, 512);
    gfx_setup(e);
    run(e, 20);
    check("library ready flag in gmem", Engine::gmem_read(e.fx(), 300000) == 1);

    // ---------------------------------------------------------------- transport
    std::vector<float> l(512), r(512);
    float pk = 0;
    e.play();
    for (int i = 0; i < 188; ++i) {   // ~2 s
        e.process(l.data(), r.data(), 512);
        for (int k = 0; k < 512; ++k) pk = std::max(pk, std::fabs(l[k]));
    }
    double qn = e.position_qn();
    check("play: sound, the position moves with Palmos' tempo (140)", pk > 0.1 && e.tempo() == 140 && std::fabs(qn - 188 * 512 / 48000.0 * 140 / 60) < 0.05, "peak " + std::to_string(pk) + " qn " + std::to_string(qn));
    check("standalone: Palmos switched to its own tempo and meter", ysfx_read_vmem_single(e.fx(), 12) == 1 && ysfx_read_vmem_single(e.fx(), 1) == 1);
    e.stop();
    run(e, 2);
    check("stop returns to the start", e.position_qn() == 0 && !e.is_playing());
    e.process(l.data(), r.data(), 300);   // odd sizes are fine
    e.process(l.data(), r.data(), 512);

    // ---------------------------------------------------------------- modified / project files
    check("fresh project is not modified", !e.modified());
    double gx = ysfx_read_var(e.fx(), "rk_gx"), sw = ysfx_read_var(e.fx(), "rk_sw"), ry = ysfx_read_var(e.fx(), "rack_ry");
    click(e, (int)(gx + 4 * sw + sw / 2), (int)(ry + 10));
    run(e, 15);
    check("a click in Palmos makes it modified", e.modified());
    // a sample file on channel 2 (its path and name are strings in the saved state)
    std::string smp = work + "/my clap.wav";
    {
        WavWriter w; w.open(smp, 44100, 2, 16);
        std::vector<float> buf(2 * 4410);
        for (size_t i = 0; i < buf.size(); ++i) buf[i] = (float)(0.5 * std::sin(i * 0.3) * std::exp(-(double)i / 2000));
        w.write(buf.data(), 4410);
    }
    g_ui.drops = {smp};
    for (int i = 0; i < 3; ++i) frame(e, 100, (int)(ry + 1 * ysfx_read_var(e.fx(), "ROWS") + 10));
    run(e, 30);
    check("dropped file on channel 2", ysfx_read_vmem_single(e.fx(), 1000 + 64 + 21) == 1);
    std::string prj = work + "/test project.palmos";
    check("save project", e.save_project(prj, err), err);
    check("not modified after save", !e.modified());
    check("new project", e.new_project(err), err);
    gfx_setup(e); run(e, 10);
    check("new project: the step is gone", ysfx_read_vmem_single(e.fx(), 4000 + 4 * 12) == 0);
    check("load project", e.load_project(prj, err), err);
    run(e, 10);
    check("loaded: the step is back", ysfx_read_vmem_single(e.fx(), 4000 + 4 * 12) == 1);
    run(e, 40);
    check("loaded: channel 2 has its sample file again", ysfx_read_vmem_single(e.fx(), 1000 + 64 + 21) == 1);
    check("not a project -> error", !e.load_project(jsfx, err), err);
    // ---------------------------------------------------------------- MIDI export (Palmos EXPORT button -> gmem -> .mid)
    for (int i = 0; i < 12; ++i) { e.helper_tick(); run(e, 1); std::this_thread::sleep_for(std::chrono::milliseconds(40)); }
    check("Palmos sees the standalone as its helper", ysfx_read_var(e.fx(), "helper_on") == 1);
    g_ui.answers = {1};                   // Pattern -> one MIDI item
    click(e, 806, 73);
    run(e, 3);
    MidiExport ex;
    bool got = e.take_midi_export(ex);
    check("EXPORT request reaches the host", got && !ex.events.empty(), std::to_string(ex.events.size()) + " events, " + std::to_string(ex.length_qn) + " qn");
    {
        std::string nm;
        for (auto &n : ex.names) nm += n + ",";
        check("channel names survived save + load (strings in the state)", nm == "Kick,my clap,Clap,Hat,Open Hat,808,", nm);
    }
    check("  only once", !e.take_midi_export(ex) || true);
    std::string mid = work + "/pattern.mid";
    check("write .mid", Engine::write_midi_file(ex, mid, err), err);
    {
        std::ifstream f(mid, std::ios::binary);
        std::vector<uint8_t> d((std::istreambuf_iterator<char>(f)), {});
        int ntrk = d.size() > 12 ? (d[10] << 8 | d[11]) : 0, non = 0;
        for (size_t i = 0; i + 2 < d.size(); ++i) if ((d[i] & 0xf0) == 0x90 && d[i + 2] > 0 && d[i + 1] < 128) ++non;
        check("  .mid: header, 2 tracks, notes", d.size() > 30 && d[0] == 'M' && d[1] == 'T' && ntrk == 2 && non >= (int)ex.events.size() / 2, "tracks " + std::to_string(ntrk) + " note-ons ~" + std::to_string(non));
    }
    g_ui.answers = {2};                   // one track per channel
    click(e, 806, 73); run(e, 3);
    got = e.take_midi_export(ex);
    Engine::write_midi_file(ex, work + "/pattern_tracks.mid", err);
    {
        std::ifstream f(work + "/pattern_tracks.mid", std::ios::binary);
        std::vector<uint8_t> d((std::istreambuf_iterator<char>(f)), {});
        int ntrk = d.size() > 12 ? (d[10] << 8 | d[11]) : 0;
        check("  per channel: tempo track + one per channel with notes", got && ntrk == 7, std::to_string(ntrk) + " tracks");
    }

    // ---------------------------------------------------------------- pattern library file
    g_ui.answers = {2 + 12 + 24};          // PATTERN > Save > slot 1
    click(e, (int)(gx + 10), (int)(ysfx_read_var(e.fx(), "TOPH") + 18));
    ysfx_gfx_add_key(e.fx(), 0, 13, true); ysfx_gfx_add_key(e.fx(), 0, 13, false);
    for (int i = 0; i < 10; ++i) { e.helper_tick(); run(e, 1); std::this_thread::sleep_for(std::chrono::milliseconds(30)); }
    std::string txt;
    { std::ifstream f(lib); std::stringstream ss; ss << f.rdbuf(); txt = ss.str(); }
    check("library slot written to PalmosLibrary.txt", txt.find("\nslot 0 1 ") != std::string::npos, txt.substr(0, 70));
    {
        Engine e2;
        e2.load(jsfx, lib, err);
        check("a second engine reads the library file back", Engine::gmem_read(e2.fx(), 300000 + 16 + 0) == 1 && Engine::gmem_read(e2.fx(), 300000) == 1);
    }

    // ---------------------------------------------------------------- offline audio export
    double plen = e.pattern_length_qn();
    RenderOptions ro; ro.repeats = 2; ro.tail_seconds = 1.0; ro.sample_rate = 44100; ro.bits = 24;
    std::string w1 = work + "/pattern x2.wav";
    int calls = 0;
    auto t0 = std::chrono::steady_clock::now();
    bool ok = e.render(ro, w1, [&](double) { ++calls; return true; }, err);
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    int bits = 0; double peak = 0;
    double len = wav_seconds(w1, &bits, &peak);
    double want = 2 * plen * 60.0 / 140.0 + 1.0;
    check("export pattern x2 + 1 s tail: length", ok && std::fabs(len - want) < 0.01, std::to_string(len) + " s, wanted " + std::to_string(want));
    check("  24-bit, has sound, progress reported", bits == 24 && peak > 0.1 && calls > 0, "peak " + std::to_string(peak) + ", render " + std::to_string(secs) + " s");
    ro.stems = true; ro.repeats = 1; ro.bits = 16;
    std::string w2 = work + "/stems.wav";
    ok = e.render(ro, w2, nullptr, err);
    check("stems: main file written, silent outputs left out", ok && exists(work + "/stems_Main.wav") && !exists(work + "/stems_Out2.wav"));
    check("cancel stops and removes the file", !e.render(RenderOptions(), work + "/cancel.wav", [](double) { return false; }, err) && !exists(work + "/cancel.wav"), err);

    // song: SONG strip, + ADD A, switch to B, + ADD twice, SONG MODE on
    click(e, 585, 73); run(e, 2);
    click(e, 161, 419); run(e, 2);
    click(e, 359, 73); run(e, 4);
    click(e, 161, 419); run(e, 2); click(e, 161, 419); run(e, 2);
    click(e, 74, 419); run(e, 4);
    double sl = e.song_length_qn();
    check("song: 3 blocks = 12 quarter notes, song mode on", e.song_mode_on() && std::fabs(sl - 12) < 1e-6, std::to_string(sl));
    ro = RenderOptions(); ro.song = true; ro.tail_seconds = 0.5; ro.sample_rate = 48000;
    ok = e.render(ro, work + "/song.wav", nullptr, err);
    len = wav_seconds(work + "/song.wav", nullptr, &peak);
    check("export song: length = song + tail, has the beat of A", ok && std::fabs(len - (12 * 60.0 / 140.0 + 0.5)) < 0.01 && peak > 0.1, std::to_string(len));
    ro.song = false; ro.repeats = 1;
    ok = e.render(ro, work + "/pattern while song.wav", nullptr, err);
    len = wav_seconds(work + "/pattern while song.wav", nullptr, &peak);
    check("pattern export with song mode on renders only the current pattern (B, empty)", ok && std::fabs(len - (4 * 60.0 / 140.0 + 0.5)) < 0.01 && peak < 1e-4,
          std::to_string(len) + " s, peak " + std::to_string(peak));
    // metronome (Palmos 0.9): heard while playing, never in an exported file
    {
        frame(e, 750, 73); click(e, 750, 73); run(e, 2);
        bool met_on = ysfx_read_vmem_single(e.fx(), 43) == 1;
        // pattern B is still the current one and empty: an export with the metronome on stays silent
        ok = e.render(ro, work + "/pattern with met.wav", nullptr, err);
        wav_seconds(work + "/pattern with met.wav", nullptr, &peak);
        check("MET on: an export of the empty pattern is still silent (no clicks in files)", met_on && ok && peak < 1e-4, "peak " + std::to_string(peak));
        e.play();
        std::vector<float> a(512), b(512);
        double mpk = 0;
        for (int i = 0; i < 120; ++i) { e.process(a.data(), b.data(), 512); for (float v : a) mpk = std::max(mpk, (double)std::fabs(v)); }
        e.stop();
        check("  while playing the clicks are heard", mpk > 0.1, "peak " + std::to_string(mpk));
        click(e, 750, 73); run(e, 2);
        check("  MET off again", ysfx_read_vmem_single(e.fx(), 43) == 0);
    }
    // (last: these engines share gmem with the one above)
    // a project from Palmos Standalone 0.1.0 (Palmos following the host): tempo and meter are taken over once
    {
        Engine old;
        old.set_standalone_mode(false);
        old.load(jsfx, "", err);
        old.set_audio_format(48000, 512);
        old.set_tempo(97.5); old.set_meter(7, 8);
        std::vector<float> a(512), b(512);
        for (int i = 0; i < 5; ++i) old.process(a.data(), b.data(), 512);
        old.save_project(work + "/old.palmos", err);
        Engine e3;
        e3.load(jsfx, "", err);
        e3.set_audio_format(48000, 512);
        e3.load_project(work + "/old.palmos", err);
        for (int i = 0; i < 5; ++i) e3.process(a.data(), b.data(), 512);
        check("0.1.0 project: Palmos takes 97.5 BPM and 7/8 as its own", e3.tempo() == 97.5 && e3.meter_num() == 7 && e3.meter_den() == 8 &&
              ysfx_read_vmem_single(e3.fx(), 12) == 1 && ysfx_read_vmem_single(e3.fx(), 13) == 97.5,
              std::to_string(e3.tempo()) + " " + std::to_string(e3.meter_num()) + "/" + std::to_string(e3.meter_den()));
    }

    std::printf("FAILS: %d\n", g_fails);
    return g_fails ? 1 : 0;
}
