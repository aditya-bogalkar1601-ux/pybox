import io
import json
import os
import tarfile
import urllib.request

REGISTRY = "https://registry-1.docker.io"
AUTH = ("https://auth.docker.io/token"
        "?service=registry.docker.io&scope=repository:{repo}:pull")

def parse_ref(ref):
    """'python:alpine' -> ('library/python', 'alpine'); 'alpine' -> ('library/alpine', 'latest')"""
    name, _, tag = ref.partition(":")
    tag = tag or "latest"
    if "/" not in name:
        name = "library/" + name          # official images live under 'library/'
    return name, tag

def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req) as r:
        return r.read()

def pull(ref, dest):
    repo, tag = parse_ref(ref)

    # 1. get an anonymous download token
    token = json.loads(_get(AUTH.format(repo=repo)))["token"]
    h = {"Authorization": f"Bearer {token}",
         "Accept": ", ".join([
             "application/vnd.docker.distribution.manifest.v2+json",
             "application/vnd.docker.distribution.manifest.list.v2+json",
             "application/vnd.oci.image.manifest.v1+json",
             "application/vnd.oci.image.index.v1+json",
         ])}

    # 2. get the manifest (the image's table of contents)
    manifest = json.loads(_get(f"{REGISTRY}/v2/{repo}/manifests/{tag}", h))

    # 2b. multi-arch image? pick the linux/amd64 variant
    if "manifests" in manifest:
        digest = next(m["digest"] for m in manifest["manifests"]
                      if m.get("platform", {}).get("architecture") == "amd64"
                      and m.get("platform", {}).get("os") == "linux")
        manifest = json.loads(_get(f"{REGISTRY}/v2/{repo}/manifests/{digest}", h))

    # 3. download and stack each layer
    os.makedirs(dest, exist_ok=True)
    layers = manifest["layers"]
    for i, layer in enumerate(layers, 1):
        size_mb = layer.get("size", 0) / 1024 / 1024
        print(f"  layer {i}/{len(layers)} ({size_mb:.1f} MB)...")
        blob = _get(f"{REGISTRY}/v2/{repo}/blobs/{layer['digest']}", h)
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:*") as tar:
            tar.extractall(dest, filter="fully_trusted")

    print(f"pulled {ref}")