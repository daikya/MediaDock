"""YouTube Mix付きURLの回帰テスト。"""

import json
import queue
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import gui

@pytest.mark.parametrize(
    (
        "url",
        "expected_playlist",
        "expected_mix_only",
    ),
    [
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk",
            False,
            False,
            id="normal-watch-url",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk",
            False,
            False,
            id="normal-short-url",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?t=65",
            False,
            False,
            id="short-url-with-timestamp",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            False,
            False,
            id="short-url-with-mix",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk&t=65",
            False,
            False,
            id="short-url-with-mix-and-timestamp",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk",
            False,
            False,
            id="watch-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk&t=65",
            False,
            False,
            id="watch-url-with-mix-and-timestamp",
        ),
        pytest.param(
            "https://www.youtube.com/playlist?list=RD_MmxZarekVk",
            False,
            True,
            id="mix-only-playlist-url",
        ),
        pytest.param(
            "https://www.youtube.com/watch?list=RD_MmxZarekVk",
            False,
            True,
            id="mix-watch-url-without-video-id",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=&list=RD_MmxZarekVk",
            False,
            True,
            id="mix-watch-url-with-empty-video-id",
        ),
        pytest.param(
            "https://youtu.be/?list=RD_MmxZarekVk",
            False,
            True,
            id="mix-short-url-without-video-id",
        ),
        pytest.param(
            "https://www.youtube.com/playlist?list=PLtest123",
            True,
            False,
            id="normal-playlist-url",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=PLtest123",
            True,
            False,
            id="watch-url-with-normal-playlist",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=PLtest123",
            True,
            False,
            id="short-url-with-normal-playlist",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=",
            False,
            False,
            id="empty-playlist-id",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=%20%20",
            False,
            False,
            id="whitespace-playlist-id",
        ),
        pytest.param(
            "https://tver.jp/episodes/test123",
            False,
            False,
            id="tver-url",
        ),
        pytest.param(
            "https://example.com/watch?v=test123&list=RDtest123",
            False,
            False,
            id="non-youtube-url-with-mix",
        ),
    ],
)
def test_youtube_url_classification(
    url: str,
    expected_playlist: bool,
    expected_mix_only: bool,
) -> None:
    """URLの種類に応じて正しく判定されることを確認する。"""
    assert gui.is_youtube_playlist_url(url) is expected_playlist
    assert gui.is_youtube_mix_only_url(url) is expected_mix_only


def make_fetch_application(url: str) -> gui.MediaDockGUI:
    """情報取得処理のテスト用GUIインスタンスを作成する。"""
    application = object.__new__(gui.MediaDockGUI)

    application.url_entry = MagicMock()
    application.url_entry.get.return_value = url

    application.root = MagicMock()
    application.fetch_button = MagicMock()
    application.download_button = MagicMock()
    application.status_label = MagicMock()
    application.title_label = MagicMock()
    application.id_label = MagicMock()
    application.playlist_listbox = MagicMock()
    application.playlist_frame = MagicMock()
    application.quality_combo = MagicMock()
    application.file_size_label = MagicMock()

    application.fetched_video_url = None
    application.playlist_videos = []
    application.size_cache = {}

    return application


def test_mix_only_url_displays_warning() -> None:
    """Mix専用URLでは警告メッセージを表示する。"""
    application = make_fetch_application(
        "https://www.youtube.com/playlist?list=RD_MmxZarekVk"
    )

    with patch.object(gui.threading, "Thread"):
        application.fetch_video_info()

    application.status_label.config.assert_called_once_with(
        text="YouTube Mix専用URLには対応していません。"
             "個別の動画URLを入力してください。"
    )


def test_mix_only_url_does_not_start_thread() -> None:
    """Mix専用URLでは情報取得スレッドを起動しない。"""
    application = make_fetch_application(
        "https://www.youtube.com/playlist?list=RD_MmxZarekVk"
    )

    with patch.object(gui.threading, "Thread") as thread_mock:
        application.fetch_video_info()

    thread_mock.assert_not_called()
    application.root.after.assert_not_called()
    application.fetch_button.config.assert_not_called()
    application.download_button.config.assert_not_called()


