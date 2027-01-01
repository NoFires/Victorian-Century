"""Stage VC, standalone resources, or music pack locally. Only --upload contacts Steam."""
import argparse
import ctypes as ct
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path


def export_commit(root, commit, paths, dest):
    def git(*args):
        result = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=root,
                                env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        return result.stdout.decode().strip()

    sha = git("rev-parse", "--verify", "--end-of-options", f"{commit}^{{commit}}")
    archive = dest / "candidate.tar"
    git("archive", "--format=tar", f"--output={archive}", sha, "--", *paths)
    with tarfile.open(archive) as tree:
        if any(not (item.isfile() or item.isdir()) for item in tree):
            raise ValueError("Only regular files and directories may be released")
        tree.extractall(dest, filter="data")
    archive.unlink()
    return sha


def stage(root, version, output, *, resources=False, commit="HEAD", description=False):
    if any(output.resolve().is_relative_to((root / folder).resolve())
           for folder in ("vc", "real-resources", "music-pack")):
        raise ValueError("Preview must be outside all mod folders")
    if resources and description:
        raise ValueError("The VC description cannot be applied to standalone resources")

    paths = ["real-resources", "workshop/real-resources.md"] if resources else ["vc", "CHANGELOG.md"]
    if description:
        paths.append("workshop/description_zh_CN.bbcode")
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp)
        sha = export_commit(root, commit, ["LICENSE", *paths], source)
        text = None
        if description:
            text = (source / "workshop/description_zh_CN.bbcode").read_text(encoding="utf-8-sig").strip()
            if not text or "\0" in text:
                raise ValueError("Invalid Chinese description")
        stage_files(source, version, output, resources=resources)
    (output / "commit.txt").write_text(sha + "\n", encoding="ascii")
    print(f"Commit: {sha}")
    return text


def stage_files(root, version, output, *, resources=False):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected vMAJOR.MINOR.PATCH")
    mod = root / ("real-resources" if resources else "vc")
    meta = mod / ".metadata/metadata.json"
    if not meta.is_file():
        raise ValueError(f"Missing {mod.name}/.metadata/metadata.json")
    metadata = json.loads(meta.read_text(encoding="utf-8-sig"))
    if not isinstance(metadata, dict) or metadata.get("version") != version[1:] or not metadata.get("name"):
        raise ValueError("Missing name or mismatched metadata version")
    changelog = "workshop/real-resources.md" if resources else "CHANGELOG.md"
    log = (root / changelog).read_text(encoding="utf-8-sig")
    sections = re.split(r"^##[ \t]+", log, flags=re.M)
    matches = [s.partition("\n")[2].strip() for s in sections[1:]
               if s.partition("\n")[0].strip() == version]
    if len(matches) != 1 or not matches[0] or "\0" in matches[0]:
        raise ValueError(f"Expected one non-empty '## {version}' section in {changelog}")
    count = stage_content(mod, output, resources=resources)
    shutil.copyfile(root / "LICENSE", output / "content/LICENSE")
    (output / "changenote.txt").write_bytes((version + "\n" + matches[0]).encode())
    print(f"{version}: staged {count} files")


def stage_content(mod, output, *, resources=False):
    if any(p.is_symlink() or p.is_junction() for p in (mod, *mod.rglob("*"))):
        raise ValueError(f"Links are not allowed in {mod.name}/")
    if output.resolve().is_relative_to(mod.resolve()):
        raise ValueError(f"Output must be outside {mod.name}/")
    files = []
    for path in mod.rglob("*"):
        rel = path.relative_to(mod)
        if not path.is_file() or path.name in {".gitkeep", ".DS_Store", "Thumbs.db"}:
            continue
        if any(part.startswith(".") and part != ".metadata" for part in rel.parts):
            continue
        if any(part.lower() in {"tests", "scripted_tests", "tools", "logs", "__pycache__"}
               for part in rel.parts) or path.suffix.lower() in {
                ".log", ".v3", ".dmp", ".exe", ".dll", ".ps1", ".py", ".bat", ".cmd", ".bak", ".pyc"}:
            continue
        with path.open("rb") as source:
            prefix = source.read(43)
        if prefix.startswith(b"version https://git-lfs.github.com/spec/"):
            raise ValueError(f"Unresolved Git LFS file: {rel}")
        files.append(rel)
    if resources and not any(p.parent == Path("map_data/state_regions") and p.suffix == ".txt"
                             and (mod / p).stat().st_size for p in files):
        raise ValueError("Missing standalone resource maps")
    if not any(p.parts[0] in {"events", "common"} and p.suffix == ".txt"
               and (mod / p).stat().st_size for p in files):
        raise ValueError("No VC gameplay scripts found")
    output.mkdir(parents=True, exist_ok=False)
    for rel in files:
        target = output / "content" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mod / rel, target)
    return len(files)


