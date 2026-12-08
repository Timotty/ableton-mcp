"""convert_audio_to_midi: Live's 'Convert Harmony/Melody/Drums to New MIDI Track'."""
import sys
import types

import pytest

from tests.test_remote_script_bridge import _load_script_module, make_instance


class AudioClip:
    is_audio_clip = True
    is_midi_clip = False
    name = "Loop"


class MidiClip:
    is_audio_clip = False
    is_midi_clip = True
    name = "Notes"


@pytest.fixture
def setup(monkeypatch):
    rs = _load_script_module()
    inst = make_instance(rs)
    audio, midi = AudioClip(), MidiClip()
    track = types.SimpleNamespace(
        name="Audio",
        clip_slots=[types.SimpleNamespace(has_clip=True, clip=audio),
                    types.SimpleNamespace(has_clip=True, clip=midi)],
        arrangement_clips=[audio],
    )
    song = types.SimpleNamespace(tracks=[track, types.SimpleNamespace(name="Other")])
    inst._song = song
    calls = []

    def audio_to_midi_clip(s, clip, conversion_type):
        calls.append((clip, conversion_type))
        # Live inserts the new MIDI track right after the source track.
        s.tracks.insert(1, types.SimpleNamespace(name="1-Harmony"))

    conversions = types.SimpleNamespace(
        AudioToMidiType=types.SimpleNamespace(harmony_to_midi=0, melody_to_midi=1, drums_to_midi=2),
        audio_to_midi_clip=audio_to_midi_clip,
        is_convertible_to_midi=lambda s, clip: True,
    )
    monkeypatch.setitem(sys.modules, "Live", types.SimpleNamespace(Conversions=conversions))
    params = {"track_index": 0, "location": "session", "clip_index": 0}
    return rs, inst, song, audio, calls, conversions, params


@pytest.mark.parametrize("kind,value", [("harmony", 0), ("melody", 1), ("drums", 2)])
def test_converts_with_matching_type_and_reports_new_track(setup, kind, value):
    rs, inst, song, audio, calls, conversions, params = setup
    result = inst._cmd_convert_audio_to_midi(dict(params, kind=kind))
    assert calls == [(audio, value)]
    assert result == {"kind": kind, "new_track_index": 1, "new_track_name": "1-Harmony"}


def test_arrangement_clip_is_addressable(setup):
    rs, inst, song, audio, calls, conversions, params = setup
    inst._cmd_convert_audio_to_midi(dict(params, location="arrangement", kind="drums"))
    assert calls == [(audio, 2)]


def test_dispatch_registered_as_mutating_structure_command(setup):
    rs, inst, song, audio, calls, conversions, params = setup
    assert "convert_audio_to_midi" in rs.SCRIPT_CAPABILITIES
    assert "convert_audio_to_midi" in rs.SAFETY_COMMANDS["structure"]
    assert inst._is_mutating_command("convert_audio_to_midi")
    response = inst._execute_command({"type": "convert_audio_to_midi",
                                      "params": dict(params, kind="melody")})
    assert response["status"] == "success", response
    assert response["result"]["new_track_index"] == 1


@pytest.mark.parametrize("change,match", [
    ({"kind": "bass"}, "kind must be"),
    ({"kind": "harmony", "clip_index": 1}, "not an audio clip"),
    ({"kind": "harmony", "location": None}, "explicit location"),
])
def test_invalid_requests_never_convert(setup, change, match):
    rs, inst, song, audio, calls, conversions, params = setup
    with pytest.raises(ValueError, match=match):
        inst._cmd_convert_audio_to_midi(dict(params, **change))
    assert calls == []


def test_inconvertible_clip_refused(setup):
    rs, inst, song, audio, calls, conversions, params = setup
    conversions.is_convertible_to_midi = lambda s, clip: False
    with pytest.raises(ValueError, match="cannot be converted"):
        inst._cmd_convert_audio_to_midi(dict(params, kind="harmony"))
    assert calls == []


def test_host_without_conversions_api(setup, monkeypatch):
    rs, inst, song, audio, calls, conversions, params = setup
    monkeypatch.setitem(sys.modules, "Live", types.SimpleNamespace())
    with pytest.raises(ValueError, match="unsupported on this host"):
        inst._cmd_convert_audio_to_midi(dict(params, kind="harmony"))


def test_stale_clip_identity_refused(setup):
    rs, inst, song, audio, calls, conversions, params = setup
    with pytest.raises(rs.CommandFailure):
        inst._cmd_convert_audio_to_midi(dict(params, kind="harmony", clip_id="stale"))
    assert calls == []