@pytest.mark.parametrize(
    ("url", "expected_target"),
    [
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            "run_yt_dlp",
            id="short-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk",
            "run_yt_dlp",
            id="watch-url-with-mix",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=PLtest123",
            "run_playlist_info",
            id="short-url-with-normal-playlist",
        ),
        pytest.param(
            "https://www.youtube.com/playlist?list=PLtest123",
            "run_playlist_info",
            id="normal-playlist-url",
        ),
    ],
)
def test_fetch_video_info_routes_url(
    url: str,
    expected_target: str,
) -> None:
    """URLに応じて正しい情報取得処理を選択する。"""
    application = make_fetch_application(url)

    with (
        patch.object(application, "adjust_window_height"),
        patch.object(gui.threading, "Thread") as thread_mock,
    ):
        application.fetch_video_info()

    thread_mock.assert_called_once_with(
        target=getattr(application, expected_target),
        args=(url,),
        daemon=True,
    )

    thread_mock.return_value.start.assert_called_once_with()

    application.root.after.assert_called_once_with(
        100,
        application.check_result,
    )

    application.fetch_button.config.assert_called_once_with(
        state="disabled",
    )

    application.download_button.config.assert_called_once_with(
        state="disabled",
    )


@pytest.mark.parametrize(
    ("url", "expected_no_playlist"),
    [
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            True,
            id="short-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk",
            True,
            id="watch-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk",
            True,
            id="normal-youtube-url",
        ),
        pytest.param(
            "https://tver.jp/episodes/test123",
            False,
            id="tver-url",
        ),
    ],
)
def test_run_yt_dlp_single_video(
    tmp_path: Path,
    url: str,
    expected_no_playlist: bool,
) -> None:
    """単体動画情報取得のコマンドと取得結果を検証する。"""
    application = object.__new__(gui.MediaDockGUI)

    application.application_directory = tmp_path
    application.results = queue.Queue()

    yt_dlp_path = tmp_path / "yt-dlp.exe"
    deno_path = tmp_path / "deno.exe"

    yt_dlp_path.touch()
    deno_path.touch()

    video_info = {
        "id": "test123",
        "title": "テスト動画",
        "formats": [
            {
                "format_id": "137",
                "height": 1080,
                "vcodec": "avc1.640028",
                "acodec": "none",
            },
            {
                "format_id": "136",
                "height": 720,
                "vcodec": "avc1.64001f",
                "acodec": "none",
            },
            {
                "format_id": "135",
                "height": 480,
                "vcodec": "avc1.4d401f",
                "acodec": "none",
            },
            {
                "format_id": "140",
                "height": None,
                "vcodec": "none",
                "acodec": "mp4a.40.2",
            },
        ],
    }

    process_result = MagicMock()
    process_result.returncode = 0
    process_result.stdout = json.dumps(
        video_info,
        ensure_ascii=False,
    )
    process_result.stderr = ""

    with (
        patch.object(
            gui,
            "download_yt_dlp",
            return_value=yt_dlp_path,
        ),
        patch.object(
            gui,
            "download_deno",
            return_value=deno_path,
        ),
        patch.object(
            application,
            "update_yt_dlp",
        ),
        patch.object(
            gui.subprocess,
            "run",
            return_value=process_result,
        ) as run_mock,
    ):
        application.run_yt_dlp(url)

    # yt-dlpの情報取得コマンドを検証する。
    run_mock.assert_called_once()

    command = run_mock.call_args.args[0]

    assert command[0] == str(yt_dlp_path)
    assert command[-1] == url

    assert "--ignore-config" in command
    assert "--dump-single-json" in command
    assert "--skip-download" in command

    assert command.count("--no-playlist") == (
        1 if expected_no_playlist else 0
    )

    assert "--yes-playlist" not in command
    assert "--flat-playlist" not in command

    if expected_no_playlist:
        assert "--js-runtimes" in command
        assert f"deno:{deno_path}" in command
        assert "--cookies-from-browser" in command
        assert "firefox" in command
    else:
        assert "--js-runtimes" not in command
        assert "--cookies-from-browser" not in command

    # 動画情報が正常に結果キューへ格納されることを確認する。
    success, payload = application.results.get_nowait()

    assert success is True

    result = json.loads(payload)

    assert result == [
        url,
        "テスト動画",
        "test123",
        [1080, 720, 480],
    ]

    assert application.results.empty()


