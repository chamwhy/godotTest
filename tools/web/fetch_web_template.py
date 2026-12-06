"""Godot 내보내기 템플릿 묶음(.tpz, 약 1.3GB)에서 웹용 파일만 골라 받는다 (약 10MB).

.tpz 는 zip 이다. zip은 끝에 목차가 있으므로 HTTP Range 요청으로 목차와 필요한 파일만 읽는다.

    python3 fetch_web_template.py <tpz URL> <템플릿 폴더>
    예) .../4.7-stable/Godot_v4.7-stable_export_templates.tpz ~/.local/share/godot/export_templates/4.7.stable
"""
import io
import os
import sys
import urllib.request
import zipfile

WANT = ("web_nothreads_release.zip", "web_nothreads_debug.zip", "version.txt")


class RangeFile(io.RawIOBase):
    """읽는 부분만 Range 요청으로 받아오는, 원격 파일 흉내."""

    def __init__(self, url):
        self.url = url
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
        self.size = int(head.headers["Content-Length"])
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        base = {0: 0, 1: self.pos, 2: self.size}[whence]
        self.pos = base + offset
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or len(buf) == 0:
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        data = urllib.request.urlopen(req).read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def main():
    url, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(io.BufferedReader(RangeFile(url), buffer_size=1 << 20)) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)
            if name in WANT:
                with z.open(info) as src, open(os.path.join(out_dir, name), "wb") as dst:
                    dst.write(src.read())
                print("  받음", name, info.file_size, "bytes")
    missing = [n for n in WANT if not os.path.exists(os.path.join(out_dir, n))]
    if missing:
        sys.exit("템플릿 묶음에 없는 파일: " + ", ".join(missing))


if __name__ == "__main__":
    main()
