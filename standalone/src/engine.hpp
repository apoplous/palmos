// Copyright (C) 2026 Dimitris (apoplous.tech)
// SPDX-License-Identifier: GPL-3.0-or-later
// Palmos Standalone - engine: runs Palmos.jsfx with ysfx and plays the role REAPER and Palmos_Helper play.
// Portable C++ (no Windows code): transport, audio processing, MIDI input, project files,
// gmem helper protocol (heartbeat, MIDI export, pattern library file) and offline audio export.
#pragma once
#include "ysfx.h"
#include <atomic>
#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

namespace palmos {

struct MidiEvent { double qn, len; int type, ch, d1, d2, pch; };   // type 0 note, 1 CC, 2 pitch bend
struct MidiExport {
    int mode = 1;                 // 1 / 3: one track, 2 / 4: one track per Palmos channel (3, 4 = song)
    double length_qn = 4;
    double tempo = 140;
    int num = 4, den = 4;
    std::vector<MidiEvent> events;
    std::vector<std::string> names;  // Palmos channel names
};

struct RenderOptions {
    bool song = false;            // the song (song mode) instead of the current pattern
    int repeats = 1;              // pattern: how many times
    double tail_seconds = 2.0;    // keep rendering after the end (reverb / delay tails)
    bool stems = false;           // one file per Palmos output pair (Out 1 = main)
    double sample_rate = 48000;
    int bits = 24;                // 16 or 24
};

class Engine {
public:
    Engine();
    ~Engine();

    // --- setup -----------------------------------------------------------------------------
    // jsfx_path: Palmos.jsfx on disk; library_file: where "My library" is kept (empty: no library file)
    bool load(const std::string &jsfx_path, const std::string &library_file, std::string &err);
    void set_audio_format(double sample_rate, uint32_t max_block);
    ysfx_t *fx() { return fx_; }
    // standalone mode (default): Palmos keeps its own tempo and meter (no PROJECT / OWN switches)
    void set_standalone_mode(bool on) { standalone_ = on; }
    const std::string &last_log() const { return log_; }

    // --- transport (any thread) ------------------------------------------------------------
    // tempo and meter belong to Palmos (its TEMPO / METER boxes); the engine follows them.
    // set_tempo / set_meter only matter for projects that still follow the host (they are adopted once)
    void play();
    void stop();                  // stops and returns to the start
    void toggle() { is_playing() ? stop() : play(); }
    bool is_playing() const { return playing_.load(); }
    void set_tempo(double bpm);
    double tempo() const { return tempo_.load(); }
    void set_meter(int num, int den);
    int meter_num() const { return num_.load(); }
    int meter_den() const { return den_.load(); }
    double position_qn() const { return beat_.load(); }

    // --- audio thread ----------------------------------------------------------------------
    // renders `frames` stereo frames; all 8 Palmos output pairs are mixed into L / R
    void process(float *left, float *right, uint32_t frames);
    // MIDI from a keyboard (any thread; delivered at the next block)
    void push_midi(const uint8_t *data, uint32_t size);
    float peak_level() const { return peak_.load(); }

    // --- UI thread -------------------------------------------------------------------------
    // call ~10 times a second: heartbeat, pattern library file, MIDI export requests
    void helper_tick();
    // a MIDI export the user asked for in Palmos (EXPORT button); true once per request
    bool take_midi_export(MidiExport &out);
    static bool write_midi_file(const MidiExport &ex, const std::string &path, std::string &err);
    bool typing_in_palmos();      // Palmos has a text box open (space must go to it)

    // --- project files (.palmos) -----------------------------------------------------------
    bool save_project(const std::string &path, std::string &err);
    bool load_project(const std::string &path, std::string &err);
    bool new_project(std::string &err);
    bool modified();              // changed since the last save / load
    void mark_saved();

    // --- offline audio export --------------------------------------------------------------
    // writes path (or path_Out1.wav ... with stems); progress(0..1) returns false to cancel
    bool render(const RenderOptions &opt, const std::string &path, std::function<bool(double)> progress, std::string &err);
    double pattern_length_qn();   // current pattern
    double song_length_qn();      // 0 if no song
    bool song_mode_on();

    // gmem access (shared by every Palmos in this program)
    static double gmem_read(ysfx_t *fx, unsigned idx);
    static void gmem_write(ysfx_t *fx, unsigned idx, double v);

private:
    bool make_instance(ysfx_t *&fx, double sr, uint32_t block, std::string &err);
    void lib_read_file();
    bool lib_write_file();
    double vmem(unsigned addr) { return ysfx_read_vmem_single(fx_, addr); }
    void bind_vars();
    void settle();
    bool standalone_ = true;
    ysfx_real *v_tempo_ = nullptr, *v_num_ = nullptr, *v_den_ = nullptr;

    ysfx_config_t *cfg_ = nullptr;
    ysfx_t *fx_ = nullptr;
    std::string jsfx_path_, library_file_, log_;
    std::mutex fx_mutex_;                    // process vs state load
    double sr_ = 48000;
    uint32_t max_block_ = 1024;
    std::vector<std::vector<float>> outbuf_;
    std::vector<float *> outs_;

    std::atomic<bool> playing_{false}, rewind_{false};
    std::atomic<double> tempo_{140.0}, beat_{0.0}, seconds_{0.0};
    std::atomic<int> num_{4}, den_{4};
    std::atomic<float> peak_{0.f};

    std::mutex midi_mutex_;
    std::vector<uint8_t> midi_bytes_;        // pending: [size, bytes...]

    double heartbeat_ = 1;
    double lib_saved_req_ = 0;
    double export_ack_ = 0;
    ysfx_state_t *saved_state_ = nullptr;    // to tell "modified"
};

} // namespace palmos