@pytest.mark.parametrize(
    ("url", "expected_no_playlist"),
    [
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            True,
            id="short-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk",
            True,
            id="watch-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk",
            True,
            id="normal-youtube-url",
        ),
        pytest.param(
            "https://tver.jp/episodes/test123",
            False,
            id="tver-url",
        ),
    ],
)
def test_run_size_estimation_single_video(
    tmp_path: Path,
    url: str,
    expected_no_playlist: bool,
) -> None:
    """単体動画のサイズ推定コマンドと推定結果を検証する。"""
    application = object.__new__(gui.MediaDockGUI)

    application.application_directory = tmp_path
    application.size_results = queue.Queue()

    tools_directory = tmp_path / "tools"
    tools_directory.mkdir()

    yt_dlp_path = tools_directory / "yt-dlp.exe"
    deno_path = tools_directory / "deno.exe"

    yt_dlp_path.touch()
    deno_path.touch()

    selected_height = 720

    video_info = {
        "requested_formats": [
            {
                "format_id": "136",
                "filesize": 7694487,
            },
            {
                "format_id": "140",
                "filesize": 974912,
            },
        ],
    }

    process_result = MagicMock()
    process_result.returncode = 0
    process_result.stdout = json.dumps(video_info)
    process_result.stderr = ""

    with patch.object(
        gui.subprocess,
        "run",
        return_value=process_result,
    ) as run_mock:
        application.run_size_estimation(
            url,
            selected_height,
        )

    # yt-dlpのサイズ推定コマンドを検証する。
    run_mock.assert_called_once()

    command = run_mock.call_args.args[0]

    assert command[0] == str(yt_dlp_path)
    assert command[-1] == url

    assert "--ignore-config" in command
    assert "--dump-single-json" in command
    assert "--skip-download" in command

    assert command.count("--no-playlist") == (
        1 if expected_no_playlist else 0
    )

    assert "--yes-playlist" not in command
    assert "--flat-playlist" not in command

    # 選択画質に応じたフォーマット指定を検証する。
    assert command.count("-f") == 1

    format_selector = command[command.index("-f") + 1]

    if expected_no_playlist:
        assert format_selector == (
            "bv*[vcodec^=avc1][height<=720]"
            "+ba[acodec^=mp4a]/"
            "b[vcodec^=avc1][acodec^=mp4a]"
            "[height<=720]"
        )

        assert "--no-js-runtimes" in command
        assert "--js-runtimes" in command
        assert f"deno:{deno_path}" in command
        assert "--cookies-from-browser" in command
        assert "firefox" in command

    else:
        assert format_selector == (
            "bv*[height<=720]"
            "+ba/b[height<=720]"
        )

        assert "--no-js-runtimes" not in command
        assert "--js-runtimes" not in command
        assert "--cookies-from-browser" not in command

    # 推定ファイルサイズが正しく格納されることを確認する。
    result = application.size_results.get_nowait()

    assert result == (
        url,
        selected_height,
        8669399,
    )

    assert application.size_results.empty()


