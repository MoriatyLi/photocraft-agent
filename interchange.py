"""Explicit, local RAW conversion and fail-closed PSD export checks."""
import math
import shutil
import tempfile
from pathlib import Path

from PIL import Image, ImageCms

from engine import Session
from workflow import _check, _sha

RAW = {".cr3",".cr2",".nef",".arw",".dng"}


def develop(source, dest, *, white_balance="camera"):
    """A camera-mosaic path only. Never ask a generic decoder for a thumbnail."""
    try:
        import rawpy
        import numpy as np
    except ImportError as exc:
        raise ValueError("Sensor RAW requires the optional rawpy and numpy packages") from exc
    _check(white_balance in ("camera","daylight"),"Unsupported white balance")
    _check(source.suffix.lower() in RAW and not dest.exists(),"Expected RAW input and new PNG")
    digest = _sha(source)
    with rawpy.imread(str(source)) as raw:
        mosaic = raw.raw_image_visible
        _check(mosaic.ndim==2 and mosaic.dtype==np.uint16 and 0<mosaic.size<=40_000_000,
               "Expected a supported single-plane sensor mosaic")
        wb = raw.camera_whitebalance if white_balance=="camera" else raw.daylight_whitebalance
        _check(wb is not None and len(wb)>=3 and all(math.isfinite(v) and v>0 for v in wb[:3]),
               "No usable white balance metadata")
        white = int(raw.white_level)
        _check(255<white<=65535,"Invalid sensor white level")
        data = raw.postprocess(use_camera_wb=white_balance=="camera",use_auto_wb=False,
                               no_auto_bright=True,output_bps=16,output_color=rawpy.ColorSpace.sRGB,
                               gamma=(2.4,12.92))
        _check(data.dtype==np.uint16 and data.ndim==3 and data.shape[2]==3 and
               0<data.shape[0]*data.shape[1]<=36_000_000,"Expected RGB16 development up to 36 MP")
        info = dict(decoder="LibRaw",rawpy=rawpy.__version__,white_level=white,
                    mosaic_size=list(mosaic.shape[::-1]),white_balance=white_balance,
                    wb_rgb=list(map(float,wb[:3])),develop_bits=16,editor_bits=8,profile="sRGB")
    _check(_sha(source)==digest,"RAW input changed")
    # Round once after demosaicing. Do not retain original EXIF or GPS.
    rgb = np.empty(data.shape,dtype=np.uint8)
    for y in range(0,len(data),128):
        rgb[y:y+128] = (data[y:y+128].astype(np.uint32)+128)//257
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    with dest.open("xb") as output:
        Image.fromarray(rgb).save(output,format="PNG",icc_profile=profile)
    return info


def signature(rows):
    """Restrict PSD exports to the structures checked here, ignoring renumbered layer ids."""
    result = []
    for layer in rows:
        kind = layer["kind"]
        _check(kind in ("Pixel","Adjustment","Smart Object") and not layer.get("hasVectorMask")
               and not layer.get("clipped") and layer.get("linkGroup") is None,
               "PSD pilot supports flat pixels, curves and embedded smart objects with pixel masks")
        if kind=="Adjustment":
            _check(layer["adjustment"]["kind"]=="curves","Only curves verified for PSD pilot")
        if kind=="Smart Object":
            _check(layer.get("smartSource",{}).get("kind")=="embedded"
                   and all(f["command"]=="filter.blur.gaussianBlur" for f in layer["smartFilters"]),
                   "Only embedded smart objects with Gaussian filters")
        result.append({k:layer.get(k) for k in ("kind","name","visible","blend","opacity","fill",
                       "hasMask","adjustment","smartFilters","smartFiltersEnabled")})
    return result


def verify_psd(cli,path,state):
    before = signature(state["layers"])
    with tempfile.TemporaryDirectory() as folder, Session(cli,folder,"serve") as check:
        shutil.copyfile(path,check.src/"check.psd")
        out = check.call("doc.open",path="check.psd")
        after = check.call("doc.inspect")
        _check(not out["warnings"] and all(after[k]==state[k] for k in ("width","height","mode","depth"))
               and signature(after["layers"])==before,"PSD changed layer semantics, retain Pcraft")
    return "PhotoCraft layer metadata matched. Preserve Pcraft for masks, effects and history."
