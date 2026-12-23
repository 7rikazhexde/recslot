"""Cropping and resizing videos with ffmpeg: crop values and presets, alignment for the NVIDIA
decoder, the GPU and legacy commands, the fallback between them, output names, config.toml, and
the crop and resize commands. ffmpeg and ffprobe are faked.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from recslot import cli
from recslot.config import ConfigError, parse_config
from recslot.crop import (
    CropError,
    CropJob,
    Cropper,
    CropRect,
    DetectedCrop,
    NoCropFoundError,
    OutsideVideoError,
    VideoInfo,
    align_crop_for_nvdec,
    gpu_command,
    legacy_command,
    mac_command,
    mac_legacy_command,
    parse_crop,
    plan_outputs,
    resized_size,
    resolve_crop,
    videotoolbox_quality,
)
from recslot.settings import dump_toml, read_raw, save_crop_preset

FHD = VideoInfo("av1", 1920, 1080)


def value_after(command: list[str], flag: str) -> str:
    return command[command.index(flag) + 1]


# ------------------------------------------------------------------- parsing


@pytest.mark.parametrize("text", ["912:509:44:314", "crop=912:509:44:314", " 912:509:44:314 "])
def test_parse_crop(text: str) -> None:
    """Checks: crop values as W:H:X:Y, with "crop=" before, and with spaces around.
    Expected: the same rectangle each time.
    """
    assert parse_crop(text) == CropRect(912, 509, 44, 314)


@pytest.mark.parametrize("text", ["912:509:44", "a:b:c:d", "0:509:44:314", "912:509:-1:0"])
def test_parse_crop_rejects(text: str) -> None:
    """Checks: three parts, letters, a zero width and a negative offset.
    Expected: CropError for each.
    """
    with pytest.raises(CropError):
        parse_crop(text)


@pytest.mark.lang("en")  # the message is checked in English
def test_resolve_crop_prefers_presets() -> None:
    """Checks: a preset name, a crop value, and an unknown name.
    Expected: the preset's rectangle, the value's rectangle, and CropError naming the unknown preset
        and the known ones.
    Notes: checked in English.
    """
    presets = {"ip": CropRect(826, 462, 0, 665)}
    assert resolve_crop("ip", presets) == CropRect(826, 462, 0, 665)
    assert resolve_crop("10:10:0:0", presets) == CropRect(10, 10, 0, 0)
    with pytest.raises(CropError, match=r"unknown crop preset 'pd'.*ip"):
        resolve_crop("pd", presets)


# ----------------------------------------------------------------- alignment


def test_align_moves_left_and_top_to_multiples_of_four() -> None:
    """Checks: aligning 912:509:44:314 for a 1920x1080 video.
    Expected: 912:506:44:316: the top moves to a multiple of 4 and the height shrinks.
    Notes: measured: NVDEC would otherwise crop from y=312 instead of 314.
    """
    # Measured: NVDEC would otherwise crop from y=312 instead of 314.
    aligned = align_crop_for_nvdec(CropRect(912, 509, 44, 314), FHD)
    assert aligned == CropRect(912, 506, 44, 316)


def test_align_stays_inside_the_chosen_rectangle() -> None:
    """Checks: aligning an odd rectangle in a 2560x1440 video.
    Expected: the result lies inside the rectangle, with the left and top on multiples of 4 and an
        even width and height.
    """
    rect = CropRect(1255, 708, 3, 671)
    aligned = align_crop_for_nvdec(rect, VideoInfo("h264", 2560, 1440))
    assert aligned.x >= rect.x and aligned.y >= rect.y
    assert aligned.x + aligned.width <= rect.x + rect.width
    assert aligned.y + aligned.height <= rect.y + rect.height
    assert aligned.x % 4 == 0 and aligned.y % 4 == 0
    assert aligned.width % 2 == 0 and aligned.height % 2 == 0


@pytest.mark.lang("en")  # the message is checked in English
def test_align_rejects_rectangles_outside_the_video() -> None:
    """Checks: a rectangle that runs past the bottom of a 1920x1080 video.
    Expected: CropError saying it is outside the 1920x1080 video.
    Notes: checked in English.
    """
    with pytest.raises(CropError, match="outside the 1920x1080 video"):
        align_crop_for_nvdec(CropRect(826, 462, 0, 665), FHD)


def test_align_rejects_tiny_rectangles() -> None:
    """Checks: a 2x2 rectangle.
    Expected: CropError saying it is too small.
    """
    with pytest.raises(CropError, match="too small"):
        align_crop_for_nvdec(CropRect(2, 2, 1, 1), FHD)


def test_resized_size_keeps_aspect_and_even() -> None:
    """Checks: resizing 912x506 to widths 640 and 641.
    Expected: 640x356 both times: the aspect kept, both sides even.
    """
    assert resized_size(912, 506, 640) == (640, 356)
    assert resized_size(912, 506, 641) == (640, 356)


# ------------------------------------------------------------------ commands


def make_job(**changes: object) -> CropJob:
    values: dict[str, object] = {
        "source": Path("in.mp4"),
        "output": Path("out.mp4"),
        "rect": CropRect(912, 509, 44, 314),
        "resize_width": 640,
    }
    values.update(changes)
    return CropJob(**values)  # type: ignore[arg-type]


def test_gpu_command_crops_and_resizes_in_the_decoder() -> None:
    """Checks: the GPU command for an AV1 1920x1080 video, cropped and resized to 640.
    Expected: the AV1 CUDA decoder with CUDA frames, -crop as top x bottom x left x right of the
        aligned rectangle and -resize 640x356 before -i, NVENC, and the audio copied.
    """
    command = gpu_command(make_job(), FHD, "ffmpeg")
    assert value_after(command, "-c:v") == "av1_cuvid"
    assert value_after(command, "-hwaccel_output_format") == "cuda"
    # top x bottom x left x right for the aligned 912x506 at (44, 316)
    assert value_after(command, "-crop") == "316x258x44x964"
    assert value_after(command, "-resize") == "640x356"
    assert command.index("-crop") < command.index("-i")  # decoder options go first
    assert command[-3:] == ["-c:a", "copy", "out.mp4"]
    assert "h264_nvenc" in command


def test_gpu_command_skips_resize_when_size_matches() -> None:
    """Checks: the GPU command when the crop is already 640 wide, and with no width.
    Expected: no -resize.
    """
    command = gpu_command(make_job(rect=CropRect(640, 360, 0, 0)), FHD)
    assert "-resize" not in command
    assert "-resize" not in gpu_command(make_job(resize_width=None), FHD)


def test_gpu_command_needs_a_cuvid_decoder() -> None:
    """Checks: the GPU command for an MPEG-4 video.
    Expected: CropError saying there is no GPU decoder.
    """
    with pytest.raises(CropError, match="no GPU decoder"):
        gpu_command(make_job(), VideoInfo("mpeg4", 1920, 1080))


def test_legacy_command_matches_video_tools() -> None:
    """Checks: the legacy command.
    Expected: a crop and scale filter uploaded to CUDA, and AAC audio at 128k.
    Notes: the same command the earlier video-tools used.
    """
    command = legacy_command(make_job())
    assert value_after(command, "-vf") == (
        "crop=912:509:44:314,scale=640:-2,format=nv12,hwupload_cuda"
    )
    assert command[-5:] == ["-c:a", "aac", "-b:a", "128k", "out.mp4"]


def test_resize_only_commands() -> None:
    """Checks: the GPU and legacy commands with no crop rectangle.
    Expected: no -crop, the resize to 640x360, a scale filter only, and the job described as "width
        640".
    """
    job = make_job(rect=None)
    command = gpu_command(job, FHD)
    assert "-crop" not in command
    assert value_after(command, "-resize") == "640x360"
    assert value_after(legacy_command(job), "-vf") == "scale=640:-2,format=nv12,hwupload_cuda"
    assert job.describe() == "width 640"


def test_mac_command() -> None:
    """Checks: the command for a Mac, cropping from odd edges and resizing to 640.
    Expected: VideoToolbox decodes and encodes, the crop has even edges inside the chosen area,
        the frames keep their times, and the audio is copied.
    """
    command = mac_command(make_job(rect=CropRect(913, 509, 45, 313)), FHD)
    assert value_after(command, "-hwaccel") == "videotoolbox"
    assert value_after(command, "-vf") == "crop=912:508:46:314,scale=640:356,format=nv12"
    assert value_after(command, "-c:v") == "h264_videotoolbox"
    assert value_after(command, "-q:v") == "55"
    assert value_after(command, "-fps_mode") == "passthrough"
    assert value_after(command, "-enc_time_base") == "demux"
    assert command[-3:] == ["-c:a", "copy", "out.mp4"]


def test_mac_command_writes_wide_videos_as_h265() -> None:
    """Checks: a 5120 wide video, cropped to 4096 and to 4098, and resized to 1920.
    Expected: H.265 for 4098 only, with the tag that QuickTime needs.
    """
    wide = VideoInfo("hevc", 5120, 2880)

    def codec(**changes: object) -> str:
        command = mac_command(make_job(**{"resize_width": None, **changes}), wide)
        assert ("hvc1" in command) == ("hevc_videotoolbox" in command)
        return value_after(command, "-c:v")

    assert codec(rect=CropRect(4096, 2000, 0, 0)) == "h264_videotoolbox"
    assert codec(rect=CropRect(4098, 2000, 0, 0)) == "hevc_videotoolbox"
    assert codec(rect=None, resize_width=1920) == "h264_videotoolbox"


def test_mac_legacy_command() -> None:
    """Checks: the command on the CPU, with and without the size of the video.
    Expected: libx264 with the quality asked for, and an even size.
    """
    job = make_job(rect=None, resize_width=641, crf=20)
    assert value_after(mac_legacy_command(job, FHD), "-vf") == "scale=640:360,format=nv12"
    command = mac_legacy_command(job)
    assert value_after(command, "-vf") == "scale=640:-2,format=nv12"
    assert value_after(command, "-c:v") == "libx264" and value_after(command, "-crf") == "20"
    assert "videotoolbox" not in " ".join(command)


def test_mac_commands_reject_a_tiny_crop() -> None:
    """Checks: an area of one pixel.
    Expected: CropError.
    """
    with pytest.raises(CropError, match="too small"):
        mac_command(make_job(rect=CropRect(1, 1, 1, 1)), FHD)


@pytest.mark.parametrize(("crf", "quality"), [(18, 65), (23, 55), (28, 45), (0, 100), (51, 1)])
def test_quality_on_a_mac(crf: int, quality: int) -> None:
    """Checks: the quality of ffmpeg's usual scale, and both of its ends.
    Expected: the measured quality for VideoToolbox, within 1 to 100.
    """
    assert videotoolbox_quality(crf) == quality


# -------------------------------------------------------------------- runner


class FakeRun:
    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.commands: list[list[str]] = []

    def __call__(self, command: Sequence[str]) -> int:
        self.commands.append(list(command))
        return self.codes.pop(0)


def make_cropper(run: FakeRun, info: VideoInfo | None = FHD) -> tuple[Cropper, list[str]]:
    lines: list[str] = []
    ticks = iter(range(100))
    cropper = Cropper(
        ffmpeg="ffmpeg",
        prober=lambda path: info,
        runner=run,
        echo=lines.append,
        clock=lambda: float(next(ticks)),
    )
    return cropper, lines


def test_cropper_uses_gpu_first(tmp_path: Path) -> None:
    """Checks: a job that the GPU command finishes.
    Expected: one command, with -crop, and a "done" line with the time.
    """
    run = FakeRun(0)
    cropper, lines = make_cropper(run)
    assert cropper.run(make_job(output=tmp_path / "o.mp4"))
    assert len(run.commands) == 1 and "-crop" in run.commands[0]
    assert lines[-1] == "[gpu] done in 1.0 s"


def test_cropper_falls_back_to_legacy(tmp_path: Path) -> None:
    """Checks: a GPU command that fails.
    Expected: the legacy command runs next, and the log says it falls back.
    """
    run = FakeRun(1, 0)
    cropper, lines = make_cropper(run)
    assert cropper.run(make_job(output=tmp_path / "o.mp4"))
    assert "-crop" in run.commands[0] and "-vf" in run.commands[1]
    assert "falling back to the legacy method" in lines


def test_cropper_on_a_mac(mac: None, tmp_path: Path) -> None:
    """Checks: a job on a Mac whose first command fails.
    Expected: VideoToolbox, then the CPU; nothing of NVIDIA.
    """
    run = FakeRun(1, 0)
    cropper, _ = make_cropper(run)
    assert cropper.run(make_job(output=tmp_path / "o.mp4"))
    assert "h264_videotoolbox" in run.commands[0] and "libx264" in run.commands[1]
    assert not any("cuda" in part or "nvenc" in part for c in run.commands for part in c)


def test_cropper_gpu_only_does_not_fall_back(tmp_path: Path) -> None:
    """Checks: the "gpu" method when the GPU command fails.
    Expected: False, after one command.
    """
    run = FakeRun(1)
    cropper, _ = make_cropper(run)
    assert not cropper.run(make_job(output=tmp_path / "o.mp4"), "gpu")
    assert len(run.commands) == 1


def test_cropper_without_probe_goes_legacy(tmp_path: Path) -> None:
    """Checks: a video that ffprobe cannot read.
    Expected: the legacy command, with a line saying why.
    """
    run = FakeRun(0)
    cropper, lines = make_cropper(run, info=None)
    assert cropper.run(make_job(output=tmp_path / "o.mp4"))
    assert "-vf" in run.commands[0]
    assert lines[0] == "gpu: cannot read the video stream with ffprobe"


@pytest.mark.lang("en")  # the message is checked in English
def test_cropper_stops_when_the_crop_is_outside_the_video(tmp_path: Path) -> None:
    """Checks: a preset rectangle on a video that is already cropped (912x506), with the auto and
        legacy methods; then a resize alone.
    Expected: OutsideVideoError "already cropped" and no command for the crop; the resize alone
        runs.
    Notes: checked in English.
    """
    # e.g. the preset of the original video applied to an already cropped one
    run = FakeRun()
    cropper, _ = make_cropper(run, VideoInfo("h264", 912, 506))
    for method in ("auto", "legacy"):
        with pytest.raises(OutsideVideoError, match="already cropped"):
            cropper.run(make_job(output=tmp_path / "o.mp4"), method)
    assert run.commands == []  # no legacy run that would fail with an ffmpeg error
    # A resize alone does not care about the rectangle.
    run = FakeRun(0)
    cropper, _ = make_cropper(run, VideoInfo("h264", 912, 506))
    assert cropper.run(make_job(rect=None, output=tmp_path / "r.mp4"))


def test_cropper_legacy_method(tmp_path: Path) -> None:
    """Checks: the "legacy" method.
    Expected: only the legacy command.
    """
    run = FakeRun(0)
    cropper, _ = make_cropper(run)
    assert cropper.run(make_job(output=tmp_path / "o.mp4"), "legacy")
    assert "-vf" in run.commands[0]


@pytest.mark.lang("en")  # the message is checked in English
def test_cropper_needs_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a Cropper when ffmpeg is not on PATH.
    Expected: CropError "ffmpeg not found".
    Notes: checked in English.
    """
    monkeypatch.setattr("recslot.crop.shutil.which", lambda name: None)
    with pytest.raises(CropError, match="ffmpeg not found"):
        Cropper().run(make_job(output=tmp_path / "o.mp4"))


