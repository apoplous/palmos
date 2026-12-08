// Copyright (C) 2026 Dimitris (apoplous.tech)
// SPDX-License-Identifier: GPL-3.0-or-later
// Palmos Standalone - engine (see engine.hpp)
#include "engine.hpp"
#include "wav_writer.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <sstream>

// gmem is not in the public ysfx API: the plugin's gmem block table + the EEL2 allocator
void **get_gmem_address(ysfx_t *fx);
extern "C" double *__NSEEL_RAMAllocGMEM(double ***blocks, unsigned int w);

namespace palmos {

// Palmos memory layout (Palmos.jsfx, @init) used by the host
namespace pm {
const unsigned GLB = 0, G_PAT = 19, G_BARS = 5, G_SONG = 37, G_SONGN = 38, G_MET = 43;
const unsigned PATB = 3880, SONG = 761880, MAXST = 128;
// gmem protocol (Palmos_Helper.lua)
const unsigned GM_REQ = 0, GM_MODE = 1, GM_LEN = 2, GM_NEV = 3, GM_NCH = 4, GM_BEAT = 5, GM_ACK = 6, GM_STANDALONE = 7;
const unsigned EXNAME = 100, EXG = 2000;
const unsigned GLIB = 300000, NLIB = 24, LIBSZ = 30000, LIBH = 35;
}

static void log_to_string(intptr_t ud, ysfx_log_level level, const char *msg)
{
    std::string *s = (std::string *)ud;
    if (s->size() > 20000) s->erase(0, 10000);
    *s += ysfx_log_level_string(level);
    *s += ": ";
    *s += msg;
    *s += "\n";
}

double Engine::gmem_read(ysfx_t *fx, unsigned idx)
{
    double *p = __NSEEL_RAMAllocGMEM((double ***)get_gmem_address(fx), idx);
    return p ? *p : 0.0;
}
void Engine::gmem_write(ysfx_t *fx, unsigned idx, double v)
{
    double *p = __NSEEL_RAMAllocGMEM((double ***)get_gmem_address(fx), idx);
    if (p) *p = v;
}

Engine::Engine()
{
    cfg_ = ysfx_config_new();
    ysfx_set_log_reporter(cfg_, &log_to_string);
    ysfx_set_user_data(cfg_, (intptr_t)&log_);
    ysfx_register_builtin_audio_formats(cfg_);
}

Engine::~Engine()
{
    if (saved_state_) ysfx_state_free(saved_state_);
    if (fx_) ysfx_free(fx_);
    ysfx_config_free(cfg_);
}

bool Engine::make_instance(ysfx_t *&fx, double sr, uint32_t block, std::string &err)
{
    fx = ysfx_new(cfg_);
    if (!ysfx_load_file(fx, jsfx_path_.c_str(), 0)) { err = "cannot read " + jsfx_path_ + "\n" + log_; ysfx_free(fx); fx = nullptr; return false; }
    if (!ysfx_compile(fx, 0)) { err = "Palmos.jsfx does not compile:\n" + log_; ysfx_free(fx); fx = nullptr; return false; }
    ysfx_set_sample_rate(fx, sr);
    ysfx_set_block_size(fx, block);
    ysfx_set_midi_capacity(fx, 1024, true);
    gmem_write(fx, pm::GM_STANDALONE, standalone_ ? 1 : 0);   // before @init / the first block
    ysfx_init(fx);
    return true;
}

// one silent block, so Palmos settles (e.g. takes over tempo / meter) before "saved" is recorded
void Engine::settle()
{
    std::lock_guard<std::mutex> lk(fx_mutex_);
    if (!fx_ || outs_.empty()) return;
    ysfx_time_info_t ti{};
    ti.tempo = tempo_.load(); ti.playback_state = ysfx_playback_paused;
    ti.time_signature[0] = (uint32_t)num_.load(); ti.time_signature[1] = (uint32_t)den_.load();
    ysfx_set_time_info(fx_, &ti);
    ysfx_process_float(fx_, nullptr, outs_.data(), 0, (uint32_t)outs_.size(), std::min<uint32_t>(64, max_block_));
    if (v_tempo_ && *v_tempo_ >= 20) tempo_ = (double)*v_tempo_;
    if (v_num_ && *v_num_ >= 1) num_ = (int)*v_num_;
    if (v_den_ && *v_den_ >= 1) den_ = (int)*v_den_;
}

void Engine::bind_vars()
{
    v_tempo_ = fx_ ? ysfx_find_var(fx_, "eff_tempo") : nullptr;
    v_num_ = fx_ ? ysfx_find_var(fx_, "cur_num") : nullptr;
    v_den_ = fx_ ? ysfx_find_var(fx_, "cur_den") : nullptr;
}

bool Engine::load(const std::string &jsfx_path, const std::string &library_file, std::string &err)
{
    jsfx_path_ = jsfx_path;
    library_file_ = library_file;
    ysfx_guess_file_roots(cfg_, jsfx_path.c_str());
    if (!make_instance(fx_, sr_, max_block_, err)) return false;
    bind_vars();
    outbuf_.assign(ysfx_get_num_outputs(fx_), std::vector<float>(max_block_, 0.f));
    outs_.clear();
    for (auto &b : outbuf_) outs_.push_back(b.data());
    lib_read_file();
    lib_saved_req_ = gmem_read(fx_, pm::GLIB + 1);
    export_ack_ = gmem_read(fx_, pm::GM_REQ);
    settle();
    mark_saved();
    return true;
}

void Engine::set_audio_format(double sample_rate, uint32_t max_block)
{
    std::lock_guard<std::mutex> lk(fx_mutex_);
    max_block_ = std::max<uint32_t>(16, max_block);
    if (fx_ && (sample_rate != sr_ || ysfx_get_block_size(fx_) < max_block_)) {
        // re-run @init at the new rate and give Palmos its state back
        ysfx_state_t *st = ysfx_save_state(fx_);
        ysfx_set_sample_rate(fx_, sample_rate);
        ysfx_set_block_size(fx_, max_block_);
        ysfx_init(fx_);
        if (st) { ysfx_load_state(fx_, st); ysfx_state_free(st); }
    }
    sr_ = sample_rate;
    if (!fx_) return;
    for (auto &b : outbuf_) b.assign(max_block_, 0.f);
    outs_.clear();
    for (auto &b : outbuf_) outs_.push_back(b.data());
}

// ---------------------------------------------------------------- transport
void Engine::play() { if (!playing_.load()) { rewind_ = true; playing_ = true; } }
void Engine::stop() { playing_ = false; beat_ = 0.0; seconds_ = 0.0; }
void Engine::set_tempo(double bpm) { tempo_ = std::min(400.0, std::max(20.0, bpm)); }
void Engine::set_meter(int num, int den)
{
    num_ = std::min(32, std::max(1, num));
    den_ = (den == 2 || den == 4 || den == 8 || den == 16) ? den : 4;
}

void Engine::push_midi(const uint8_t *data, uint32_t size)
{
    if (size == 0 || size > 3) return;
    std::lock_guard<std::mutex> lk(midi_mutex_);
    if (midi_bytes_.size() > 4096) return;
    midi_bytes_.push_back((uint8_t)size);
    midi_bytes_.insert(midi_bytes_.end(), data, data + size);
}

void Engine::process(float *left, float *right, uint32_t frames)
{
    std::unique_lock<std::mutex> lk(fx_mutex_, std::try_to_lock);
    if (!lk.owns_lock() || !fx_) {
        std::fill(left, left + frames, 0.f);
        std::fill(right, right + frames, 0.f);
        return;
    }
    // keyboard MIDI goes in at the start of the next block
    std::vector<uint8_t> midi;
    {
        std::lock_guard<std::mutex> ml(midi_mutex_);
        midi.swap(midi_bytes_);
    }
    float pk = 0.f;
    uint32_t done = 0;
    while (done < frames) {
        uint32_t n = std::min(frames - done, max_block_);
        if (rewind_.exchange(false)) { beat_ = 0.0; seconds_ = 0.0; }
        bool playing = playing_.load();
        ysfx_time_info_t ti{};
        ti.tempo = tempo_.load();
        ti.playback_state = playing ? ysfx_playback_playing : ysfx_playback_paused;
        ti.time_position = seconds_.load();
        ti.beat_position = beat_.load();
        ti.time_signature[0] = (uint32_t)num_.load();
        ti.time_signature[1] = (uint32_t)den_.load();
        ysfx_set_time_info(fx_, &ti);
        for (size_t i = 0; i < midi.size();) {
            ysfx_midi_event_t ev{};
            ev.bus = 0; ev.offset = 0; ev.size = midi[i]; ev.data = &midi[i + 1];
            ysfx_send_midi(fx_, &ev);
            i += 1 + midi[i];
        }
        midi.clear();
        ysfx_process_float(fx_, nullptr, outs_.data(), 0, (uint32_t)outs_.size(), n);
        // follow Palmos' own tempo and meter
        if (v_tempo_ && *v_tempo_ >= 20) tempo_ = (double)*v_tempo_;
        if (v_num_ && *v_num_ >= 1) num_ = (int)*v_num_;
        if (v_den_ && *v_den_ >= 1) den_ = (int)*v_den_;
        ysfx_midi_event_t out_ev;
        while (ysfx_receive_midi(fx_, &out_ev)) {}   // MIDI out channels: nowhere to go in the standalone (yet)
        for (uint32_t i = 0; i < n; ++i) {
            float l = 0.f, r = 0.f;
            for (size_t o = 0; o + 1 < outs_.size(); o += 2) { l += outs_[o][i]; r += outs_[o + 1][i]; }
            left[done + i] = l; right[done + i] = r;
            pk = std::max(pk, std::max(std::fabs(l), std::fabs(r)));
        }
        if (playing) {
            seconds_ = seconds_.load() + n / sr_;
            beat_ = beat_.load() + n / sr_ * tempo_.load() / 60.0;
        }
        done += n;
    }
    peak_ = std::max(pk, peak_.load() * 0.9f);
}

// ---------------------------------------------------------------- helper role
void Engine::helper_tick()
{
    if (!fx_) return;
    heartbeat_ += 1;
    gmem_write(fx_, pm::GM_BEAT, heartbeat_);
    // pattern library: Palmos asks for a save by bumping the request counter
    double lreq = gmem_read(fx_, pm::GLIB + 1);
    if (lreq != lib_saved_req_) {
        lib_saved_req_ = lreq;
        lib_write_file();
        gmem_write(fx_, pm::GLIB + 2, lreq);
    }
}

bool Engine::take_midi_export(MidiExport &ex)
{
    if (!fx_) return false;
    double req = gmem_read(fx_, pm::GM_REQ);
    if (req <= 0 || req == export_ack_) return false;
    export_ack_ = req;
    gmem_write(fx_, pm::GM_ACK, req);
    ex = MidiExport();
    ex.mode = (int)gmem_read(fx_, pm::GM_MODE);
    ex.length_qn = gmem_read(fx_, pm::GM_LEN);
    if (ex.length_qn <= 0) ex.length_qn = 4;
    ex.tempo = ysfx_read_var(fx_, "eff_tempo");
    if (ex.tempo <= 0) ex.tempo = tempo_.load();
    ex.num = (int)ysfx_read_var(fx_, "cur_num");
    ex.den = (int)ysfx_read_var(fx_, "cur_den");
    if (ex.num <= 0) ex.num = 4;
    if (ex.den <= 0) ex.den = 4;
    int nch = (int)gmem_read(fx_, pm::GM_NCH);
    for (int c = 0; c < nch; ++c) {
        std::string s;
        for (int j = 0; j < 39; ++j) {
            int ch = (int)gmem_read(fx_, pm::EXNAME + c * 40 + j);
            if (ch <= 0) break;
            s += (char)(ch % 256);
        }
        if (s.empty()) s = "Channel " + std::to_string(c + 1);
        ex.names.push_back(s);
    }
    int n = (int)gmem_read(fx_, pm::GM_NEV);
    for (int i = 0; i < n; ++i) {
        unsigned b = pm::EXG + i * 8;
        MidiEvent e;
        e.type = (int)gmem_read(fx_, b);
        e.qn = gmem_read(fx_, b + 1);
        e.len = gmem_read(fx_, b + 2);
        e.ch = (int)gmem_read(fx_, b + 3) & 15;
        e.d1 = (int)gmem_read(fx_, b + 4);
        e.d2 = (int)gmem_read(fx_, b + 5);
        e.pch = (int)gmem_read(fx_, b + 6);
        ex.events.push_back(e);
    }
    return true;
}

// Standard MIDI file: 960 PPQ; mode 1 = format 1 with a tempo track + one track, mode 2 = one track per channel
bool Engine::write_midi_file(const MidiExport &ex, const std::string &path, std::string &err)
{
    const int PPQ = 960;
    struct Raw { long tick; int order; std::vector<uint8_t> bytes; };
    auto vlq = [](std::vector<uint8_t> &out, uint32_t v) {
        uint8_t buf[5]; int n = 0;
        buf[n++] = v & 0x7f;
        while (v >>= 7) buf[n++] = 0x80 | (v & 0x7f);
        while (n) out.push_back(buf[--n]);
    };
    auto track_chunk = [&](std::vector<Raw> ev, const std::string &name, long end_tick) {
        std::stable_sort(ev.begin(), ev.end(), [](const Raw &a, const Raw &b) { return a.tick != b.tick ? a.tick < b.tick : a.order < b.order; });
        std::vector<uint8_t> d;
        if (!name.empty()) {
            vlq(d, 0); d.push_back(0xff); d.push_back(0x03); vlq(d, (uint32_t)name.size());
            d.insert(d.end(), name.begin(), name.end());
        }
        long t = 0;
        for (auto &e : ev) { vlq(d, (uint32_t)std::max(0L, e.tick - t)); t = std::max(t, e.tick); d.insert(d.end(), e.bytes.begin(), e.bytes.end()); }
        vlq(d, (uint32_t)std::max(0L, end_tick - t)); d.push_back(0xff); d.push_back(0x2f); d.push_back(0x00);
        std::vector<uint8_t> chunk = {'M', 'T', 'r', 'k'};
        uint32_t n = (uint32_t)d.size();
        chunk.push_back(n >> 24); chunk.push_back(n >> 16); chunk.push_back(n >> 8); chunk.push_back(n);
        chunk.insert(chunk.end(), d.begin(), d.end());
        return chunk;
    };
    auto tick = [&](double qn) { return (long)std::lround(qn * PPQ); };
    auto events_for = [&](int pch) {
        std::vector<Raw> v;
        for (auto &e : ex.events) {
            if (pch >= 0 && e.pch != pch) continue;
            if (e.type == 0) {
                int vel = std::min(127, std::max(1, e.d2));
                v.push_back({tick(e.qn), 1, {(uint8_t)(0x90 | e.ch), (uint8_t)(e.d1 & 127), (uint8_t)vel}});
                v.push_back({std::max(tick(e.qn) + 1, tick(e.qn + e.len)), 0, {(uint8_t)(0x80 | e.ch), (uint8_t)(e.d1 & 127), 0}});
            } else if (e.type == 1) {
                v.push_back({tick(e.qn), 1, {(uint8_t)(0xB0 | e.ch), (uint8_t)(e.d1 & 127), (uint8_t)(e.d2 & 127)}});
            } else if (e.type == 2) {
                v.push_back({tick(e.qn), 1, {(uint8_t)(0xE0 | e.ch), (uint8_t)(e.d1 % 128), (uint8_t)((e.d1 / 128) & 127)}});
            }
        }
        return v;
    };
    long end_tick = tick(ex.length_qn);
    std::vector<std::vector<uint8_t>> tracks;
    {   // tempo track
        std::vector<Raw> t;
        uint32_t us = (uint32_t)std::lround(60000000.0 / std::max(1.0, ex.tempo));
        t.push_back({0, 0, {0xff, 0x51, 0x03, (uint8_t)(us >> 16), (uint8_t)(us >> 8), (uint8_t)us}});
        int dd = 0; for (int d = ex.den; d > 1; d >>= 1) ++dd;
        t.push_back({0, 0, {0xff, 0x58, 0x04, (uint8_t)ex.num, (uint8_t)dd, 24, 8}});
        tracks.push_back(track_chunk(t, "Palmos", end_tick));
    }
    if (ex.mode == 2) {
        for (size_t c = 0; c < ex.names.size(); ++c) {
            auto ev = events_for((int)c);
            if (!ev.empty()) tracks.push_back(track_chunk(ev, "Palmos - " + ex.names[c], end_tick));
        }
    } else {
        tracks.push_back(track_chunk(events_for(-1), ex.mode == 1 ? "Palmos pattern" : "Palmos", end_tick));
    }
    std::ofstream f(std::filesystem::u8path(path), std::ios::binary);
    if (!f) { err = "cannot write " + path; return false; }
    uint8_t hdr[14] = {'M', 'T', 'h', 'd', 0, 0, 0, 6, 0, 1, (uint8_t)(tracks.size() >> 8), (uint8_t)tracks.size(), PPQ >> 8, PPQ & 0xff};
    f.write((const char *)hdr, 14);
    for (auto &t : tracks) f.write((const char *)t.data(), (std::streamsize)t.size());
    return (bool)f;
}

bool Engine::typing_in_palmos()
{
    if (!fx_) return false;
    return ysfx_read_var(fx_, "ed_id") > 0 || ysfx_read_var(fx_, "ren_c") >= 0 || ysfx_read_var(fx_, "lib_ent") > 0;
}

// ---------------------------------------------------------------- pattern library file (same format as Palmos_Helper)
void Engine::lib_read_file()
{
    using namespace pm;
    for (unsigned i = 0; i < NLIB; ++i)
        for (unsigned k = 0; k < LIBH; ++k) gmem_write(fx_, GLIB + 16 + i * LIBSZ + k, 0);
    if (!library_file_.empty()) {
        std::ifstream f(std::filesystem::u8path(library_file_));
        std::string line;
        while (std::getline(f, line)) {
            std::istringstream ss(line);
            std::string kw; unsigned idx;
            if (!(ss >> kw >> idx) || kw != "slot" || idx >= NLIB) continue;
            unsigned g = GLIB + 16 + idx * LIBSZ, k = 0;
            double v;
            while (k < LIBSZ && ss >> v) gmem_write(fx_, g + k++, v);
        }
    }
    gmem_write(fx_, GLIB, library_file_.empty() ? 0 : 1);
}

bool Engine::lib_write_file()
{
    using namespace pm;
    if (library_file_.empty()) return false;
    std::string tmp = library_file_ + ".tmp";
    {
        std::ofstream f(std::filesystem::u8path(tmp));
        if (!f) return false;
        f << "# Palmos pattern library - written by Palmos Standalone / Palmos_Helper, do not edit\n";
        char buf[64];
        for (unsigned i = 0; i < NLIB; ++i) {
            unsigned g = GLIB + 16 + i * LIBSZ;
            if (gmem_read(fx_, g + 1) <= 0) continue;
            unsigned n = LIBH + (unsigned)std::max(0.0, std::min((double)(LIBSZ - LIBH), std::floor(gmem_read(fx_, g + 2))));
            f << "slot " << i;
            for (unsigned k = 0; k < n; ++k) { std::snprintf(buf, sizeof buf, " %.15g", gmem_read(fx_, g + k)); f << buf; }
            f << "\n";
        }
    }
    std::error_code ec;
    std::filesystem::rename(std::filesystem::u8path(tmp), std::filesystem::u8path(library_file_), ec);
    return !ec;
}

// ---------------------------------------------------------------- project files
// .palmos = "PALMOSPRJ1\n", tempo, num, den, slider count, (index, value) pairs, data size, Palmos @serialize data
bool Engine::save_project(const std::string &path, std::string &err)
{
    // @serialize runs next to the audio thread, as in REAPER: no lock needed
    ysfx_state_t *st = ysfx_save_state(fx_);
    if (!st) { err = "Palmos did not return its state"; return false; }
    std::ofstream f(std::filesystem::u8path(path), std::ios::binary);
    bool ok = (bool)f;
    if (ok) {
        f << "PALMOSPRJ1\n";
        double hdr[3] = {tempo_.load(), (double)num_.load(), (double)den_.load()};
        f.write((const char *)hdr, sizeof hdr);
        uint32_t n = st->slider_count;
        f.write((const char *)&n, 4);
        for (uint32_t i = 0; i < n; ++i) {
            f.write((const char *)&st->sliders[i].index, 4);
            f.write((const char *)&st->sliders[i].value, sizeof(ysfx_real));
        }
        uint64_t sz = st->data_size;
        f.write((const char *)&sz, 8);
        f.write((const char *)st->data, (std::streamsize)sz);
        ok = (bool)f;
    }
    if (!ok) err = "cannot write " + path;
    ysfx_state_free(st);
    if (ok) mark_saved();
    return ok;
}

bool Engine::load_project(const std::string &path, std::string &err)
{
    std::ifstream f(std::filesystem::u8path(path), std::ios::binary);
    std::string magic;
    if (!f || !std::getline(f, magic) || magic != "PALMOSPRJ1") { err = path + " is not a Palmos project"; return false; }
    double hdr[3];
    uint32_t n = 0;
    f.read((char *)hdr, sizeof hdr);
    f.read((char *)&n, 4);
    if (!f || n > 4096) { err = "damaged project file"; return false; }
    std::vector<ysfx_state_slider_t> sl(n);
    for (uint32_t i = 0; i < n; ++i) {
        f.read((char *)&sl[i].index, 4);
        f.read((char *)&sl[i].value, sizeof(ysfx_real));
    }
    uint64_t sz = 0;
    f.read((char *)&sz, 8);
    if (!f || sz > (1ull << 31)) { err = "damaged project file"; return false; }
    std::vector<uint8_t> data(sz);
    f.read((char *)data.data(), (std::streamsize)sz);
    if (!f) { err = "damaged project file"; return false; }
    ysfx_state_t st{};
    st.sliders = sl.data(); st.slider_count = n;
    st.data = data.data(); st.data_size = sz;
    stop();
    bool ok;
    { std::lock_guard<std::mutex> lk(fx_mutex_); ok = ysfx_load_state(fx_, &st); }
    if (!ok) { err = "Palmos could not load the project"; return false; }
    set_tempo(hdr[0]);
    set_meter((int)hdr[1], (int)hdr[2]);
    settle();
    mark_saved();
    return true;
}

bool Engine::new_project(std::string &err)
{
    stop();
    ysfx_t *nfx = nullptr;
    if (!make_instance(nfx, sr_, max_block_, err)) return false;
    {
        std::lock_guard<std::mutex> lk(fx_mutex_);
        std::swap(fx_, nfx);
        bind_vars();
    }
    ysfx_free(nfx);   // the gfx config is set again by the UI (it owns the frame buffer)
    lib_read_file();
    settle();
    mark_saved();
    return true;
}

void Engine::mark_saved()
{
    if (saved_state_) ysfx_state_free(saved_state_);
    saved_state_ = fx_ ? ysfx_save_state(fx_) : nullptr;
}

bool Engine::modified()
{
    if (!fx_ || !saved_state_) return false;
    ysfx_state_t *now = ysfx_save_state(fx_);
    bool same = now && now->data_size == saved_state_->data_size && std::memcmp(now->data, saved_state_->data, now->data_size) == 0;
    if (now) ysfx_state_free(now);
    return !same;
}

// ---------------------------------------------------------------- lengths
double Engine::pattern_length_qn()
{
    double l = ysfx_read_var(fx_, "pat_len");
    if (l <= 0) l = ysfx_read_var(fx_, "bars_eff") * ysfx_read_var(fx_, "bar_qn");
    return l > 0 ? l : 4;
}
bool Engine::song_mode_on() { return vmem(pm::GLB + pm::G_SONG) > 0 && vmem(pm::GLB + pm::G_SONGN) > 0; }
double Engine::song_length_qn()
{
    using namespace pm;
    int n = (int)vmem(GLB + G_SONGN);
    double bar_qn = ysfx_read_var(fx_, "bar_qn"), spb = std::max(1.0, ysfx_read_var(fx_, "spb"));
    double cur = vmem(GLB + G_PAT), ln = 0;
    for (int i = 0; i < n; ++i) {
        int e = (int)vmem(SONG + i);
        int pt = e & 7, rp = ((e / 8) & 15) + 1;
        double bars = (pt == (int)cur ? vmem(GLB + G_BARS) : vmem(PATB + pt));
        bars = std::max(1.0, std::min(bars, std::floor(MAXST / spb)));
        ln += rp * bars * bar_qn;
    }
    return ln;
}

// ---------------------------------------------------------------- offline audio export
bool Engine::render(const RenderOptions &opt, const std::string &path, std::function<bool(double)> progress, std::string &err)
{
    ysfx_state_t *st;
    double len_qn, tempo;
    bool song = opt.song && song_mode_on();
    st = ysfx_save_state(fx_);
    len_qn = song ? song_length_qn() : pattern_length_qn() * std::max(1, opt.repeats);
    tempo = ysfx_read_var(fx_, "eff_tempo");
    if (!st) { err = "Palmos did not return its state"; return false; }
    if (tempo <= 0) tempo = tempo_.load();
    const uint32_t block = 512;
    ysfx_t *ofx = nullptr;
    if (!make_instance(ofx, opt.sample_rate, block, err)) { ysfx_state_free(st); return false; }
    // a pattern export must not follow the song: switch song mode off in the copy
    // (Palmos @serialize starts with ser_ver, then the 48 globals; G_SONG is global 37; values are float32 LE)
    if (!song && st->data_size >= 4 * (1 + 48)) {
        float zero = 0.f;
        std::memcpy(st->data + 4 * (1 + pm::G_SONG), &zero, 4);
    }
    // the metronome (Palmos 0.9, global 43) is never part of an exported file
    if (st->data_size >= 4 * (1 + 48)) {
        float zero = 0.f;
        std::memcpy(st->data + 4 * (1 + pm::G_MET), &zero, 4);
    }
    bool ok = ysfx_load_state(ofx, st);
    ysfx_state_free(st);
    if (!ok) { err = "could not copy the project into the renderer"; ysfx_free(ofx); return false; }
    uint32_t nout = ysfx_get_num_outputs(ofx);
    std::vector<std::vector<float>> ob(nout, std::vector<float>(block));
    std::vector<float *> op;
    for (auto &b : ob) op.push_back(b.data());

    // let Palmos load its samples before playing (sample loading happens in @block)
    ysfx_time_info_t ti{};
    ti.tempo = tempo; ti.time_signature[0] = (uint32_t)num_.load(); ti.time_signature[1] = (uint32_t)den_.load();
    ti.playback_state = ysfx_playback_paused;
    for (int i = 0; i < 300; ++i) {
        ysfx_set_time_info(ofx, &ti);
        ysfx_process_float(ofx, nullptr, op.data(), 0, nout, block);
    }

    const double play_s = len_qn * 60.0 / tempo;
    const double total_s = play_s + std::max(0.0, opt.tail_seconds);
    const uint64_t total = (uint64_t)std::ceil(total_s * opt.sample_rate);
    std::vector<WavWriter> files(opt.stems ? nout / 2 : 1);
    std::vector<std::string> names;
    if (opt.stems) {
        std::string base = path;
        if (base.size() > 4 && (base.substr(base.size() - 4) == ".wav" || base.substr(base.size() - 4) == ".WAV")) base.resize(base.size() - 4);
        for (size_t i = 0; i < files.size(); ++i) names.push_back(base + (i == 0 ? "_Main" : "_Out" + std::to_string(i + 1)) + ".wav");
    } else names.push_back(path);
    for (size_t i = 0; i < files.size(); ++i)
        if (!files[i].open(names[i], (uint32_t)opt.sample_rate, 2, opt.bits)) { err = "cannot write " + names[i]; ysfx_free(ofx); return false; }
    std::vector<bool> used(files.size(), false);

    uint64_t done = 0;
    double beat = 0, secs = 0;
    std::vector<float> il(block * 2);
    bool cancelled = false;
    while (done < total) {
        uint32_t n = (uint32_t)std::min<uint64_t>(block, total - done);
        bool playing = secs < play_s;
        ti.playback_state = playing ? ysfx_playback_playing : ysfx_playback_paused;
        ti.beat_position = beat; ti.time_position = secs;
        ysfx_set_time_info(ofx, &ti);
        ysfx_process_float(ofx, nullptr, op.data(), 0, nout, n);
        ysfx_midi_event_t mev;
        while (ysfx_receive_midi(ofx, &mev)) {}
        if (opt.stems) {
            for (size_t p = 0; p < files.size(); ++p) {
                for (uint32_t i = 0; i < n; ++i) {
                    il[2 * i] = ob[2 * p][i]; il[2 * i + 1] = ob[2 * p + 1][i];
                    if (il[2 * i] != 0.f || il[2 * i + 1] != 0.f) used[p] = true;
                }
                files[p].write(il.data(), n);
            }
        } else {
            for (uint32_t i = 0; i < n; ++i) {
                float l = 0, r = 0;
                for (uint32_t o = 0; o + 1 < nout; o += 2) { l += ob[o][i]; r += ob[o + 1][i]; }
                il[2 * i] = l; il[2 * i + 1] = r;
            }
            files[0].write(il.data(), n);
        }
        done += n;
        if (playing) { secs += n / opt.sample_rate; beat += n / opt.sample_rate * tempo / 60.0; }
        else secs += n / opt.sample_rate;
        if (progress && (done % (block * 64) < block) && !progress((double)done / total)) { cancelled = true; break; }
    }
    for (auto &f : files) f.close();
    ysfx_free(ofx);
    if (cancelled) {
        for (auto &nm : names) { std::error_code ec; std::filesystem::remove(std::filesystem::u8path(nm), ec); }
        err = "cancelled";
        return false;
    }
    if (opt.stems)   // drop silent stems (outputs no channel is routed to)
        for (size_t p = 1; p < files.size(); ++p) if (!used[p]) { std::error_code ec; std::filesystem::remove(std::filesystem::u8path(names[p]), ec); }
    if (progress) progress(1.0);
    return true;
}

} // namespace palmos
