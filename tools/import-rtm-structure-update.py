"""Import the additional vehicle packs into the desktop-only model catalog."""
import argparse
from functools import lru_cache
import importlib
import os
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

rtm = importlib.import_module("import-rtm-exteriors")


def key(name):
    return unicodedata.normalize("NFC", name.replace("\\", "/")).casefold()


def pack_files(root):
    files = {key(p.relative_to(root).as_posix()): p for p in root.rglob("*") if p.is_file()}

    @lru_cache(None)
    def read(name):
        path = files.get(key(name))
        if path is None:
            raise FileNotFoundError(f"{root.name}: {name}")
        return path.read_bytes()

    def configs(pattern):
        return sorted(p for p in files if re.fullmatch(pattern, Path(p).name, re.I))

    return read, configs


def numbered(paths, pattern):
    return sorted(paths, key=lambda path: int(re.search(pattern, Path(path).stem)[1]))


def install(root, id, pattern, order, formations, reversed_roles=(), **options):
    read, configs = pack_files(root)
    paths = configs(pattern)
    selected = dict(zip(order, paths, strict=True))
    install_models(id, read, selected, formations, reversed_roles, **options)


def install_models(id, read, selected, formations, reversed_roles=(), **options):
    model = rtm.linked_formation(id, read, selected, formations, reversed_roles, strict_doors=False)
    rtm.save_models({id: {**model, **options}})


