"""Stage VC or standalone resources locally. Only --upload contacts Steam."""
import argparse
import ctypes as ct
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path


def stage(root, version, output, *, resources=False):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected vMAJOR.MINOR.PATCH")
    mod = root / ("real-resources" if resources else "mod")
    if resources and not any((mod / "map_data/state_regions").glob("*.txt")):
        raise ValueError("Missing standalone resource maps")
    if any(output.resolve().is_relative_to((root / folder).resolve())
           for folder in ("mod", "real-resources", "music-pack")):
        raise ValueError("Preview must be outside all mod folders")
    meta = mod / ".metadata/metadata.json"
    if not meta.is_file():
        raise ValueError("Missing mod/.metadata/metadata.json")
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
    count = stage_content(mod, output)
    shutil.copyfile(root / "LICENSE", output / "content/LICENSE")
    (output / "changenote.txt").write_bytes((version + "\n" + matches[0]).encode())
    print(f"{version}: staged {count} files")


def stage_content(mod, output):
    if any(p.is_symlink() or p.is_junction() for p in (mod, *mod.rglob("*"))):
        raise ValueError("Links are not allowed in mod/")
    if output.resolve().is_relative_to(mod.resolve()):
        raise ValueError("Output must be outside mod/")
    files = []
    for path in mod.rglob("*"):
        rel = path.relative_to(mod)
        if not path.is_file() or path.name in {".gitkeep", ".DS_Store", "Thumbs.db"}:
            continue
        if any(part.startswith(".") and part != ".metadata" for part in rel.parts):
            continue
        if any(part.lower() in {"tests", "scripted_tests", "tools", "logs", ".git"}
               for part in rel.parts) or path.suffix.lower() in {".log", ".v3", ".dmp", ".exe", ".dll", ".ps1", ".py", ".bat", ".cmd"}:
            continue
        with path.open("rb") as source:
            prefix = source.read(43)
        if prefix.startswith(b"version https://git-lfs.github.com/spec/"):
            raise ValueError(f"Unresolved Git LFS file: {rel}")
        files.append(rel)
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
        "ISteamUGC_SetItemDescription": (flag, ptr, handle, string),
        "ISteamUGC_SubmitItemUpdate": (handle, ptr, handle, string),
        "ISteamUtils_IsAPICallCompleted": (flag, ptr, handle, ct.POINTER(flag)),
        "ISteamUtils_GetAPICallResult": (flag, ptr, handle, ptr, ct.c_int, ct.c_int, ct.POINTER(flag)),
    }
    for name, (result, *args) in signatures.items():
        func = getattr(dll, "SteamAPI_" + name)
        func.restype, func.argtypes = result, args
    os.environ["SteamAppId"] = os.environ["SteamGameId"] = str(APP_ID)
    return dll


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
    finally:
        api.SteamAPI_Shutdown()


def main(root, argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="e.g. v1.2.3 (no Git tag required)")
    parser.add_argument("output", nargs="?", type=Path, help="New folder for a local preview")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--description", action="store_true", help="Replace Chinese description")
    parser.add_argument("--game", type=Path, help="Victoria 3/game directory")
    parser.add_argument("--resources", action="store_true", help="Standalone resource edition")
    args = parser.parse_args(argv)
    item_id = RESOURCES_ID if args.resources else ITEM_ID
    if args.resources and args.description:
        parser.error("The VC description cannot be applied to standalone resources")
    if not args.upload:
        if args.description:
            parser.error("--description requires --upload")
        dist = root / "dist/real-resources" if args.resources else root / "dist"
        output = args.output or dist / args.version
        stage(root, args.version, output, resources=args.resources)
        print(f"Preview only: {output.resolve()}")
        return
    if args.output:
        parser.error("Upload always stages a fresh copy; omit output")
    description = None
    if args.description:
        description = (root / "workshop/description_zh_CN.bbcode").read_text(
            encoding="utf-8-sig").strip()
        if not description or "\0" in description:
            raise ValueError("Invalid Chinese description")
    with tempfile.TemporaryDirectory() as temp:
        bundle = Path(temp) / "vc"
        stage(root, args.version, bundle, resources=args.resources)
        print((bundle / "changenote.txt").read_text(encoding="utf-8"))
        print(f"Workshop {item_id} | Chinese description: {'REPLACE' if description else 'keep'}")
        if input(f"Type {item_id} to upload: ").strip() != str(item_id):
            raise SystemExit("Cancelled")
        upload(steam_api(args.game), bundle, description, item_id)
        print(f"Updated https://steamcommunity.com/sharedfiles/filedetails/?id={item_id}")


if __name__ == "__main__":
    try:
        main(Path(__file__).resolve().parents[1])
    except (OSError, ValueError, RuntimeError, AttributeError) as exc:
        raise SystemExit(str(exc))