def test_cropper_rejects_unknown_method(tmp_path: Path) -> None:
    """Checks: an unknown method name.
    Expected: CropError listing the methods.
    """
    cropper, _ = make_cropper(FakeRun())
    with pytest.raises(CropError, match="method must be one of"):
        cropper.run(make_job(output=tmp_path / "o.mp4"), "fast")


# ------------------------------------------------------------------- outputs


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    return path


def test_plan_file_next_to_itself(tmp_path: Path) -> None:
    """Checks: the output for one file when a_crop.mp4 already exists.
    Expected: a_crop_2.mp4 next to it.
    """
    video = touch(tmp_path / "a.mp4")
    touch(tmp_path / "a_crop.mp4")
    assert plan_outputs(video, None, False) == [(video, tmp_path / "a_crop_2.mp4")]


@pytest.mark.lang("en")  # the message is checked in English
def test_plan_file_refuses_to_overwrite(tmp_path: Path) -> None:
    """Checks: an output file that exists, with and without -y.
    Expected: CropError asking for -y; with -y the file is the output.
    Notes: checked in English.
    """
    video = touch(tmp_path / "a.mp4")
    target = touch(tmp_path / "out.mp4")
    with pytest.raises(CropError, match="pass -y"):
        plan_outputs(video, target, False)
    assert plan_outputs(video, target, True) == [(video, target)]


