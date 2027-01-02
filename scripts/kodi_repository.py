"""Validate and stage a native Kodi repository without network access."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from urllib.parse import urlsplit


PLUGIN_ID = "plugin.video.yawspreloaded"
REPOSITORY_ID = "repository.yawspreloaded"
REPOSITORY_VERSION = "1.0.0"
VERSION_PATTERN = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,127}$")
DRIVE_PATTERN = re.compile(r"^[A-Za-z]:")


class RepositoryError(Exception):
    """An archive or staged repository does not satisfy the publication contract."""


def _relative_path(name):
    if not isinstance(name, str) or not name:
        raise RepositoryError("member path must be a non-empty string")
    if "\\" in name or name.startswith("/") or DRIVE_PATTERN.match(name):
        raise RepositoryError("unsafe absolute or platform-specific path: " + name)
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise RepositoryError("unsafe control character in member path")
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise RepositoryError("unsafe traversal or empty path segment: " + name)
    if any(":" in part for part in parts):
        raise RepositoryError("unsafe drive or stream path: " + name)
    return name


def _relative_asset_path(name):
    name = _relative_path(name)
    if name == "addon.xml":
        raise RepositoryError("addon.xml cannot be declared as an external asset")
    return name


def _addon_id(value):
    _relative_path(value)
    if "/" in value:
        raise RepositoryError("addon id must be one safe path component")
    return value


def _version(value):
    if not VERSION_PATTERN.fullmatch(value or ""):
        raise RepositoryError("addon.xml has a missing or unsafe version")
    return value


def _declared_assets(manifest):
    assets = {}
    for extension in manifest.findall("extension"):
        if extension.get("point") != "xbmc.addon.metadata":
            continue
        for collection in extension.findall("assets"):
            for declaration in collection:
                name = (declaration.text or "").strip()
                name = _relative_asset_path(name)
                if name in assets:
                    raise RepositoryError("duplicate declared asset: " + name)
                assets[name] = None
    return assets


def _parse_manifest(data):
    try:
        manifest = ET.fromstring(data)
    except (ET.ParseError, ValueError) as exc:
        raise RepositoryError("addon.xml is malformed XML") from exc
    if manifest.tag != "addon":
        raise RepositoryError("addon.xml must have an addon root")
    addon_id = _addon_id(manifest.get("id", ""))
    version = _version(manifest.get("version"))
    return manifest, addon_id, version, _declared_assets(manifest)


def _member_is_regular(info):
    return stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)


def _member_is_directory(info):
    mode = stat.S_IFMT(info.external_attr >> 16)
    return info.is_dir() and mode in (0, stat.S_IFDIR)


def read_archive(archive_path):
    """Return a validated rooted manifest and its declared asset bytes."""
    path = Path(archive_path)
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise RepositoryError("release archive must be a regular file")
        with zipfile.ZipFile(str(path)) as archive:
            files = {}
            seen = set()
            roots = set()
            for info in archive.infolist():
                raw_name = info.filename
                is_directory = info.is_dir()
                name = raw_name[:-1] if is_directory else raw_name
                name = _relative_path(name)
                if name in seen:
                    raise RepositoryError("duplicate or ambiguous ZIP member: " + name)
                seen.add(name)
                roots.add(name.split("/", 1)[0])
                if is_directory:
                    if not _member_is_directory(info):
                        raise RepositoryError("nonregular ZIP directory: " + raw_name)
                else:
                    if not _member_is_regular(info):
                        raise RepositoryError("nonregular ZIP member: " + raw_name)
                    files[name] = info
            if len(roots) != 1:
                raise RepositoryError("ZIP must contain exactly one addon root")
            root = next(iter(roots))
            manifest_name = root + "/addon.xml"
            if manifest_name not in files:
                raise RepositoryError("ZIP must contain one rooted addon.xml")
            bad_crc = archive.testzip()
            if bad_crc is not None:
                raise RepositoryError("ZIP CRC validation failed: " + bad_crc)
            manifest_bytes = archive.read(files[manifest_name])
            manifest, addon_id, version, declared = _parse_manifest(manifest_bytes)
            if root != addon_id:
                raise RepositoryError("ZIP root does not match the manifest addon id")
            for name in files:
                if not name.startswith(addon_id + "/"):
                    raise RepositoryError("ZIP member is outside the addon root")
            assets = {}
            for name in declared:
                member_name = addon_id + "/" + name
                if member_name not in files:
                    raise RepositoryError("declared asset is missing from ZIP: " + name)
                assets[name] = archive.read(files[member_name])
            return addon_id, version, manifest_bytes, assets
    except RepositoryError:
        raise
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, NotImplementedError) as exc:
        raise RepositoryError("unable to read valid release archive") from exc


def _lexists(path):
    return os.path.lexists(str(path))


def _existing_directory(path):
    if not _lexists(path):
        return False
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise RepositoryError("repository parent is not a standard directory: " + str(path))
    return True


def _preflight_destination(root, relative, data, allow_replace=False):
    relative = _relative_path(relative)
    _existing_directory(root)
    destination = root
    for part in relative.split("/")[:-1]:
        destination = destination / part
        _existing_directory(destination)
    destination = destination / relative.split("/")[-1]
    if not _lexists(destination):
        return destination, data, True
    if not stat.S_ISREG(destination.lstat().st_mode):
        raise RepositoryError("destination is not a regular file: " + relative)
    try:
        current = destination.read_bytes()
    except OSError as exc:
        raise RepositoryError("unable to read existing destination: " + relative) from exc
    if current == data:
        return destination, data, False
    if not allow_replace:
        raise RepositoryError("destination already contains different bytes: " + relative)
    return destination, data, True


def _append_only_files(site_root, files):
    root = Path(site_root)
    files = [(_relative_path(name), data) for name, data in files]
    destinations = {name for name, _ in files}
    if len(destinations) != len(files):
        raise RepositoryError("duplicate planned repository destination")
    for name, _ in files:
        parts = name.split("/")
        if any("/".join(parts[:length]) in destinations for length in range(1, len(parts))):
            raise RepositoryError("planned repository file is an ancestor of another file")
    checked = [_preflight_destination(root, name, data) for name, data in files]
    for destination, data, needed in checked:
        if not needed:
            continue
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
        except OSError as exc:
            raise RepositoryError("unable to stage repository file: " + str(destination)) from exc


def _read_staged_file(root, relative):
    destination, data, _ = _preflight_destination(root, relative, b"", allow_replace=True)
    if not _lexists(destination):
        raise RepositoryError("staged file is missing: " + relative)
    try:
        return destination.read_bytes()
    except OSError as exc:
        raise RepositoryError("unable to read staged file: " + relative) from exc


def _read_input_file(path, description):
    path = Path(path)
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise RepositoryError(description + " must be a regular file")
        return path.read_bytes()
    except RepositoryError:
        raise
    except OSError as exc:
        raise RepositoryError("unable to read " + description) from exc


def stage_archive(site_root, archive_path, expected_id, expected_version):
    """Stage one archive and its assets only after validating every destination."""
    expected_id = _addon_id(expected_id)
    expected_version = _version(expected_version)
    addon_id, version, _, assets = read_archive(archive_path)
    if addon_id != expected_id or version != expected_version:
        raise RepositoryError("release archive does not match the expected addon id and version")
    archive_bytes = _read_input_file(archive_path, "release archive")
    files = [(addon_id + "/" + addon_id + "-" + version + ".zip", archive_bytes)]
    files.extend((addon_id + "/" + name, data) for name, data in sorted(assets.items()))
    _append_only_files(site_root, files)
    return addon_id, version


def _site_url(value):
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise RepositoryError("invalid repository site URL") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise RepositoryError("repository site URL must be a clean HTTPS URL")
    return value.rstrip("/") + "/"


def _repository_archive_bytes(template_path, icon_path, site_url):
    manifest, addon_id, version, assets = _parse_manifest(
        _read_input_file(template_path, "repository template")
    )
    if addon_id != REPOSITORY_ID or version != REPOSITORY_VERSION:
        raise RepositoryError("repository template has the wrong id or version")
    if set(assets) != {"resources/icon.png"}:
        raise RepositoryError("repository template must declare only resources/icon.png")
    extensions = [
        extension for extension in manifest.findall("extension")
        if extension.get("point") == "xbmc.addon.repository"
    ]
    if len(extensions) != 1 or extensions[0].findall("dir"):
        raise RepositoryError("repository template needs one empty repository extension")
    base_url = _site_url(site_url)
    directory = ET.SubElement(extensions[0], "dir")
    info = ET.SubElement(directory, "info", {"compressed": "false"})
    info.text = base_url + "addons.xml"
    checksum = ET.SubElement(directory, "checksum")
    checksum.text = base_url + "addons.xml.md5"
    datadir = ET.SubElement(directory, "datadir", {"zip": "true"})
    datadir.text = base_url
    manifest_bytes = ET.tostring(manifest, encoding="utf-8", xml_declaration=True)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in (
            (REPOSITORY_ID + "/addon.xml", manifest_bytes),
            (REPOSITORY_ID + "/resources/icon.png", _read_input_file(icon_path, "repository icon")),
        ):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return output.getvalue()


def create_repository_archive(template_path, icon_path, site_url, output_path):
    """Create the one-time-installable repository.yawspreloaded ZIP."""
    data = _repository_archive_bytes(template_path, icon_path, site_url)
    output = Path(output_path)
    parent = output.parent
    filename = _relative_path(output.name)
    if "/" in filename:
        raise RepositoryError("repository archive output must be a filename")
    checked = _preflight_destination(parent, filename, data)
    destination, data, needed = checked
    if needed:
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
        except OSError as exc:
            raise RepositoryError("unable to write repository archive") from exc


def _replace_catalog_files(site_root, files):
    root = Path(site_root)
    checked = [
        _preflight_destination(root, name, data, allow_replace=True)
        for name, data in files
    ]
    temporary = []
    try:
        for destination, data, needed in checked:
            if not needed:
                continue
            descriptor, temporary_name = tempfile.mkstemp(prefix=".kodi-catalog-", dir=str(root))
            temporary.append((Path(temporary_name), destination))
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
        for source, destination in temporary:
            os.replace(str(source), str(destination))
    except OSError as exc:
        raise RepositoryError("unable to write Kodi catalog") from exc
    finally:
        for source, _ in temporary:
            try:
                source.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass


def write_catalog(site_root):
    """Validate all staged archives and assets, then write addons.xml and its MD5."""
    root = Path(site_root)
    if not _existing_directory(root):
        raise RepositoryError("site root does not exist")
    archives = []
    try:
        addon_directories = sorted(root.iterdir(), key=lambda path: path.name)
    except OSError as exc:
        raise RepositoryError("unable to enumerate staged addons") from exc
    for directory in addon_directories:
        if not _lexists(directory):
            continue
        if not stat.S_ISDIR(directory.lstat().st_mode):
            continue
        try:
            children = sorted(directory.iterdir(), key=lambda path: path.name)
        except OSError as exc:
            raise RepositoryError("unable to enumerate staged archive directory") from exc
        prefix = directory.name + "-"
        for archive_path in children:
            if not archive_path.name.startswith(prefix) or not archive_path.name.endswith(".zip"):
                continue
            if not stat.S_ISREG(archive_path.lstat().st_mode):
                raise RepositoryError("staged release archive is not a regular file")
            expected_version = archive_path.name[len(prefix):-4]
            addon_id, version, manifest_bytes, assets = read_archive(archive_path)
            if addon_id != directory.name or version != expected_version:
                raise RepositoryError("staged archive filename does not match its manifest")
            for name, expected_bytes in assets.items():
                sibling = _read_staged_file(root, addon_id + "/" + name)
                if sibling != expected_bytes:
                    raise RepositoryError("staged asset differs from its archived bytes: " + name)
            archives.append((addon_id, version, manifest_bytes))
    collection = ET.Element("addons")
    for _, _, manifest_bytes in sorted(archives, key=lambda item: (item[0], item[1])):
        manifest, _, _, _ = _parse_manifest(manifest_bytes)
        collection.append(manifest)
    xml_bytes = ET.tostring(collection, encoding="utf-8", xml_declaration=True)
    md5_hex = hashlib.md5(xml_bytes).hexdigest()
    _replace_catalog_files(root, (("addons.xml", xml_bytes), ("addons.xml.md5", md5_hex.encode("ascii"))))
    return xml_bytes, md5_hex


def _init_repository(arguments):
    archive = _repository_archive_bytes(arguments.template, arguments.icon, arguments.site_url)
    icon = _read_input_file(arguments.icon, "repository icon")
    index = _read_input_file(arguments.index, "repository index")
    _append_only_files(arguments.site, (
        (REPOSITORY_ID + "/" + REPOSITORY_ID + "-" + REPOSITORY_VERSION + ".zip", archive),
        (REPOSITORY_ID + "/resources/icon.png", icon),
        ("index.html", index),
    ))


def _build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    initialize = commands.add_parser("init")
    initialize.add_argument("--site", required=True)
    initialize.add_argument("--template", required=True)
    initialize.add_argument("--icon", required=True)
    initialize.add_argument("--index", required=True)
    initialize.add_argument("--site-url", required=True)
    initialize.set_defaults(handler=_init_repository)

    stage = commands.add_parser("stage")
    stage.add_argument("--site", required=True)
    stage.add_argument("--asset", required=True)
    stage.add_argument("--tag", required=True)

    def stage_release(arguments):
        if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", arguments.tag) is None:
            raise RepositoryError("release tag must use stable vX.Y.Z form")
        stage_archive(arguments.site, arguments.asset, PLUGIN_ID, arguments.tag[1:])

    stage.set_defaults(handler=stage_release)

    catalog = commands.add_parser("catalog")
    catalog.add_argument("--site", required=True)
    catalog.set_defaults(handler=lambda arguments: write_catalog(arguments.site))
    return parser


def main(argv=None):
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    try:
        arguments.handler(arguments)
    except RepositoryError as exc:
        parser.exit(1, "error: {0}\n".format(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
