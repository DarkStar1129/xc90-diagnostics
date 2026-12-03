#!/bin/sh
# Rebuild mongoose-python-sdk-<pkgver>.tar.gz reproducibly from this tree, then print the PKGBUILD checksums.
# Afterwards run: python -m unittest test_packaging
set -eu
cd "$(dirname "$0")"
version=$(sed -n 's/^pkgver=//p' PKGBUILD)
name="mongoose-python-sdk-$version"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/$name/mongoose_j2534"
cp mongoose_j2534/__init__.py mongoose_j2534/__main__.py mongoose_j2534/abi.py mongoose_j2534/core.py \
   mongoose_j2534/health.py mongoose_j2534/provenance.py "$tmp/$name/mongoose_j2534/"
cp test_sdk.py test_health.py test_native.py test_provenance.py test_acceptance.py mongoose-sdk mongoose-health "$tmp/$name/"
chmod 644 "$tmp/$name"/mongoose_j2534/*.py "$tmp/$name"/test_*.py
chmod 755 "$tmp/$name/mongoose-sdk" "$tmp/$name/mongoose-health"
rm -f mongoose-python-sdk-*.tar.gz
tar -C "$tmp" --sort=name --owner=0 --group=0 --numeric-owner --mtime='2026-12-02 00:00:00Z' --format=gnu \
    -cf - "$name" | gzip -n -9 > "$name.tar.gz"
echo "Wrote $name.tar.gz"
sha256sum mongoose-doctor mongoose-abi-check.c test_doctor.py "$name.tar.gz" socketcan-no-restart.conf README.md CHANGELOG.md