def test_plan_folder_goes_to_cropped(tmp_path: Path) -> None:
    """Checks: a folder with an mp4, a MOV, a text file and a subfolder.
    Expected: the two videos, written to the cropped subfolder with their extensions kept;
        subfolders are not read.
    """
    a = touch(tmp_path / "a.mp4")
    b = touch(tmp_path / "b.MOV")
    touch(tmp_path / "notes.txt")
    touch(tmp_path / "cropped" / "old.mp4")  # subfolders are not scanned
    assert plan_outputs(tmp_path, None, False) == [
        (a, tmp_path / "cropped" / "a_crop.mp4"),
        (b, tmp_path / "cropped" / "b_crop.MOV"),
    ]


@pytest.mark.lang("en")  # the message is checked in English
def test_plan_empty_folder_and_missing_input(tmp_path: Path) -> None:
    """Checks: an empty folder and a missing file.
    Expected: CropError for each, saying what was not found.
    Notes: checked in English.
    """
    with pytest.raises(CropError, match="no mp4/mov"):
        plan_outputs(tmp_path, None, False)
    with pytest.raises(CropError, match="input not found"):
        plan_outputs(tmp_path / "missing.mp4", None, False)


# -------------------------------------------------------------------- config


def test_config_crop_and_resize_sections() -> None:
    """Checks: [crop] presets and [resize] width, nothing, an old width under [crop], and both
        widths.
    Expected: the values; none when missing; the old place is still read, and [resize] wins.
    """
    config = parse_config({"crop": {"presets": {"ip": "826:462:0:665"}}, "resize": {"width": 640}})
    assert config.resize.width == 640
    assert config.crop.presets == {"ip": CropRect(826, 462, 0, 665)}
    assert parse_config({}).crop.presets == {}
    assert parse_config({}).resize.width is None
    # width under [crop] (where it used to be) is still read; [resize] wins.
    assert parse_config({"crop": {"width": 480}}).resize.width == 480
    assert parse_config({"crop": {"width": 480}, "resize": {"width": 640}}).resize.width == 640


