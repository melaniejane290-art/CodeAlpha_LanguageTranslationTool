"""One-time download of offline language packs (needs internet once).

Usage:   py install_offline_languages.py fr es de
Default: French and Spanish (each direction goes through English).
"""
import sys

import argostranslate.package as package

DEFAULT = ["fr", "es"]


def main(codes):
    print("Updating package index...")
    package.update_package_index()
    available = package.get_available_packages()
    for code in codes:
        for src, tgt in (("en", code), (code, "en")):
            pkg = next((p for p in available if p.from_code == src and p.to_code == tgt), None)
            if pkg is None:
                print(f"  not available: {src} -> {tgt}")
                continue
            print(f"  installing {src} -> {tgt} (this can take a few minutes)...")
            package.install_from_path(pkg.download())
    print("Done. Offline translation is ready.")


if __name__ == "__main__":
    main(sys.argv[1:] or DEFAULT)
