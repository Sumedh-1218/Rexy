"""Remove only exact source listings shipped by older release archives."""
import hashlib
from pathlib import Path

DUMPS={
    "FINAL_RELEASE_FILES.md":"52738a7169ef1d048d71a8fd3e608036856da5d70dc7c086090be107bd221601",
    "ACCURACY_VOICE_FILES.md":"6492896cce3c3e7d18a325f61c79b2e0dea044fd7ca9335fc6039834b1341d3e",
    "STEP_8_9_FILES.md":"40ff7318331e378ccd06006eb5298a5f835453afcaf7778fa4c40fc90937cc61",
    "STEP_10_FILES.md":"73dadb13c668df3d1d00147ec1ba7836478834c83bf6eb09ccca05175c309121"
}


def retire(root):
    root=root.resolve()
    for p in (root/"docs").glob("*_FILES.md"):
        if (p.is_file() and not p.is_symlink() and p.resolve()==p and p.stat().st_size<2_000_000
                and hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==DUMPS.get(p.name)):
            p.unlink()
            print("Removed identical generated listing",p.name)
        else:
            print("Kept customized or unknown listing",p.name)


if __name__=="__main__":
    retire(Path(__file__).resolve().parents[1])