@pytest.mark.lang("en")  # the message is checked in English
@pytest.mark.parametrize(
    ("resize", "message"),
    [
        ({"size": 1}, r"unknown key\(s\) in \[resize\]"),
        ({"width": 1}, r"\[resize\] width must be"),
        ({"width": "640"}, r"\[resize\] width must be"),
    ],
)
def test_config_resize_errors(resize: dict[str, object], message: str) -> None:
    """Checks: an unknown key, a width of 1, and a width as text under [resize].
    Expected: ConfigError with the reason.
    Notes: checked in English.
    """
    with pytest.raises(ConfigError, match=message):
        parse_config({"resize": resize})


@pytest.mark.lang("en")  # the message is checked in English
@pytest.mark.parametrize(
    ("crop", "message"),
    [
        ({"size": 1}, "unknown key"),
        ({"width": 1}, "width must be"),
        ({"width": True}, "width must be"),
        ({"presets": {"ip": "1:2:3"}}, "ip: crop must be"),
        ({"presets": {"ip": 5}}, "must be a string"),
        ({"presets": {"i p": "1:1:0:0"}}, "letters, digits"),
    ],
)
def test_config_crop_errors(crop: dict[str, object], message: str) -> None:
    """Checks: an unknown key, bad widths, a bad crop value, a preset that is not text, and a name
        with a space under [crop].
    Expected: ConfigError with the reason.
    Notes: checked in English.
    """
    with pytest.raises(ConfigError, match=message):
        parse_config({"crop": crop})