@pytest.mark.parametrize(
    ("url", "expected_no_playlist", "existing_file"),
    [
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            True,
            False,
            id="short-url-with-mix",
        ),
        pytest.param(
            "https://www.youtube.com/watch?v=_MmxZarekVk&list=RD_MmxZarekVk",
            True,
            False,
            id="watch-url-with-mix",
        ),
        pytest.param(
            "https://youtu.be/_MmxZarekVk?list=RD_MmxZarekVk",
            True,
            True,
            id="existing-file-skip",
        ),
        pytest.param(
            "https://tver.jp/episodes/test123",
            False,
            False,
            id="tver-url",
        ),
    ],
)
def test_run_download_single_video(
    tmp_path: Path,
    url: str,
    expected_no_playlist: bool,
    existing_file: bool,
) -> None:
    """単体動画のダウンロードコマンドと処理結果を検証する。"""
    application = object.__new__(gui.MediaDockGUI)

    application.application_directory = tmp_path
    application.download_results = queue.Queue()
    application.download_progress = queue.Queue()
    application.cancel_requested = threading.Event()
    application.download_process_lock = threading.Lock()
    application.download_process = None
    application.download_process_termination_requested = False

    # テスト用の外部ツールを準備する。
    tools_directory = tmp_path / "tools"
    tools_directory.mkdir()

    yt_dlp_path = tools_directory / "yt-dlp.exe"
    deno_path = tools_directory / "deno.exe"

    yt_dlp_path.touch()
    deno_path.touch()

    ffmpeg_path = tools_directory / "ffmpeg"
    ffmpeg_path.mkdir()

    (ffmpeg_path / "ffmpeg.exe").touch()

    # テスト用の保存先を準備する。
    output_directory = tmp_path / "downloads"
    output_directory.mkdir()

    expected_file = output_directory / "テスト動画 [test123].mp4"

    if existing_file:
        expected_file.touch()

    selected_height = 720

    # ファイル名確認処理の戻り値を準備する。
    filename_result = MagicMock()
    filename_result.returncode = 0
    filename_result.stdout = f"{expected_file}\n"
    filename_result.stderr = ""

    # ダウンロードプロセスの戻り値を準備する。
    process = MagicMock()

    process.stdout = iter(
        [
            "MEDIADOCK_PROGRESS:25.0%\n",
            "MEDIADOCK_PROGRESS:50.0%\n",
            "MEDIADOCK_PROGRESS:100.0%\n",
        ]
    )

    process.wait.return_value = 0
    process.returncode = 0

    process.__enter__.return_value = process
    process.__exit__.return_value = False

    with (
        patch.object(
            gui,
            "download_yt_dlp",
            return_value=yt_dlp_path,
        ),
        patch.object(
            gui,
            "download_ffmpeg",
            return_value=ffmpeg_path,
        ),
        patch.object(
            gui.subprocess,
            "run",
            return_value=filename_result,
        ) as run_mock,
        patch.object(
            gui.subprocess,
            "Popen",
            return_value=process,
        ) as popen_mock,
    ):
        application.run_download(
            url,
            selected_height,
            output_directory,
        )

    # ファイル名確認コマンドを検証する。
    run_mock.assert_called_once()

    filename_command = run_mock.call_args.args[0]

    assert filename_command[0] == str(yt_dlp_path)
    assert filename_command[-1] == url

    assert "--simulate" in filename_command
    assert "--print" in filename_command
    assert (
        filename_command[filename_command.index("--print") + 1]
        == "filename"
    )

    assert filename_command.count("--no-playlist") == (
        1 if expected_no_playlist else 0
    )

    assert "--yes-playlist" not in filename_command
    assert "--flat-playlist" not in filename_command

    # 既存ファイルが存在する場合の処理を検証する。
    if existing_file:
        popen_mock.assert_not_called()
        process.wait.assert_not_called()

        success, message = application.download_results.get_nowait()

        assert success is True
        assert message == (
            "既存ファイルが見つかったためスキップしました。\n"
            f"{expected_file}"
        )

        assert expected_file.is_file()
        assert application.download_progress.empty()
        assert application.download_results.empty()
        assert application.download_process is None

        return

    # ダウンロードコマンドを検証する。
    popen_mock.assert_called_once()

    download_command = popen_mock.call_args.args[0]

    assert download_command[0] == str(yt_dlp_path)
    assert download_command[-1] == url

    assert "--simulate" not in download_command
    assert "--print" not in download_command

    assert "--newline" in download_command
    assert "--progress-template" in download_command
    assert "--embed-thumbnail" in download_command

    assert download_command.count("--no-playlist") == (
        1 if expected_no_playlist else 0
    )

    assert "--yes-playlist" not in download_command
    assert "--flat-playlist" not in download_command

    # 両方のコマンドで共通オプションを検証する。
    for command in (filename_command, download_command):
        assert "--ignore-config" in command

        assert command.count("-f") == 1

        assert (
            command[command.index("--ffmpeg-location") + 1]
            == str(ffmpeg_path)
        )

        assert (
            command[command.index("--merge-output-format") + 1]
            == "mp4"
        )

        assert command[command.index("-o") + 1] == str(
            output_directory / "%(title)s [%(id)s].%(ext)s"
        )

        format_selector = command[command.index("-f") + 1]

        if expected_no_playlist:
            assert format_selector == (
                "bv*[vcodec^=avc1][height<=720]"
                "+ba[acodec^=mp4a]/"
                "b[vcodec^=avc1][acodec^=mp4a]"
                "[height<=720]"
            )

            assert "--no-js-runtimes" in command
            assert "--js-runtimes" in command
            assert f"deno:{deno_path}" in command
            assert "--cookies-from-browser" in command
            assert "firefox" in command

        else:
            assert format_selector == (
                "bv*[height<=720]"
                "+ba/b[height<=720]"
            )

            assert "--no-js-runtimes" not in command
            assert "--js-runtimes" not in command
            assert "--cookies-from-browser" not in command

    # ダウンロード進捗を検証する。
    assert application.download_progress.get_nowait() == 25.0
    assert application.download_progress.get_nowait() == 50.0
    assert application.download_progress.get_nowait() == 100.0
    assert application.download_progress.empty()

    # ダウンロード完了後の状態を検証する。
    process.wait.assert_called_once_with()

    assert application.download_process is None

    assert application.download_process_termination_requested is False

    success, message = application.download_results.get_nowait()

    assert success is True
    assert message == (
        f"ダウンロードが完了しました。\n{expected_file}"
    )

    assert application.download_results.empty()