def install_e131_200(addon, base):
    read_addon, configs = pack_files(addon)
    read_base, _ = pack_files(base)

    @lru_cache(None)
    def read(name):
        try:
            return read_addon(name)
        except FileNotFoundError:
            return read_base(name)

    roles = ["head", "middle", "tail"]
    paths = configs(r"modeltrain_01-[123]_[mt]c?131_200_ma\.json")
    model = rtm.linked_formation("e131-200-rtm", read, dict(zip(roles, paths, strict=True)),
                                 [roles, roles * 2], ("tail",))
    for part in model["variants"].values():
        leaves = {(leaf["side"], leaf["center"], leaf["direction"])
                  for group in part["groups"] if (leaf := group.get("doorLeaf"))}
        for side in (-1, 1):
            centers = {center for leaf_side, center, _ in leaves if leaf_side == side}
            if len(centers) != 4 or any((side, center, direction) not in leaves
                                        for center in centers for direction in (-1, 1)):
                raise ValueError(f"Expected four complete doors on each side: {part['source']}")
        part["authoredGlass"] = True
    rtm.save_models({"e131": {**model, "source": "JRE-Ec131-200 with JRE-Ec131"}})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("structures", type=Path)
    parser.add_argument("vehicles", nargs="*")
    parser.add_argument("--mods", type=Path, default=Path(os.environ.get("APPDATA", ".")) / ".minecraft/mods")
    args = parser.parse_args()
    s = args.structures
    rtm.OUTPUT.mkdir(parents=True, exist_ok=True)
    enabled = lambda id: not args.vehicles or id in args.vehicles

    if enabled("e233-1000"):
        read_pack, configs = pack_files(s / "JRCT_KeihinTohoku")
        with ZipFile(args.mods / "JR-CommuterTrainPack ver2024_0613.zip") as common:
            common_paths = {key(name): name for name in common.namelist()}

            @lru_cache(None)
            def read_keihin(name):
                try:
                    return read_pack(name)
                except FileNotFoundError:
                    return common.read(common_paths[key(name)])

            roles = "head motor_t motor_p motor_p400 trailer tail".split()
            paths = configs(r"modeltrain_jrct_jk_e233_1000_[123468]_.*\.json")
            install_models("e233-1000", read_keihin, dict(zip(roles, paths, strict=True)),
                           ["head motor_t motor_p trailer motor_t motor_p400 trailer motor_t motor_p tail".split()],
                           ("tail",))

    if enabled("oer50000"):
        with ZipFile(args.mods / "hi03 Pack 14.zip") as archive:
            roles = ["head", *[f"car{i}" for i in range(2, 10)], "tail"]
            paths = [f"mods/RTM/train/ModelTrain_VSE{i}.json" for i in range(1, 11)]
            install_models("oer50000", lru_cache(None)(archive.read), dict(zip(roles, paths, strict=True)),
                           [roles], ("tail",), carLengths=[18.2, *([13.8] * 8), 18.2])

    if enabled("e233-3000"):
        read, configs = pack_files(s / "[RTM]E233系3000番台E-02編成")
        roles = ["head", *[f"car{i}" for i in range(2, 15)], "tail"]
        paths = numbered(configs(r"modeltrain_e233_e02_nob?\d+\.json"), r"nob?(\d+)$")
        install_models("e233-3000", read, dict(zip(roles, paths, strict=True)),
                       [roles, roles[:9]+["car10"]], ("car10", "tail"))

    if enabled("e131-1000"):
        install(s / "[RTM]SERIES_E131v2.0", "e131-1000", r"modeltrain_e131-1000_(m|mc|tc)\.json",
                ["middle", "head", "tail"], [["head", "middle", "tail"]], ("tail",))

    if enabled("e131"):
        install_e131_200(s / "JRE-Ec131-200", s / "JRE-Ec131")

    if enabled("313"):
        read, configs = pack_files(s / "6R_JRC313")
        roles = ["head2", "tail2", "head", "middle", "tail"]
        paths = configs(r"modeltrain_6r_tc313-(1300_0[12]|1700_0[123])\.json")
        pair, triple = roles[:2], roles[2:]
        install_models("313", read, dict(zip(roles, paths, strict=True)),
                       [triple, pair, pair * 2, triple * 2], ("tail2", "tail"))

    if enabled("373"):
        roles = ["head", "middle", "tail"]
        install(s / "[RTM_ASTA]JRC-Series373_Pack", "373", r"modeltrain_asta_jrc373_[123]_.*\.json",
                roles, [roles], ("tail",), carLengths=[21.3] * 3)

    if enabled("mei1200"):
        roles = ["head", "car2", "car3", "car4", "car5", "tail"]
        install(s / "Mei-Ec1000", "mei1200", r"modeltrain_mi100_05_[1-6]_.*\.json",
                roles, [roles], ("tail",), carLengths=[20.38, 19.73, 19.93, 18.83, 18.83, 18.83])

    if enabled("mei3120"):
        roles = ["head", "tail"]
        install(s / "600Vs meitetsupack v2.5b", "mei3120", r"modeltrain_m23-[12]_.*\.json",
                roles, [roles, roles * 2, roles * 3], ("tail",), carLengths=[19, 19])

    if enabled("mei3300"):
        roles = ["head", "car2", "car3", "tail"]
        install(s / "600Vs meitetsupack v2.5b", "mei3300", r"modeltrain_m01-[1-4]_.*\.json",
                roles, [roles], ("tail",), carLengths=[19] * 4)

    if enabled("315"):
        read, configs = pack_files(s / "[RTM_ASTA]JRC-Series315_Pack")
        roles = "head motor500 motor trailer500 trailer tail".split()
        keys = ("1a_tc314", "2_m315", "3_m315", "4_t315", "5_t315", "8a_tc315")
        paths = [configs(r"modeltrain_asta_jrc315_0_" + key + r"_\d+\.json")[0] for key in keys]
        short = ["head4", "motor4a", "motor4b", "tail4"]
        short_keys = ("1a_tc314", "2_m315", "3_m315", "4a_tc315")
        paths += [configs(r"modeltrain_asta_jrc315_3000_c100_" + key + r"_\d+\.json")[0]
                  for key in short_keys]
        install_models("315", read, dict(zip(roles + short, paths, strict=True)),
                       ["head motor500 motor trailer500 trailer motor500 motor tail".split(), short], ("tail", "tail4"))

    if enabled("e233-2000"):
        read, configs = pack_files(s / "[RTM]E233-2000pack")
        paths = configs(r"modeltrain_(kh[e]23[23]-2000f|mhe23[23]-2[024]00l|she233-2[02]00l)\.json")
        paths.sort(key=lambda path: int(rtm.load_config(read, path)["trainName"].rsplit("_", 1)[-1]))
        roles = ["head", *[f"car{i}" for i in range(2, 10)], "tail"]
        install_models("e233-2000", read, dict(zip(roles, paths, strict=True)), [roles], ("tail",))

    if enabled("50050"):
        install(s / "[RTM]TOBU50050Pack_bw", "50050", r"modeltrain_bw6_[1-4]_50050_.*\.json",
                ["head", "motor1", "motor2", "trailer"],
                ["head motor1 motor2 trailer motor1 motor2 trailer motor1 motor2 head".split()],
                reverseTail=True)

    if enabled("oer3000-1"):
        install(s / "[RTM]oer3000HP_byakmm ver1.0", "oer3000-1", r"modeltrain_oer3[234][16]4_byakmm\.json",
                ["tail", "car5", "car4", "car3", "car2", "head"],
                ["head car2 car3 car4 car5 tail".split(), "head car2 car3 car4 car5 car2 car3 car4 car5 tail".split()],
                ("tail",))

    if enabled("oer5000"):
        read, configs = pack_files(s / "[oer]new5000")
        paths = numbered(configs(r"modeltrain_oer50(?:0[1-9]|10)\.json"), r"(\d+)$")
        roles = ["head", *[f"car{i}" for i in range(2, 10)], "tail"]
        install_models("oer5000", read, dict(zip(roles, paths, strict=True)), [roles], ("tail",))

    if enabled("383"):
        roles = "panorama motor trailer motor100 trailer100 tail green cab".split()
        six = "panorama motor trailer motor100 trailer100 tail".split()
        four, two = "green motor100 trailer100 cab".split(), ["green", "cab"]
        install(s / "[RTM_ASTA]JRC-Series383_Pack", "383", r"modeltrain_asta_jrc383_[1-8]_.*\.json",
                roles, [six, four, two, six + two, six + four],
                ("tail", "cab"), reversePanoramaFormation=True)


if __name__ == "__main__":
    main()

