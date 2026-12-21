"""Finding the video area inside a desktop recording: masks of what changed, the checks on a found
area, and the three ffmpeg methods tried in turn. ffmpeg is replaced by a fake that answers with
masks.
"""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from recslot.crop import CropRect
from recslot.cropdetect import (
    CropDetector,
    DetectError,
    Mask,
    VideoSize,
    changed_area,
    combine,
    crop_from_log,
    fill_share,
    frames_command,
    judge,
)

W, H = 160, 90
SIZE = VideoSize(W, H, 60.0)


def mask(*boxes: tuple[int, int, int, int], width: int = W, height: int = H) -> Mask:
    """A mask with the (x, y, w, h) boxes set to 255."""
    data = bytearray(width * height)
    for x, y, w, h in boxes:
        for row in range(y, y + h):
            data[row * width + x : row * width + x + w] = b"\xff" * w
    return Mask(width, height, bytes(data))


class TestChangedArea:
    def test_one_block(self) -> None:
        """Checks: a mask with one block of change.
        Expected: the rectangle of that block.
        """
        assert changed_area(mask((20, 10, 80, 45))) == CropRect(80, 45, 20, 10)

    def test_nothing_changed(self) -> None:
        """Checks: an empty mask.
        Expected: None.
        """
        assert changed_area(mask()) is None

    def test_a_small_change_elsewhere_is_ignored(self) -> None:
        """Checks: a block plus a small change far from it, like a mouse cursor.
        Expected: only the block's rectangle.
        """
        # A mouse cursor far below and to the right of the video.
        found = changed_area(mask((20, 10, 80, 45), (150, 80, 3, 3)))
        assert found == CropRect(80, 45, 20, 10)

    def test_a_still_part_inside_the_video_is_bridged(self) -> None:
        """Checks: the top and bottom of a video changed, but a band between them did not.
        Expected: one rectangle over both parts and the band.
        """
        # The top and bottom of the video changed, a band in the middle did not.
        found = changed_area(mask((20, 10, 80, 15), (20, 35, 80, 20)))
        assert found == CropRect(80, 45, 20, 10)

    def test_the_larger_of_two_far_blocks_wins(self) -> None:
        """Checks: two blocks far apart.
        Expected: the rectangle of the larger one.
        """
        found = changed_area(mask((5, 5, 20, 10), (60, 30, 90, 55)))
        assert found == CropRect(90, 55, 60, 30)


def test_mask_png_reads_back() -> None:
    """Checks: Mask.png().
    Expected: a PNG with an IHDR chunk of the mask's width and height.
    """
    data = mask((20, 10, 80, 45)).png()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert data[12:16] == b"IHDR"
    assert int.from_bytes(data[16:20], "big") == W
    assert int.from_bytes(data[20:24], "big") == H


def test_combine_is_the_union() -> None:
    """Checks: combine on two masks with different blocks.
    Expected: one mask with both blocks.
    """
    combined = combine([mask((0, 0, 10, 10)), mask((50, 40, 10, 10))])
    assert combined.data == mask((0, 0, 10, 10), (50, 40, 10, 10)).data


class TestJudge:
    def test_accepts_a_window(self) -> None:
        """Checks: judge on a window-sized area with 20% change.
        Expected: accepted.
        """
        accepted, _ = judge(CropRect(80, 45, 20, 10), SIZE, 0.2)
        assert accepted

    def test_rejects_too_little_change(self) -> None:
        """Checks: judge with almost no change.
        Expected: rejected with "nothing changed".
        """
        accepted, reason = judge(CropRect(80, 45, 20, 10), SIZE, 0.0001)
        assert not accepted
        assert "nothing changed" in reason

    def test_rejects_the_whole_frame(self) -> None:
        """Checks: judge on the whole frame.
        Expected: rejected, naming 100%.
        """
        accepted, reason = judge(CropRect(W, H, 0, 0), SIZE, 0.5)
        assert not accepted
        assert "100%" in reason

    def test_rejects_a_tiny_area(self) -> None:
        """Checks: judge on a 5x5 area.
        Expected: rejected.
        """
        accepted, _ = judge(CropRect(5, 5, 0, 0), SIZE, 0.5)
        assert not accepted

    def test_rejects_a_sparse_area(self) -> None:
        """Checks: judge on an area of which only 20% changed, such as a person moving inside the
            video.
        Expected: rejected, naming 20%.
        """
        # Only a person moving inside the video changed.
        accepted, reason = judge(CropRect(80, 45, 20, 10), SIZE, 0.05, fill=0.2)
        assert not accepted
        assert "20%" in reason


def test_fill_share() -> None:
    """Checks: fill_share of a block that covers half of a rectangle.
    Expected: 0.5.
    """
    # A 40x45 block inside an 80x45 rectangle: half of it changed.
    assert fill_share(mask((20, 10, 40, 45)), CropRect(80, 45, 20, 10)) == 0.5