APP_ID = 529340
ITEM_ID = 3219394272
RESOURCES_ID = 3459869359
MUSIC_PACK_ID = 3786340653
EITEM_PREVIEW_TYPE_IMAGE = 0
MAX_STEAM_TITLE_BYTES = 128
MAX_STEAM_DESCRIPTION_BYTES = 8000
MAX_THUMBNAIL_IMAGE_BYTES = 1 * 1024 * 1024
MAX_PREVIEW_IMAGE_BYTES = 2 * 1024 * 1024
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def load_locales(locales_path):
    locales_path = Path(locales_path)
    if not locales_path.is_file():
        raise ValueError(f"Missing locales manifest: {locales_path}")
    raw = json.loads(locales_path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("locales.json must be a non-empty list")
    seen_langs = set()
    entries = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Invalid locale entry")
        lang = str(item.get("steam_language", "")).strip()
        title = str(item.get("title", "")).strip()
        rel_file = str(item.get("file", "")).strip()
        if not lang or not title or not rel_file:
            raise ValueError(f"Incomplete locale entry: {item}")
        if lang in seen_langs:
            raise ValueError(f"Duplicate steam_language: {lang}")
        seen_langs.add(lang)
        if "\0" in lang or "\0" in title:
            raise ValueError(f"Null byte in locale metadata: {lang}")
        if len(title.encode("utf-8")) > MAX_STEAM_TITLE_BYTES:
            raise ValueError(f"Title exceeds {MAX_STEAM_TITLE_BYTES} UTF-8 bytes: {lang}")
        desc_path = (locales_path.parent / rel_file).resolve()
        if not desc_path.is_relative_to(locales_path.parent.resolve()) or not desc_path.is_file():
            raise ValueError(f"Missing locale description file: {rel_file}")
        description = desc_path.read_text(encoding="utf-8-sig").strip()
        if not description or "\0" in description:
            raise ValueError(f"Invalid description in {rel_file}")
        desc_bytes = len(description.encode("utf-8"))
        if desc_bytes >= MAX_STEAM_DESCRIPTION_BYTES:
            raise ValueError(
                f"Description exceeds {MAX_STEAM_DESCRIPTION_BYTES} UTF-8 bytes: {rel_file} ({desc_bytes} bytes)"
            )
        entries.append({
            "steam_language": lang,
            "title": title,
            "description": description,
            "file": rel_file,
        })
    return entries


def validate_preview_image(image_path, *, max_bytes=MAX_PREVIEW_IMAGE_BYTES):
    path = Path(image_path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Invalid preview image: {path}")
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError(f"Unsupported preview image format: {path.name}")
    size = path.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ValueError(f"Preview image size out of range (<={max_bytes} bytes): {path.name} ({size} bytes)")
    return path.resolve()


def collect_preview_images(preview_dir):
    directory = Path(preview_dir)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(f"Invalid preview directory: {directory}")
    images = [validate_preview_image(p, max_bytes=MAX_PREVIEW_IMAGE_BYTES) for p in sorted(directory.iterdir())
              if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
    if not images:
        raise ValueError(f"No JPG/PNG preview images found in {directory}")
    return images


def _validate_soundtrack_rel(rel, source_label):
    if not rel or "\0" in rel or "\\" in rel:
        raise ValueError(f"Invalid soundtrack path in {source_label}: {rel!r}")
    parts = rel.split("/")
    if parts[0] != "soundtrack" or len(parts) < 2 or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"Soundtrack path must stay inside soundtrack/ in {source_label}: {rel}")
    return rel


def collect_music_track_audio(music_dir):
    music_dir = Path(music_dir)
    if not music_dir.is_dir():
        raise ValueError("Missing music/ directory in candidate music-pack/")
    txt_files = sorted(p for p in music_dir.glob("*.txt") if p.is_file())
    if not txt_files:
        raise ValueError("No music/*.txt definitions found in candidate music-pack/")
    audio = set()
    for path in txt_files:
        text = path.read_text(encoding="utf-8-sig")
        cleaned = re.sub(r"#[^\n]*", "", text)
        for rel in re.findall(r'\bmusic\s*=\s*"file:/([^"]+)"', cleaned):
            audio.add(_validate_soundtrack_rel(rel, path.name))
    if not audio:
        raise ValueError("No track audio definitions found in candidate music/*.txt")
    return audio


def parse_soundtrack_manifest(manifest_path):
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise ValueError(f"Missing soundtrack manifest: {manifest_path}")
    expected = {}
    for lineno, raw_line in enumerate(manifest_path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw_line.strip():
            continue
        if "  " not in raw_line:
            raise ValueError(f"Invalid soundtrack.sha256 entry on line {lineno}")
        digest, rel = raw_line.split("  ", 1)
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid SHA-256 digest on line {lineno} of soundtrack.sha256")
        _validate_soundtrack_rel(rel, f"soundtrack.sha256:{lineno}")
        if rel in expected:
            raise ValueError(f"Duplicate path in soundtrack.sha256: {rel}")
        expected[rel] = digest
    if not expected:
        raise ValueError("Soundtrack manifest is empty")
    return expected


def collect_music_pack_candidate(repo_music):
    repo_music = Path(repo_music)
    if repo_music.is_symlink() or repo_music.is_junction() or not repo_music.is_dir():
        raise ValueError(f"Missing candidate music-pack/ directory: {repo_music}")
    if any(p.is_symlink() or p.is_junction() for p in repo_music.rglob("*")):
        raise ValueError("Links are not allowed in candidate music-pack/")
    if (repo_music / "gui").exists():
        raise ValueError("Candidate music-pack/ must not contain gui/")

    expected_non_audio = {}
    for path in sorted(repo_music.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_music).as_posix()
        if rel.startswith("soundtrack/"):
            if path.name != ".gitkeep":
                raise ValueError(f"Candidate music-pack/ must not contain soundtrack file: {rel}")
            continue
        if path.name in {".gitkeep", ".DS_Store", "Thumbs.db"}:
            continue
        with path.open("rb") as source:
            prefix = source.read(43)
        if prefix.startswith(b"version https://git-lfs.github.com/spec/"):
            raise ValueError(f"Unresolved Git LFS file in candidate music-pack/: {rel}")
        expected_non_audio[rel] = path

    meta_path = expected_non_audio.get(".metadata/metadata.json")
    if meta_path is None:
        raise ValueError("Missing .metadata/metadata.json in candidate music-pack/")
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    if not isinstance(meta, dict) or any(
            not isinstance(meta.get(field), str) or not meta[field].strip()
            for field in ("name", "id", "version")):
        raise ValueError("Invalid metadata.json in candidate music-pack/ (require non-empty name, id, version)")
    return expected_non_audio


def verify_music_pack_content(root, content_dir):
    root = Path(root)
    content = Path(content_dir)
    if content.is_symlink() or content.is_junction() or not content.is_dir():
        raise ValueError(f"Invalid music pack content directory: {content}")
    if any(p.is_symlink() or p.is_junction() for p in content.rglob("*")):
        raise ValueError("Links are not allowed in music pack content directory")
    if (content / "gui").exists():
        raise ValueError("Music pack must not contain gui/ (conflicts with VC frontend DLC UI)")
    repo_music = (root / "music-pack").resolve()
    if content.resolve().is_relative_to(repo_music):
        raise ValueError("Music pack content must point to a local build folder containing audio, not repo music-pack/")

    expected_non_audio = collect_music_pack_candidate(repo_music)
    defined_audio = collect_music_track_audio(repo_music / "music")
    expected_audio = parse_soundtrack_manifest(root / "workshop/soundtrack.sha256")

    missing_in_manifest = sorted(defined_audio - set(expected_audio))
    extra_in_manifest = sorted(set(expected_audio) - defined_audio)
    if missing_in_manifest:
        raise ValueError(
            f"Soundtrack manifest missing {len(missing_in_manifest)} track(s) defined in music/*.txt "
            f"(e.g. {missing_in_manifest[0]})"
        )
    if extra_in_manifest:
        raise ValueError(
            f"Soundtrack manifest has {len(extra_in_manifest)} unreferenced track(s) not in music/*.txt "
            f"(e.g. {extra_in_manifest[0]})"
        )

    actual_non_audio = set()
    actual_audio = set()
    actual_dirs = set()
    for path in content.rglob("*"):
        rel = path.relative_to(content).as_posix()
        if path.is_dir():
            actual_dirs.add(rel)
        elif path.is_file():
            if rel.startswith("soundtrack/"):
                actual_audio.add(rel)
            else:
                actual_non_audio.add(rel)
        else:
            raise ValueError(f"Unsupported non-regular entry in music pack content directory: {rel}")

    missing_non_audio = sorted(set(expected_non_audio) - actual_non_audio)
    extra_non_audio = sorted(actual_non_audio - set(expected_non_audio))
    if missing_non_audio:
        raise ValueError(
            f"Missing {len(missing_non_audio)} non-audio release file(s) vs candidate music-pack/ "
            f"(e.g. {missing_non_audio[0]})"
        )
    if extra_non_audio:
        raise ValueError(
            f"Unexpected {len(extra_non_audio)} unapproved file(s) in music pack content directory "
            f"(e.g. {extra_non_audio[0]})"
        )

    expected_dirs = set()
    for rel in (*expected_non_audio, *expected_audio):
        parent = Path(rel).parent
        while parent != Path("."):
            expected_dirs.add(parent.as_posix())
            parent = parent.parent
    extra_dirs = sorted(actual_dirs - expected_dirs)
    if extra_dirs:
        raise ValueError(f"Unexpected directory in music pack content directory: {extra_dirs[0]}")

    for rel, expected_path in expected_non_audio.items():
        if not filecmp.cmp(expected_path, content / rel, shallow=False):
            raise ValueError(f"Content mismatch vs candidate music-pack/: {rel}")

    soundtrack_dir = content / "soundtrack"
    if not soundtrack_dir.is_dir():
        raise ValueError("Missing soundtrack/ directory in music pack content directory")
    missing_audio = sorted(set(expected_audio) - actual_audio)
    extra_audio = sorted(actual_audio - set(expected_audio))
    if missing_audio:
        raise ValueError(f"Missing {len(missing_audio)} audio files vs soundtrack.sha256 (e.g. {missing_audio[0]})")
    if extra_audio:
        raise ValueError(f"Unexpected {len(extra_audio)} extra audio files vs soundtrack.sha256 (e.g. {extra_audio[0]})")
    for rel, expected_sha in expected_audio.items():
        h = hashlib.sha256()
        with (content / rel).open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != expected_sha:
            raise ValueError(f"SHA-256 mismatch for {rel}")
    return content.resolve(), len(expected_audio)


class SubmitResult(ct.Structure):
    _fields_ = [("result", ct.c_int32), ("agreement", ct.c_bool), ("item", ct.c_uint64)]


def steam_api(game):
    if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8:
        raise RuntimeError("Upload requires 64-bit Python on Windows")
    if game is None:
        import runpy
        lookup = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                    ".agents/skills/vic3-modding/scripts/vic3_docs.py"))
        game = lookup["resolve"](None, "VIC3_GAME", lookup["game_candidates"](), "common")
    if not game:
        raise ValueError("Specify --game pointing to Victoria 3/game")
    dll = ct.CDLL(str(game.resolve().parent / "binaries" / "steam_api64.dll"))
    ptr, handle, string, flag = ct.c_void_p, ct.c_uint64, ct.c_char_p, ct.c_bool
    signatures = {
        "Init": (flag,), "Shutdown": (None,), "RunCallbacks": (None,),
        "SteamUGC_v016": (ptr,), "SteamUtils_v010": (ptr,),
        "ISteamUGC_StartItemUpdate": (handle, ptr, ct.c_uint32, handle),
        "ISteamUGC_SetItemContent": (flag, ptr, handle, string),
        "ISteamUGC_SetItemUpdateLanguage": (flag, ptr, handle, string),
        "ISteamUGC_SetItemTitle": (flag, ptr, handle, string),
        "ISteamUGC_SetItemDescription": (flag, ptr, handle, string),
        "ISteamUGC_SetItemPreview": (flag, ptr, handle, string),
        "ISteamUGC_AddItemPreviewFile": (flag, ptr, handle, string, ct.c_int),
        "ISteamUGC_SubmitItemUpdate": (handle, ptr, handle, string),
        "ISteamUtils_IsAPICallCompleted": (flag, ptr, handle, ct.POINTER(flag)),
        "ISteamUtils_GetAPICallResult": (flag, ptr, handle, ptr, ct.c_int, ct.c_int, ct.POINTER(flag)),
    }
    for name, (result, *args) in signatures.items():
        func = getattr(dll, "SteamAPI_" + name)
        func.restype, func.argtypes = result, args
    os.environ["SteamAppId"] = os.environ["SteamGameId"] = str(APP_ID)
    return dll


def _submit_update(api, ugc, utils, handle, notes, item_id):
    call = api.SteamAPI_ISteamUGC_SubmitItemUpdate(ugc, handle, notes)
    if not call:
        raise RuntimeError("SubmitItemUpdate failed")
    deadline = time.monotonic() + 900
    failed = ct.c_bool()
    while time.monotonic() < deadline:
        api.SteamAPI_RunCallbacks()
        if api.SteamAPI_ISteamUtils_IsAPICallCompleted(utils, call, ct.byref(failed)):
            result = SubmitResult()
            if failed.value or not api.SteamAPI_ISteamUtils_GetAPICallResult(
                    utils, call, ct.byref(result), ct.sizeof(result), 3404, ct.byref(failed)
            ) or failed.value:
                raise RuntimeError("Steam callback failed. Check Workshop before retrying")
            if result.result != 1 or result.agreement or result.item != item_id:
                raise RuntimeError(f"Check Workshop: EResult={result.result}, "
                                   f"agreement={result.agreement}, item={result.item}")
            return
        time.sleep(0.25)
    raise TimeoutError("Upload status unknown. Check Workshop before retrying")


def upload(api, bundle, description, item_id):
    if not api.SteamAPI_Init():
        raise RuntimeError("Check that the Steam desktop client is logged in")
    try:
        ugc = api.SteamAPI_SteamUGC_v016()
        utils = api.SteamAPI_SteamUtils_v010()
        if not ugc or not utils:
            raise RuntimeError("Steam interfaces unavailable")
        handle = api.SteamAPI_ISteamUGC_StartItemUpdate(ugc, APP_ID, item_id)
        if handle in (0, 2**64 - 1):
            raise RuntimeError("StartItemUpdate failed")
        content = str((bundle / "content").resolve()).encode()
        if not api.SteamAPI_ISteamUGC_SetItemContent(ugc, handle, content):
            raise RuntimeError("SetItemContent failed")
        if description is not None:
            if not api.SteamAPI_ISteamUGC_SetItemUpdateLanguage(ugc, handle, b"schinese"):
                raise RuntimeError("Cannot select Simplified Chinese")
            if not api.SteamAPI_ISteamUGC_SetItemDescription(ugc, handle, description.encode()):
                raise RuntimeError("SetItemDescription failed")
        notes = (bundle / "changenote.txt").read_bytes()
        _submit_update(api, ugc, utils, handle, notes, item_id)
    finally:
        api.SteamAPI_Shutdown()


def upload_music_pack(api, *, item_id=MUSIC_PACK_ID, content_dir=None, preview_file=None,
                      add_previews=(), locales=(), changenote=""):
    if not any((content_dir, preview_file, add_previews, locales)):
        raise ValueError("Specify at least one of --content, --preview, --add-previews, or --locales")
    if "\0" in changenote:
        raise ValueError("Invalid changenote")
    if not api.SteamAPI_Init():
        raise RuntimeError("Check that the Steam desktop client is logged in")
    try:
        ugc = api.SteamAPI_SteamUGC_v016()
        utils = api.SteamAPI_SteamUtils_v010()
        if not ugc or not utils:
            raise RuntimeError("Steam interfaces unavailable")

        def apply_assets(handle):
            if content_dir is not None:
                if not api.SteamAPI_ISteamUGC_SetItemContent(ugc, handle, str(Path(content_dir).resolve()).encode()):
                    raise RuntimeError("SetItemContent failed")
            if preview_file is not None:
                if not api.SteamAPI_ISteamUGC_SetItemPreview(ugc, handle, str(Path(preview_file).resolve()).encode()):
                    raise RuntimeError("SetItemPreview failed")
            for img in add_previews:
                if not api.SteamAPI_ISteamUGC_AddItemPreviewFile(
                        ugc, handle, str(Path(img).resolve()).encode(), EITEM_PREVIEW_TYPE_IMAGE):
                    raise RuntimeError(f"AddItemPreviewFile failed: {img}")

        if not locales:
            handle = api.SteamAPI_ISteamUGC_StartItemUpdate(ugc, APP_ID, item_id)
            if handle in (0, 2**64 - 1):
                raise RuntimeError("StartItemUpdate failed")
            apply_assets(handle)
            _submit_update(api, ugc, utils, handle, changenote.encode("utf-8"), item_id)
            return

        for idx, loc in enumerate(locales):
            handle = api.SteamAPI_ISteamUGC_StartItemUpdate(ugc, APP_ID, item_id)
            if handle in (0, 2**64 - 1):
                raise RuntimeError(f"StartItemUpdate failed ({loc['steam_language']})")
            if idx == 0:
                apply_assets(handle)
            lang = loc["steam_language"].encode("utf-8")
            if not api.SteamAPI_ISteamUGC_SetItemUpdateLanguage(ugc, handle, lang):
                raise RuntimeError(f"Cannot select language: {loc['steam_language']}")
            if not api.SteamAPI_ISteamUGC_SetItemTitle(ugc, handle, loc["title"].encode("utf-8")):
                raise RuntimeError(f"SetItemTitle failed ({loc['steam_language']})")
            if not api.SteamAPI_ISteamUGC_SetItemDescription(ugc, handle, loc["description"].encode("utf-8")):
                raise RuntimeError(f"SetItemDescription failed ({loc['steam_language']})")
            notes = changenote.encode("utf-8") if idx == 0 else b""
            _submit_update(api, ugc, utils, handle, notes, item_id)
            print(f"  [OK] {loc['steam_language']} ({len(loc['description'])} chars)")
    finally:
        api.SteamAPI_Shutdown()


def main(root, argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?", help="e.g. v1.2.3 (no Git tag required)")
    parser.add_argument("output", nargs="?", type=Path, help="New folder for a local preview")
    parser.add_argument("--commit", default=None, help="Git commit to stage or verify against (default: HEAD)")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--description", action="store_true", help="Replace Chinese description (main VC mod)")
    parser.add_argument("--game", type=Path, help="Victoria 3/game directory")
    parser.add_argument("--resources", action="store_true", help="Standalone resource edition")
    parser.add_argument("--music-pack", action="store_true", help="Manage standalone Music Pack (3786340653)")
    parser.add_argument("--content", type=Path, help="Local built music pack folder (must match soundtrack.sha256)")
    parser.add_argument("--locales", action="store_true", help="Sync all languages from workshop/music-pack/locales.json")
    parser.add_argument("--preview", type=Path, help="Update primary Workshop thumbnail image")
    parser.add_argument("--add-previews", type=Path, help="Directory of JPG/PNG preview images to append")
    parser.add_argument("--changenote", default="", help="Workshop changenote text for --music-pack")
    args = parser.parse_args(argv)

    if args.music_pack:
        if args.resources:
            parser.error("--music-pack cannot be combined with --resources")
        if args.description:
            parser.error("Use --locales with --music-pack instead of --description")
        if args.output:
            parser.error("--music-pack does not stage into output; use --content for local audio folder")
        if not any((args.content is not None, args.preview is not None, args.add_previews is not None, args.locales)):
            parser.error("--music-pack requires at least one of --content, --locales, --preview, or --add-previews")
        if args.commit is not None and not (args.content is not None or args.locales):
            parser.error("--commit with --music-pack requires --content or --locales")
        if args.content is not None and any(
                args.content.resolve().is_relative_to((root / folder).resolve())
                for folder in ("vc", "real-resources", "music-pack")):
            raise ValueError("Music pack content must point to a local build folder containing audio, not a repo mod folder")

        commit = "HEAD" if args.commit is None else args.commit
        export_paths = []
        if args.content is not None:
            export_paths.extend(("music-pack", "workshop/soundtrack.sha256"))
        if args.locales:
            export_paths.append("workshop/music-pack")

        content_dir = None
        audio_count = 0
        locales = []
        candidate_sha = None
        if export_paths:
            with tempfile.TemporaryDirectory() as temp:
                source = Path(temp)
                candidate_sha = export_commit(root, commit, export_paths, source)
                if args.content is not None:
                    content_dir, audio_count = verify_music_pack_content(source, args.content)
                if args.locales:
                    locales = load_locales(source / "workshop/music-pack/locales.json")

        preview_file = (validate_preview_image(args.preview, max_bytes=MAX_THUMBNAIL_IMAGE_BYTES)
                        if args.preview is not None else None)
        add_previews = collect_preview_images(args.add_previews) if args.add_previews is not None else []
        changenote = args.changenote or (args.version or "")
        if "\0" in changenote:
            raise ValueError("Invalid changenote")
        if candidate_sha:
            print(f"Commit: {candidate_sha}")
        print(f"Workshop {MUSIC_PACK_ID} (Music Pack) summary:")
        print(f"  content     : {content_dir} ({audio_count} verified audio files, candidate non-audio matched)"
              if content_dir else "  content     : keep")
        print(f"  preview     : {preview_file}" if preview_file else "  preview     : keep")
        print(f"  add_previews: {len(add_previews)} images" if add_previews else "  add_previews: none")
        print(f"  locales     : {len(locales)} languages" if locales else "  locales     : keep")
        print(f"  changenote  : {changenote or '(empty)'}")
        if not args.upload:
            print("Dry-run validation passed (offline).")
            return
        if input(f"Type {MUSIC_PACK_ID} to upload: ").strip() != str(MUSIC_PACK_ID):
            raise SystemExit("Cancelled")
        upload_music_pack(
            steam_api(args.game),
            item_id=MUSIC_PACK_ID,
            content_dir=content_dir,
            preview_file=preview_file,
            add_previews=add_previews,
            locales=locales,
            changenote=changenote,
        )
        print(f"Updated https://steamcommunity.com/sharedfiles/filedetails/?id={MUSIC_PACK_ID}")
        return

    if any((args.content is not None, args.locales, args.preview is not None, args.add_previews is not None, args.changenote)):
        parser.error("--content, --locales, --preview, --add-previews, and --changenote require --music-pack")
    if not args.version:
        parser.error("version is required unless --music-pack is specified")

    commit = "HEAD" if args.commit is None else args.commit
    item_id = RESOURCES_ID if args.resources else ITEM_ID
    if args.resources and args.description:
        parser.error("The VC description cannot be applied to standalone resources")
    if not args.upload:
        if args.description:
            parser.error("--description requires --upload")
        dist = root / "dist/real-resources" if args.resources else root / "dist"
        output = args.output or dist / args.version
        stage(root, args.version, output, resources=args.resources, commit=commit)
        print(f"Preview only: {output.resolve()}")
        return
    if args.output:
        parser.error("Upload always stages a fresh copy; omit output")
    with tempfile.TemporaryDirectory() as temp:
        bundle = Path(temp) / "vc"
        description = stage(root, args.version, bundle, resources=args.resources,
                            commit=commit, description=args.description)
        print((bundle / "changenote.txt").read_text(encoding="utf-8"))
        print(f"Workshop {item_id} | Chinese description: {'REPLACE' if description else 'keep'}")
        if input(f"Type {item_id} to upload: ").strip() != str(item_id):
            raise SystemExit("Cancelled")
        upload(steam_api(args.game), bundle, description, item_id)
        print(f"Updated https://steamcommunity.com/sharedfiles/filedetails/?id={item_id}")


if __name__ == "__main__":
    try:
        main(Path(__file__).resolve().parents[1])
    except (OSError, ValueError, RuntimeError, AttributeError, tarfile.TarError) as exc:
        raise SystemExit(str(exc))
