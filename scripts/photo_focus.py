"""
Square profile pictures centred on the person's face (used by scripts/build.py for the People page).

The face is only located (where it is and how big), nobody is recognised, and it all happens while the
site is being built. If no face is found, or OpenCV is not installed, the upper middle of the photo is used.
To choose by hand, add a line to the person's file: photo_focus: "50 35 60"
  = the middle of the square, in % from the left and from the top, and the square's width in % of the photo's width.
"""
import pathlib

FACE = 2.15        # the square is this many times as wide as the face
UP = 0.46          # the face's middle sits at this height in the square


def open_photo(src):
    from PIL import Image, ImageOps
    if pathlib.Path(src).suffix.lower() in (".heic", ".heif"):
        import pillow_heif
        pillow_heif.register_heif_opener()
    im = Image.open(src)
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im).convert("RGB")
    return im, icc


def find_face(im):
    """(middle x, middle y, width) of the largest face, in pixels of the photo, or None."""
    try:
        import cv2
        import numpy as np
        load = cv2.CascadeClassifier
        folder = pathlib.Path(cv2.data.haarcascades)
    except (ImportError, AttributeError):
        return None
    small = im.copy()
    small.thumbnail((900, 900))
    k = im.width / small.width
    grey = cv2.equalizeHist(cv2.cvtColor(np.array(small), cv2.COLOR_RGB2GRAY))
    least = max(30, int(min(small.size) * 0.07))
    for name, strict in (("haarcascade_frontalface_default.xml", 8), ("haarcascade_frontalface_alt2.xml", 5),
                         ("haarcascade_frontalface_default.xml", 4)):
        faces = load(str(folder / name)).detectMultiScale(grey, 1.06, strict, minSize=(least, least))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            return (x + w / 2) * k, (y + h / 2) * k, w * k
    return None


def square(im, by_hand=""):
    """(left, top, right, bottom) of the square to show."""
    W, H = im.size
    try:
        x, y, w = (float(v) / 100 for v in str(by_hand or "").replace("%", " ").replace(",", " ").split())
        x, y, side = x * W, y * H, w * W
        top = y - side / 2
    except ValueError:
        face = find_face(im)
        if face:
            x, y, w = face
            side = max(min(w * FACE, 2 * min(x, W - x)), w * 1.55)      # tighter near the photo's edge, to stay centred
            top = y - side * UP
        else:
            x, side, top = W / 2, min(W, H), 0
    side = min(max(side, 60), W, H)
    left = min(max(x - side / 2, 0), W - side)
    top = min(max(top, 0), H - side)
    return tuple(int(round(v)) for v in (left, top, left + side, top + side))


def save_icon(src, dst, by_hand="", size=480):
    im, icc = open_photo(src)
    im = im.crop(square(im, by_hand))
    if im.width > size:
        from PIL import Image
        im = im.resize((size, size), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=88, optimize=True, progressive=True, **({"icc_profile": icc} if icc else {}))
