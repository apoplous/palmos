// Copyright (C) 2026 Dimitris (apoplous.tech)
// SPDX-License-Identifier: GPL-3.0-or-later
// Minimal WAV writer: 16 / 24-bit PCM, interleaved float input, header patched on close.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <string>
#include <vector>

namespace palmos {

class WavWriter {
public:
    ~WavWriter() { close(); }
    bool open(const std::string &path, uint32_t rate, uint16_t channels, int bits)
    {
        close();
#ifdef _WIN32
        f_ = _wfopen(std::filesystem::u8path(path).wstring().c_str(), L"wb");
#else
        f_ = std::fopen(path.c_str(), "wb");
#endif
        if (!f_) return false;
        rate_ = rate; ch_ = channels; bytes_ = (bits == 16 ? 2 : 3); frames_ = 0;
        header(0);
        return true;
    }
    void write(const float *interleaved, uint32_t frames)
    {
        if (!f_) return;
        buf_.resize((size_t)frames * ch_ * bytes_);
        uint8_t *p = buf_.data();
        for (uint32_t i = 0; i < frames * ch_; ++i) {
            double v = interleaved[i];
            v = v > 1.0 ? 1.0 : (v < -1.0 ? -1.0 : v);
            if (bytes_ == 2) {
                int32_t q = (int32_t)std::lround(v * 32767.0);
                *p++ = (uint8_t)(q & 0xff); *p++ = (uint8_t)((q >> 8) & 0xff);
            } else {
                int32_t q = (int32_t)std::lround(v * 8388607.0);
                *p++ = (uint8_t)(q & 0xff); *p++ = (uint8_t)((q >> 8) & 0xff); *p++ = (uint8_t)((q >> 16) & 0xff);
            }
        }
        std::fwrite(buf_.data(), 1, buf_.size(), f_);
        frames_ += frames;
    }
    void close()
    {
        if (!f_) return;
        std::fseek(f_, 0, SEEK_SET);
        header((uint32_t)(frames_ * ch_ * bytes_));
        std::fclose(f_);
        f_ = nullptr;
    }
private:
    void header(uint32_t data)
    {
        auto u32 = [&](uint32_t v) { uint8_t b[4] = {(uint8_t)v, (uint8_t)(v >> 8), (uint8_t)(v >> 16), (uint8_t)(v >> 24)}; std::fwrite(b, 1, 4, f_); };
        auto u16 = [&](uint16_t v) { uint8_t b[2] = {(uint8_t)v, (uint8_t)(v >> 8)}; std::fwrite(b, 1, 2, f_); };
        std::fwrite("RIFF", 1, 4, f_); u32(36 + data); std::fwrite("WAVEfmt ", 1, 8, f_);
        u32(16); u16(1); u16(ch_); u32(rate_); u32(rate_ * ch_ * bytes_); u16((uint16_t)(ch_ * bytes_)); u16((uint16_t)(bytes_ * 8));
        std::fwrite("data", 1, 4, f_); u32(data);
    }
    FILE *f_ = nullptr;
    uint32_t rate_ = 48000;
    uint16_t ch_ = 2;
    int bytes_ = 3;
    uint64_t frames_ = 0;
    std::vector<uint8_t> buf_;
};

} // namespace palmos