def test_a_sparse_frames_result_falls_back() -> None:
    """Checks: the frames method finding two blobs on a diagonal (30% of their rectangle).
    Expected: that result is rejected and the interval method's result is used.
    """
    # Two blobs on a diagonal: a 26x26 rectangle of which only 30% changed.
    fake = FakeFfmpeg(
        frames=[mask((20, 10, 10, 10), (36, 26, 10, 10))], interval=[mask((20, 10, 80, 45))]
    )
    found = detector(fake).detect(Path("a.mp4"))
    assert not found.attempts[0].accepted
    assert found.method == "interval"


def test_crop_from_log_takes_the_last_line() -> None:
    """Checks: crop_from_log with two cropdetect lines, and with none.
    Expected: the last crop value; None when there is none.
    """
    log = "[Parsed_cropdetect_0] x1:0 crop=100:50:4:8\n[Parsed_cropdetect_0] crop=120:60:2:6\n"
    assert crop_from_log(log) == CropRect(120, 60, 2, 6)
    assert crop_from_log("no result") is None


def test_frames_command_reads_three_points() -> None:
    """Checks: frames_command for 15, 30 and 45 seconds.
    Expected: one -ss per point, and the frames go to standard output.
    """
    command = frames_command("ffmpeg", Path("a.mp4"), [15.0, 30.0, 45.0])
    assert [command[i + 1] for i, part in enumerate(command) if part == "-ss"] == [
        "15.000",
        "30.000",
        "45.000",
    ]
    assert command[-1] == "-"


class FakeFfmpeg:
    """Answers ffprobe, and each ffmpeg method with the masks or log given."""

    def __init__(self, **answers: object) -> None:
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, command: Sequence[str]) -> tuple[int, bytes, str]:
        if command[0] == "ffprobe":
            info = {"streams": [{"width": W, "height": H}], "format": {"duration": "60.0"}}
            return 0, json.dumps(info).encode(), ""
        if "-filter_complex" in command:
            method = "frames"
        elif "-flags2" in command:
            method = "motion"
        else:
            method = "interval"
        self.calls.append(method)
        answer = self.answers.get(method)
        if isinstance(answer, str):
            return 0, b"", answer
        if answer is None:
            return 1, b"", "failed"
        return 0, b"".join(m.data for m in answer), ""  # type: ignore[union-attr]


def detector(fake: FakeFfmpeg) -> CropDetector:
    return CropDetector(ffmpeg="ffmpeg", ffprobe="ffprobe", run=fake)


def test_frames_method_is_enough() -> None:
    """Checks: detect when the frames method finds a good area.
    Expected: its rectangle, and no other method is run.
    """
    fake = FakeFfmpeg(frames=[mask((20, 10, 80, 45))])
    found = detector(fake).detect(Path("a.mp4"))
    assert found.rect == CropRect(80, 45, 20, 10)
    assert found.method == "frames"
    assert fake.calls == ["frames"]


def test_falls_back_to_the_interval() -> None:
    """Checks: detect when the three frames are the same (a paused video).
    Expected: the interval method's result, with the frames attempt recorded as rejected.
    """
    # The three frames happened to be the same (a paused video).
    fake = FakeFfmpeg(frames=[mask()], interval=[mask((20, 10, 80, 45)), mask()])
    found = detector(fake).detect(Path("a.mp4"))
    assert found.method == "interval"
    assert [a.method for a in found.attempts] == ["frames", "interval"]
    assert not found.attempts[0].accepted


def test_falls_back_to_motion_vectors() -> None:
    """Checks: detect when frames and interval find nothing.
    Expected: the motion vectors method's crop.
    """
    fake = FakeFfmpeg(frames=[mask()], interval=[mask()], motion="crop=80:46:20:10")
    found = detector(fake).detect(Path("a.mp4"))
    assert found.rect == CropRect(80, 46, 20, 10)
    assert found.method == "motion"


def test_nothing_found() -> None:
    """Checks: detect when no method finds anything.
    Expected: no rectangle, and three attempts recorded.
    """
    fake = FakeFfmpeg(frames=[mask()], interval=[mask()])
    found = detector(fake).detect(Path("a.mp4"))
    assert found.rect is None
    assert len(found.attempts) == 3


def test_only_the_methods_asked_for() -> None:
    """Checks: detect with methods=["interval"].
    Expected: only the interval method runs (8 reads).
    """
    fake = FakeFfmpeg(interval=[mask((20, 10, 80, 45))])
    found = detector(fake).detect(Path("a.mp4"), methods=["interval"])
    assert fake.calls == ["interval"] * 8
    assert found.method == "interval"


@pytest.mark.lang("en")  # the message is checked in English
def test_an_empty_interval_is_an_error() -> None:
    """Checks: detect with an end before the start.
    Expected: DetectError saying the interval is empty.
    Notes: checked in English.
    """
    with pytest.raises(DetectError, match="empty"):
        detector(FakeFfmpeg()).detect(Path("a.mp4"), start=30, end=10)


def test_an_unreadable_video_is_an_error() -> None:
    """Checks: detect when ffprobe cannot read the video.
    Expected: DetectError with ffprobe's message.
    """

    def run(command: Sequence[str]) -> tuple[int, bytes, str]:
        return 1, b"", "a.mp4: Invalid data found when processing input\n"

    with pytest.raises(DetectError, match="Invalid data"):
        CropDetector(ffmpeg="ffmpeg", ffprobe="ffprobe", run=run).detect(Path("a.mp4"))
