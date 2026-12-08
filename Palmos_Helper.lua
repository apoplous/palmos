-- Palmos helper  v0.4.0  (apoplous.tech)
--
-- Runs in the background and does two jobs for the Palmos plugin:
--  1. EXPORT: writes the current Palmos pattern (or song) to the timeline as MIDI, at the edit cursor:
--       mode 1: one MIDI item on the selected track (a new track if none is selected)
--       mode 2: one new track per Palmos channel, named after the channel
--  2. PATTERN LIBRARY: keeps "My library" (PATTERN menu) in a file, so every project shares it:
--       <REAPER resource folder>/Data/Palmos/library.txt
--
-- Replaces Palmos_MIDI_Export (v0.3.0 and older): remove that action and load this one.
--
-- Copyright (C) 2026 Dimitris (apoplous.tech)
-- SPDX-License-Identifier: GPL-3.0-or-later
-- Install: Actions > Show action list > New action > Load ReaScript... > pick this file.
-- Run it once per REAPER session (or add it to a toolbar: it shows as "on" while running).
-- Run it again to stop it.

local NS = "PalmosExport"
local EXG, EXNAME = 2000, 100
local GLIB, NLIB, LIBSZ, LIBH = 300000, 24, 30000, 35
local LIBDIR = reaper.GetResourcePath() .. "/Data/Palmos"
local LIBFILE = LIBDIR .. "/library.txt"

reaper.gmem_attach(NS)

local function read_name(c)
  local t = {}
  for j = 0, 38 do
    local ch = math.floor(reaper.gmem_read(EXNAME + c * 40 + j))
    if ch <= 0 then break end
    t[#t + 1] = string.char(ch % 256)
  end
  local s = table.concat(t)
  if s == "" then s = "Channel " .. (c + 1) end
  return s
end

local function read_events()
  local n = math.floor(reaper.gmem_read(3))
  local ev = {}
  for i = 0, n - 1 do
    local b = EXG + i * 8
    ev[#ev + 1] = {
      typ = math.floor(reaper.gmem_read(b)),
      st  = reaper.gmem_read(b + 1),
      len = reaper.gmem_read(b + 2),
      ch  = math.floor(reaper.gmem_read(b + 3)),
      d1  = math.floor(reaper.gmem_read(b + 4)),
      d2  = math.floor(reaper.gmem_read(b + 5)),
      pc  = math.floor(reaper.gmem_read(b + 6)),
    }
  end
  return ev
end

local function fill_take(take, ev, qn0, only_pc)
  for _, e in ipairs(ev) do
    if only_pc == nil or e.pc == only_pc then
      local ppq = reaper.MIDI_GetPPQPosFromProjQN(take, qn0 + e.st)
      if e.typ == 0 then
        local ppq_end = reaper.MIDI_GetPPQPosFromProjQN(take, qn0 + e.st + e.len)
        reaper.MIDI_InsertNote(take, false, false, ppq, ppq_end, e.ch, e.d1, e.d2, true)
      elseif e.typ == 1 then
        reaper.MIDI_InsertCC(take, false, false, ppq, 0xB0, e.ch, e.d1, e.d2)
      elseif e.typ == 2 then
        reaper.MIDI_InsertCC(take, false, false, ppq, 0xE0, e.ch, e.d1 % 128, math.floor(e.d1 / 128))
      end
    end
  end
  reaper.MIDI_Sort(take)
end

local function new_item(track, t0, t1, name)
  local item = reaper.CreateNewMIDIItemInProj(track, t0, t1, false)
  local take = reaper.GetActiveTake(item)
  if name then reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true) end
  return item, take
end