def test_settings_writer_keeps_crop_presets(tmp_path: Path) -> None:
    """Checks: writing and reading a config with crop presets and a resize width.
    Expected: the same data back.
    """
    data = {"lead": 5, "crop": {"presets": {"ip": "826:462:0:665"}}, "resize": {"width": 640}}
    path = tmp_path / "config.toml"
    path.write_text(dump_toml(data), encoding="utf-8")
    assert read_raw(path) == data


# ----------------------------------------------------------------------- CLI


@pytest.mark.lang("en")
def test_cli_crop_with_preset_and_config_width(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop with a preset and -w 640.
    Expected: exit code 0, a resize to 640x356, the output a_crop_resize.mp4, and the plan printed.
    """
    video = touch(tmp_path / "a.mp4")
    config = parse_config({"crop": {"presets": {"ip": "912:509:44:314"}}})
    run = FakeRun(0)
    cropper, _ = make_cropper(run)
    args = cli.build_parser().parse_args(["crop", str(video), "-c", "ip", "-w", "640"])
    assert cli.cmd_crop(args, config, cropper=cropper) == 0
    assert value_after(run.commands[0], "-resize") == "640x356"
    assert run.commands[0][-1] == str(tmp_path / "a_crop_resize.mp4")
    assert "Crop:   crop=912:509:44:314, resize to width 640" in capsys.readouterr().out


@pytest.mark.lang("en")
def test_cli_crop_folder_reports_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop on a folder where the second video fails, with the gpu method.
    Expected: the error exit code, "1 done, 1 failed", and an error line.
    """
    touch(tmp_path / "a.mp4")
    touch(tmp_path / "b.mp4")
    run = FakeRun(0, 1)
    cropper, _ = make_cropper(run)
    args = cli.build_parser().parse_args(
        ["crop", str(tmp_path), "-c", "912:509:44:314", "--method", "gpu", "-w", "640"]
    )
    assert cli.cmd_crop(args, parse_config({}), cropper=cropper) == cli.EXIT_ERROR
    captured = capsys.readouterr()
    assert "Finished: 1 done, 1 failed" in captured.out
    assert "could not process" in captured.err


@pytest.mark.lang("en")
def test_cli_crop_folder_skips_a_video_the_crop_does_not_fit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop on a folder that holds a video and its cropped copy, which is smaller than the
        rectangle.
    Expected: the video is cropped, the copy fails with "goes outside", and the error exit code.
    """
    touch(tmp_path / "a.mp4")
    touch(tmp_path / "a_crop.mp4")  # already cropped: smaller than the rectangle
    run = FakeRun(0)
    cropper, _ = make_cropper(run)
    small = VideoInfo("h264", 912, 506)
    cropper.prober = lambda path: small if path.stem.endswith("_crop") else FHD
    args = cli.build_parser().parse_args(["crop", str(tmp_path), "-c", "912:509:44:314"])
    assert cli.cmd_crop(args, parse_config({}), cropper=cropper) == cli.EXIT_ERROR
    captured = capsys.readouterr()
    assert len(run.commands) == 1  # a.mp4 was still cropped
    assert "Finished: 1 done, 1 failed" in captured.out
    assert "goes outside the 912x506 video" in captured.err


@pytest.mark.lang("en")
def test_cli_crop_unknown_preset_is_a_user_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop with a preset that config.toml does not have.
    Expected: the error exit code and "unknown crop preset".
    """
    video = touch(tmp_path / "a.mp4")
    assert cli.main(
        ["--config", str(touch(tmp_path / "c.toml")), "crop", str(video), "-c", "ip"]
    ) == (cli.EXIT_ERROR)
    assert "unknown crop preset 'ip'" in capsys.readouterr().err


def test_cli_crop_alone_does_not_resize(tmp_path: Path) -> None:
    """Checks: crop with a preset when config.toml has a resize width, without -w.
    Expected: no resize, and the output a_crop.mp4.
    """
    video = touch(tmp_path / "a.mp4")
    config = parse_config({"crop": {"presets": {"ip": "912:509:44:314"}}, "resize": {"width": 640}})
    run = FakeRun(0)
    cropper, _ = make_cropper(run)
    args = cli.build_parser().parse_args(["crop", str(video), "-c", "ip"])
    assert cli.cmd_crop(args, config, cropper=cropper) == 0
    assert "-resize" not in run.commands[0]
    assert run.commands[0][-1] == str(tmp_path / "a_crop.mp4")


# ------------------------------------------------------------------ auto crop


class FakeDetector:
    """Returns the rectangles in order; None means nothing was found."""

    def __init__(self, *found: CropRect | None) -> None:
        self.found = list(found)

    def __call__(self, source: Path, echo: Callable[[str], None]) -> DetectedCrop:
        rect = self.found.pop(0)
        if rect is None:
            raise NoCropFoundError("auto crop: no crop rectangle found")
        return DetectedCrop(rect, "interval")


@pytest.mark.lang("en")
def test_cli_crop_auto_detects_each_video(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop -c auto with -w 640.
    Expected: the detected rectangle is aligned and used, the output is a_crop_resize.mp4, and the
        detection is logged and kept.
    """
    video = touch(tmp_path / "a.mp4")
    run = FakeRun(0)
    cropper, lines = make_cropper(run)
    cropper.detector = FakeDetector(CropRect(917, 516, 42, 311))
    args = cli.build_parser().parse_args(["crop", str(video), "-c", "auto", "-w", "640"])
    assert cli.cmd_crop(args, parse_config({}), cropper=cropper) == 0
    # Aligned for NVDEC: 917:516:42:311 -> 914:514:44:312.
    assert value_after(run.commands[0], "-crop") == "312x254x44x962"
    assert run.commands[0][-1] == str(tmp_path / "a_crop_resize.mp4")
    assert "auto crop: crop=917:516:42:311" in lines
    assert "Crop:   auto (detected in each video), resize to width 640" in capsys.readouterr().out
    assert str(cropper.last_detected) == "crop=917:516:42:311 (interval)"


@pytest.mark.lang("en")
def test_cli_crop_auto_failure_skips_only_that_video(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: crop -c auto on a folder where nothing is found in the first video.
    Expected: the second video is still cropped; the error exit code and "no crop rectangle found".
    """
    touch(tmp_path / "a.mp4")
    touch(tmp_path / "b.mp4")
    run = FakeRun(0)
    cropper, _ = make_cropper(run)
    cropper.detector = FakeDetector(None, CropRect(917, 516, 42, 311))
    args = cli.build_parser().parse_args(["crop", str(tmp_path), "-c", "auto"])
    assert cli.cmd_crop(args, parse_config({}), cropper=cropper) == cli.EXIT_ERROR
    captured = capsys.readouterr()
    assert len(run.commands) == 1  # b.mp4 was still cropped
    assert run.commands[0][-1].endswith("b_crop.mp4")
    assert "no crop rectangle found" in captured.err


def test_auto_plan_for_after_recording(tmp_path: Path) -> None:
    """Checks: the plan for "auto" after a recording, with width 640.
    Expected: an auto plan named crop and resize (in Japanese), whose job detects the rectangle and
        writes rec_crop_resize.mp4.
    """
    plan, skipped = cli.resolve_crop_plan("auto", parse_config({}), 640)
    assert plan is not None and plan.auto and not skipped
    assert plan.action == "クロップとリサイズ"
    job = plan.job_for(tmp_path / "rec.mp4")
    assert job.detect and job.rect is None
    assert job.output == tmp_path / "rec_crop_resize.mp4"


@pytest.mark.lang("en")  # the message is checked in English
def test_auto_is_not_a_preset_name() -> None:
    """Checks: a preset named "auto".
    Expected: ConfigError saying the name is reserved.
    Notes: checked in English.
    """
    with pytest.raises(ConfigError, match="reserved"):
        parse_config({"crop": {"presets": {"auto": "1:1:0:0"}}})


def test_save_crop_preset_keeps_the_rest(tmp_path: Path) -> None:
    """Checks: saving a found preset into a config with other values.
    Expected: the new preset is added, and the rest is kept.
    """
    path = tmp_path / "config.toml"
    path.write_text(dump_toml({"lead": 5, "crop": {"presets": {"ip": "1:1:0:0"}}}), "utf-8")
    save_crop_preset(path, "found", "917:516:42:311")
    assert read_raw(path) == {
        "lead": 5,
        "crop": {"presets": {"ip": "1:1:0:0", "found": "917:516:42:311"}},
    }


@pytest.mark.lang("en")
def test_cli_resize_file_and_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Checks: resize on a file with -w 640, then on a folder with the width from config.toml.
    Expected: 640x360 into resized/a_resize.mp4, then 480x270 there too; no crop.
    """
    video = touch(tmp_path / "a.mp4")
    run = FakeRun(0, 0)
    cropper, _ = make_cropper(run)
    args = cli.build_parser().parse_args(["resize", str(video), "-w", "640"])
    assert cli.cmd_resize(args, parse_config({}), cropper=cropper) == 0
    assert "-crop" not in run.commands[0]
    assert value_after(run.commands[0], "-resize") == "640x360"
    assert run.commands[0][-1] == str(tmp_path / "resized" / "a_resize.mp4")
    assert "Resize: to width 640" in capsys.readouterr().out
    # A folder goes to <folder>/resized; the width comes from [crop] when -w is left out.
    args = cli.build_parser().parse_args(["resize", str(tmp_path)])
    assert cli.cmd_resize(args, parse_config({"resize": {"width": 480}}), cropper=cropper) == 0
    assert value_after(run.commands[1], "-resize") == "480x270"
    assert run.commands[1][-1] == str(tmp_path / "resized" / "a_resize.mp4")


@pytest.mark.lang("en")
def test_cli_resize_needs_a_width(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Checks: resize with no width anywhere.
    Expected: the error exit code and a hint to give -w.
    """
    video = touch(tmp_path / "a.mp4")
    assert cli.main(["--config", str(touch(tmp_path / "c.toml")), "resize", str(video)]) == (
        cli.EXIT_ERROR
    )
    assert "give the width with -w" in capsys.readouterr().err


@pytest.mark.parametrize("which", ["gpu", "legacy"])
def test_commands_keep_the_frame_timestamps(which: str) -> None:
    """Checks: the GPU and legacy commands.
    Expected: -fps_mode passthrough, as an output option.
    Notes: issue 7: a recording that reported 90000/1 frames per second was written with 90000
        frames a second.
    """
    # Issue #7: a recording reporting r_frame_rate 90000/1 was turned into 90000 frames
    # per second by the default constant-rate output; passthrough keeps the frames as they are.
    job = make_job()
    command = gpu_command(job, FHD) if which == "gpu" else legacy_command(job)
    assert value_after(command, "-fps_mode") == "passthrough"
    assert command.index("-fps_mode") > command.index("-i")  # an output option
