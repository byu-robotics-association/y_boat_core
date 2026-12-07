import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import TypedDict

import requests

CHUNK_SIZE_BYTES = 1024 * 1024


class ChecksumError(Exception):
    pass


REQUEST_TIMEOUT_SEC = 30


MODEL_RELEASE_PATH = (
    'https://github.com/byu-robotics-association/vision_models/releases/download/'
)

MODELS_CONTAINER_PATH = Path('/workspace/models')


class ManifestFile(TypedDict):
    filename: str
    sha256: str


class Manifest(TypedDict):
    name: str
    version: str
    classes: list[str]
    imgsz: list[int]
    files: list[ManifestFile]


class ModelNotCachedError(Exception):
    pass


def load_manifest(release_dir: Path) -> Manifest:
    manifest_path = release_dir / 'manifest.json'
    if not manifest_path.is_file():
        raise ModelNotCachedError(
            f'No manifest at {manifest_path}; run: '
            f'ros2 run boat_image_processing fetch_model {release_dir.name}'
        )
    with manifest_path.open(encoding='utf-8') as file:
        manifest: Manifest = json.load(file)
    return manifest


def find_model_file(release_dir: Path, manifest: Manifest, model_format: str) -> Path:
    matches = [
        f['filename']
        for f in manifest['files']
        if Path(f['filename']).suffix == f'.{model_format}'
    ]
    if len(matches) != 1:
        raise ModelNotCachedError(
            f'Expected one .{model_format} file in {release_dir.name}, found {matches}'
        )
    model_path = release_dir / matches[0]
    if not model_path.is_file():
        raise ModelNotCachedError(
            f'{model_path} is missing; run: '
            f'ros2 run boat_image_processing fetch_model {release_dir.name}'
        )
    return model_path


def fetch(url: str, stream: bool = False) -> requests.Response:
    response = requests.get(url, stream=stream, timeout=REQUEST_TIMEOUT_SEC)
    try:
        response.raise_for_status()
    except requests.HTTPError:
        response.close()
        raise
    return response


def file_matches(path: Path, expected_sha256: str) -> bool:
    """Check if file matches the expected sha256."""
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE_BYTES), b''):
            digest.update(chunk)
    return digest.hexdigest() == expected_sha256.lower()


def download_file(url: str, destination: Path, expected_sha256: str) -> None:
    """
    Download a file.

    Also validates the sha256 to confirm it's downloaded properly.
    """
    digest = hashlib.sha256()
    tmp = tempfile.NamedTemporaryFile(
        dir=destination.parent,
        prefix=f'.{destination.name}.',
        suffix='.part',
        delete=False,
    )
    tmp_path = Path(tmp.name)
    try:
        with tmp, fetch(url, stream=True) as response:
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE_BYTES):
                tmp.write(chunk)
                digest.update(chunk)

        actual = digest.hexdigest()
        # Check the sha256
        if actual != expected_sha256.lower():
            raise ChecksumError(
                f'{destination.name}: expected sha256 {expected_sha256}, got {actual}'
            )
        # Move tmp file to destination, safe from partial edits or corrupted files
        os.replace(tmp_path, destination)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def write_atomic(destination: Path, data: bytes) -> None:
    """Write the entire file then replace it instead of writing byte by byte."""
    with tempfile.NamedTemporaryFile(
        dir=destination.parent,
        prefix=f'.{destination.name}.',
        suffix='.part',
        delete=False,
    ) as tmp:
        tmp.write(data)
    os.replace(tmp.name, destination)


def download(model_tag: str, filename: str | None = None) -> None:
    release_url = f'{MODEL_RELEASE_PATH}{model_tag}/'

    with fetch(release_url + 'manifest.json') as response:
        manifest_bytes = response.content
    manifest: Manifest = json.loads(manifest_bytes)

    files = manifest['files']
    if filename is not None:
        files = [f for f in files if f['filename'] == filename]
        if not files:
            raise ValueError(f'{filename} is not in release {model_tag}')

    download_dir = get_model_cache_path() / model_tag
    download_dir.mkdir(parents=True, exist_ok=True)

    new_download = False
    for file in files:
        if file_matches(download_dir / file['filename'], file['sha256']):
            print(f'Already downloaded {file["filename"]}')
        else:
            new_download = True
            print(f'Downloading {file["filename"]}')
            download_file(
                release_url + file['filename'],
                download_dir / file['filename'],
                file['sha256'],
            )

    write_atomic(download_dir / 'manifest.json', manifest_bytes)
    if new_download:
        print(f'Downloaded GitHub release {model_tag}')


def get_model_cache_path() -> Path:
    path = os.environ.get('MODELS_CACHE', MODELS_CONTAINER_PATH)
    return Path(path if len(str(path)) > 0 else MODELS_CONTAINER_PATH)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('model_tag')
    parser.add_argument(
        '--file', help='Download only a specific file format (eg. bouy.onnx)'
    )
    args = parser.parse_args(argv)

    try:
        download(args.model_tag, args.file)
    except (requests.RequestException, ChecksumError, ValueError) as error:
        sys.exit(f'fetch_model: {error}')


if __name__ == '__main__':
    main()