local function do_export(req)
  local mode = math.floor(reaper.gmem_read(1))
  local plen = reaper.gmem_read(2)
  local nch = math.floor(reaper.gmem_read(4))
  local ev = read_events()
  if plen <= 0 then plen = 4 end

  reaper.Undo_BeginBlock()
  reaper.PreventUIRefresh(1)
  local t0 = reaper.GetCursorPosition()
  local qn0 = reaper.TimeMap2_timeToQN(0, t0)
  local t1 = reaper.TimeMap2_QNToTime(0, qn0 + plen)
  local sel = reaper.GetSelectedTrack(0, 0)

  if mode == 2 then
    local used = {}
    for _, e in ipairs(ev) do used[e.pc] = true end
    local idx = sel and math.floor(reaper.GetMediaTrackInfo_Value(sel, "IP_TRACKNUMBER")) or reaper.CountTracks(0)
    for c = 0, nch - 1 do
      if used[c] then
        reaper.InsertTrackAtIndex(idx, true)
        local tr = reaper.GetTrack(0, idx)
        idx = idx + 1
        local name = read_name(c)
        reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Palmos - " .. name, true)
        local _, take = new_item(tr, t0, t1, "Palmos - " .. name)
        fill_take(take, ev, qn0, c)
      end
    end
  else
    local tr = sel
    if not tr then
      local idx = reaper.CountTracks(0)
      reaper.InsertTrackAtIndex(idx, true)
      tr = reaper.GetTrack(0, idx)
      reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Palmos MIDI", true)
    end
    local _, take = new_item(tr, t0, t1, "Palmos pattern")
    fill_take(take, ev, qn0, nil)
  end

  reaper.PreventUIRefresh(-1)
  reaper.UpdateArrange()
  reaper.Undo_EndBlock("Palmos: export pattern to MIDI", -1)
  reaper.gmem_write(6, req)
end

-- ---------------------------------------------------------------- pattern library on disk
-- one line per slot: "slot <index> <value> <value> ..." (the slot record exactly as Palmos keeps it)
local function lib_gslot(i) return GLIB + 16 + i * LIBSZ end

local function lib_read_file()
  for i = 0, NLIB - 1 do
    local g = lib_gslot(i)
    for k = 0, LIBH - 1 do reaper.gmem_write(g + k, 0) end
  end
  local f = io.open(LIBFILE, "r")
  if f then
    for line in f:lines() do
      local idx, rest = line:match("^slot%s+(%d+)%s+(.*)$")
      idx = tonumber(idx)
      if idx and idx >= 0 and idx < NLIB then
        local g, k = lib_gslot(idx), 0
        for v in rest:gmatch("%S+") do
          if k >= LIBSZ then break end
          reaper.gmem_write(g + k, tonumber(v) or 0)
          k = k + 1
        end
      end
    end
    f:close()
  end
  reaper.gmem_write(GLIB, 1)                 -- library ready: plugins may sync now
end

local function lib_write_file()
  reaper.RecursiveCreateDirectory(LIBDIR, 0)
  local tmp = LIBFILE .. ".tmp"
  local f = io.open(tmp, "w")
  if not f then return false end
  f:write("# Palmos pattern library - written by the Palmos helper, do not edit\n")
  for i = 0, NLIB - 1 do
    local g = lib_gslot(i)
    if reaper.gmem_read(g + 1) > 0 then
      local n = LIBH + math.max(0, math.min(LIBSZ - LIBH, math.floor(reaper.gmem_read(g + 2))))
      local t = {}
      for k = 0, n - 1 do t[#t + 1] = string.format("%.15g", reaper.gmem_read(g + k)) end
      f:write("slot ", i, " ", table.concat(t, " "), "\n")
    end
  end
  f:close()
  os.remove(LIBFILE)
  return os.rename(tmp, LIBFILE)
end

lib_read_file()
local lib_saved = reaper.gmem_read(GLIB + 1)

-- toolbar toggle state
local _, _, sec, cmd = reaper.get_action_context()
reaper.SetToggleCommandState(sec, cmd, 1)
reaper.RefreshToolbar2(sec, cmd)

local beat = 1
local function loop()
  beat = beat + 1
  reaper.gmem_write(5, beat)
  local req = reaper.gmem_read(0)
  if req > 0 and req ~= reaper.gmem_read(6) then
    do_export(req)
  end
  local lreq = reaper.gmem_read(GLIB + 1)
  if lreq ~= lib_saved then
    lib_saved = lreq
    lib_write_file()
    reaper.gmem_write(GLIB + 2, lreq)
  end
  reaper.defer(loop)
end

reaper.atexit(function()
  reaper.gmem_write(5, 0)
  reaper.gmem_write(GLIB, 0)
  reaper.SetToggleCommandState(sec, cmd, 0)
  reaper.RefreshToolbar2(sec, cmd)
end)

loop()
