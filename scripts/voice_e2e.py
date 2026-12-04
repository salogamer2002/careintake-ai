#!/usr/bin/env python3
"""Real end-to-end VOICE test of Ava — no phone needed.

Opens a Vapi websocket call (the same STT → LLM → TTS pipeline as a phone call), speaks to Ava with
macOS `say`, listens to her real ElevenLabs audio, and answers based on what she actually said
(read live from our API's transcript). Measures the response gap a caller would hear after every
turn and records the whole conversation to a WAV file.

Usage: VAPI_API_KEY=... VAPI_ASSISTANT_ID=... BACKEND_URL=... API_KEY=... python scripts/voice_e2e.py out.wav
"""
from __future__ import annotations

import array
import asyncio
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import wave

import httpx
import websockets

SR, FRAME = 16000, 640  # 16 kHz, 20 ms of 16-bit mono
TICK = 0.02
VAPI = "https://api.vapi.ai"
KEY, AID = os.environ["VAPI_API_KEY"], os.environ["VAPI_ASSISTANT_ID"]
BACKEND, API_KEY = os.environ["BACKEND_URL"].rstrip("/"), os.environ["API_KEY"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "voice_e2e.wav"


def tts(text: str) -> bytes:
    """Caller voice: macOS `say` → 16 kHz 16-bit PCM."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "u.wav")
        subprocess.run(["say", "-v", "Samantha", "-r", "185", "-o", path, "--file-format=WAVE", "--data-format=LEI16@16000", text], check=True)
        with wave.open(path) as w:
            return w.readframes(w.getnframes())


def rms(chunk: bytes) -> float:
    a = array.array("h", chunk)
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


class Caller:
    """Scripted-but-reactive patient: picks the reply from Ava's latest words."""

    def __init__(self):
        self.phone_tries = 0
        self.readbacks = 0
        self.appt_asked = False
        self.booked = False
        self.done = False

    def reply(self, ava: str) -> str:
        t = ava.lower()
        if any(k in t for k in ("is all of that correct", "is that all correct", "is everything correct", "does that all sound right", "is that correct")) and ("elm" in t or "brooks" in t or "b-r-o" in t or "seven five" in t):
            self.readbacks += 1
            return "Oh wait, actually the ZIP is seven five two zero two." if self.readbacks == 1 else "Yep, register it."
        if "booked" in t or "you're scheduled" in t or "you are scheduled" in t or "see you" in t:
            self.booked = True
            self.done = True
            return "Perfect, thank you so much. Bye!"
        if "appointment" in t and not self.appt_asked:
            self.appt_asked = True
            return "Sure, a morning would be great."
        if self.appt_asked and not self.booked and any(k in t for k in (" a.m", " am ", "morning", "o'clock", "with dr", "with doctor")):
            return "The first one works for me."
        if "anything else" in t:
            self.done = True
            return "No, that's everything. Thanks, bye!"
        if "spell" in t:
            return "Sure. B, R, O, O, K, S. Brooks."
        if "phone" in t or "number" in t or "digit" in t:
            self.phone_tries += 1
            return "Four six nine, five five five, zero one two." if self.phone_tries == 1 else "Oh sorry. Four six nine, five five five, zero one two three."
        if "address" in t or "where do you live" in t:
            return "Twelve Elm Street, Dallas, Texas, seven five two zero one."
        if "sex" in t or "gender" in t:
            return "Male."
        if "birth" in t or "born" in t:
            return "August ninth, nineteen eighty-eight."
        if any(k in t for k in ("insurance", "emergency", "email", "add any")):
            return "No, that's fine, thanks."
        if "name" in t:
            return "Hi, I'm Daniel Brooks."
        if "all set" in t:
            return "Great, thank you!"
        return "Sorry, could you say that again?"


async def latest_agent_line(call_id: str, seen: int, client: httpx.AsyncClient, deadline: float) -> tuple[str, int]:
    """Agent text spoken since the caller's last turn, from our API's live transcript (conversation-update)."""
    text, n = "", seen
    while time.time() < deadline:
        r = await client.get(f"{BACKEND}/calls/{call_id}", headers={"X-API-Key": API_KEY})
        tr = (r.json().get("data") or {}).get("transcript") or []
        if len(tr) > seen and tr[-1]["role"] == "agent":
            text = " ".join(m["text"] for m in tr[seen:] if m["role"] == "agent")
            return text, len(tr)
        await asyncio.sleep(0.3)
    return text, n


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{VAPI}/call", headers={"Authorization": f"Bearer {KEY}"}, json={
            "assistantId": AID,
            "transport": {"provider": "vapi.websocket", "audioFormat": {"format": "pcm_s16le", "container": "raw", "sampleRate": SR}},
        })
        call = r.json()
        if "transport" not in call:
            sys.exit(f"could not start call: {call}")
        call_id, url = call["id"], call["transport"]["websocketCallUrl"]
        print(f"call {call_id}")

        inbuf = bytearray()
        track_in, track_out = bytearray(), bytearray()
        caller = Caller()
        log: list[tuple[str, str, float | None]] = []
        state = {"speaking_until": 0.0, "ava_spoke": False, "utt_end": None, "gap": None}

        async with websockets.connect(url, max_size=None) as ws:
            async def receiver():
                async for msg in ws:
                    if isinstance(msg, bytes):
                        inbuf.extend(msg)

            recv_task = asyncio.create_task(receiver())
            pending: bytearray = bytearray()
            seen = 0
            fetch: asyncio.Task | None = None
            t0 = time.time()
            next_tick = time.time()
            try:
                while time.time() - t0 < 230:
                    # ---- real-time clock: play Ava's audio at 1x, send our audio at 1x
                    next_tick += TICK
                    await asyncio.sleep(max(0, next_tick - time.time()))
                    chunk = bytes(inbuf[:FRAME]); del inbuf[:FRAME]
                    chunk = chunk.ljust(FRAME, b"\0")
                    track_in.extend(chunk)
                    now = time.time()
                    if rms(chunk) > 350:
                        if not state["ava_spoke"] and state["utt_end"] is not None:
                            state["gap"] = now - state["utt_end"]
                        state["ava_spoke"] = True
                        state["speaking_until"] = now
                    out = bytes(pending[:FRAME]); del pending[:FRAME]
                    out = out.ljust(FRAME, b"\0")
                    track_out.extend(out)
                    try:
                        await ws.send(out)
                    except websockets.ConnectionClosed:
                        print("(Ava ended the call)")
                        break
                    if not pending and state["utt_end"] is None and log and log[-1][0] == "caller":
                        state["utt_end"] = now  # caller just finished speaking

                    # ---- our turn: Ava spoke and has been quiet for 1.5 s. Fetch her words in the
                    # background so the 20 ms audio clock never stalls (a stalled stream = dead air for Vapi).
                    if state["ava_spoke"] and not pending and now - state["speaking_until"] > 1.5 and fetch is None:
                        fetch = asyncio.create_task(latest_agent_line(call_id, seen, client, time.time() + 4))
                    if fetch is not None and fetch.done():
                        ava, new_seen = fetch.result()
                        fetch = None
                        if not ava or now - state["speaking_until"] < 1.5:
                            continue  # nothing new yet, or Ava started talking again: re-check later
                        seen = new_seen
                        log.append(("ava", ava, state["gap"]))
                        gap = f"  [{state['gap']:.2f}s after caller]" if state["gap"] is not None else ""
                        print(f"AVA   : {ava}{gap}")
                        if caller.done:
                            break
                        say = caller.reply(ava)
                        print(f"CALLER: {say}")
                        log.append(("caller", say, None))
                        pending.extend(await asyncio.to_thread(tts, say))
                        state.update(ava_spoke=False, utt_end=None, gap=None)
                # let Ava say goodbye, then hang up
                end = time.time() + 6
                while time.time() < end and ws.state.name == "OPEN":
                    await asyncio.sleep(TICK)
                    chunk = bytes(inbuf[:FRAME]); del inbuf[:FRAME]
                    track_in.extend(chunk.ljust(FRAME, b"\0")); track_out.extend(b"\0" * FRAME)
                    try:
                        await ws.send(b"\0" * FRAME)
                    except websockets.ConnectionClosed:
                        break
            finally:
                recv_task.cancel()
                try:
                    await ws.send(json.dumps({"type": "end-call"}))
                except Exception:
                    pass

        # ---- mix both sides into one WAV a human can listen to
        n = min(len(track_in), len(track_out)) // 2
        a, b = array.array("h", track_in[: n * 2]), array.array("h", track_out[: n * 2])
        mix = array.array("h", (max(-32768, min(32767, x + y)) for x, y in zip(a, b)))
        with wave.open(OUT, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mix.tobytes())
        with wave.open(OUT.replace(".wav", "-ava.wav"), "wb") as w:  # Ava-only track, for checking stream smoothness
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(track_in))

        gaps = [g for role, _, g in log if role == "ava" and g is not None]
        print(f"\nturns: {sum(1 for r in log if r[0] == 'caller')}  ·  response gap after caller: "
              + (f"avg {sum(gaps)/len(gaps):.2f}s, min {min(gaps):.2f}s, max {max(gaps):.2f}s" if gaps else "n/a"))
        print(f"recording: {OUT}  ·  call id: {call_id}")


if __name__ == "__main__":
    asyncio.run(main())
