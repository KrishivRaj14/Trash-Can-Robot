import cv2
import numpy as np
import subprocess
from flask import Flask, Response

CAMERA_INDEX = 0
PORT = 5000

APPLY_CAMERA_SETTINGS = True
EXPOSURE_TIME = 40
WHITE_BALANCE_TEMP = 5000

MIN_RED_MINUS_BLUE = -5       # lower = looser (asphalt sits far below, around -60)
MIN_RED = 90                  # lower = looser, only skips very dark pixels
MIN_AREA_FRACTION = 0.01      # blob must cover this fraction of the frame
MIN_ASPECT_RATIO = 2          # long/short side of the fitted rectangle

app = Flask(__name__)
OPEN_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
CLOSE_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35))


def is_line_shaped(contour):
    (w, h) = cv2.minAreaRect(contour)[1]
    return w > 0 and h > 0 and max(w, h) / min(w, h) >= MIN_ASPECT_RATIO


def process_frame(frame):
    h, w = frame.shape[:2]
    # blur smooths the tape texture; warm (R >= B) pixels count as tape, blue asphalt does not
    blur = cv2.GaussianBlur(frame, (9, 9), 0)
    b, r = blur[:, :, 0].astype(int), blur[:, :, 2].astype(int)
    mask = (((r - b) > MIN_RED_MINUS_BLUE) & (r > MIN_RED)).astype(np.uint8) * 255

    # open removes specks, big close + median fill the dark spots and ragged edges in the tape
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, OPEN_KERNEL)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, CLOSE_KERNEL)
    mask = cv2.medianBlur(mask, 15)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours if cv2.contourArea(c) > MIN_AREA_FRACTION * w * h and is_line_shaped(c)]

    overlay = frame.copy()
    status = "NO TAPE"
    if contours:
        strip = max(contours, key=cv2.contourArea)
        cv2.drawContours(overlay, [strip], -1, (0, 0, 255), 3)
        # fitted center line and the strip's horizontal offset from the frame center
        vx, vy, x0, y0 = cv2.fitLine(strip, cv2.DIST_L2, 0, 0.01, 0.01).flatten()
        if abs(vy) > 1e-3:
            xs = [int(x0 + (y - y0) * vx / vy) for y in (0, h)]
            cv2.line(overlay, (xs[0], 0), (xs[1], h), (0, 255, 0), 2)
            mid_x = int(x0 + (h * 0.5 - y0) * vx / vy)
            status = f"TAPE offset {(mid_x - w / 2) / (w / 2):+.2f}"
    cv2.line(overlay, (w // 2, 0), (w // 2, h), (255, 255, 0), 1)
    cv2.putText(overlay, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    return overlay, cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


def generate_frames(view):
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        overlay, mask_bgr = process_frame(frame)
        ret, buffer = cv2.imencode('.jpg', overlay if view == "overlay" else mask_bgr)
        if ret:
            yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n'


PAGE = ('<html><body style="margin:0;background:#000"><p style="color:white;font-family:sans-serif">'
        '{title} (<a href="{link}" style="color:#0af">{other}</a>)</p>'
        '<img src="{src}" style="width:100%"></body></html>')


@app.route('/')
def index():
    return PAGE.format(title="Overlay", link="/mask", other="mask view", src="/video")


@app.route('/video')
def video():
    return Response(generate_frames("overlay"), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/mask')
def mask_page():
    return PAGE.format(title="Mask", link="/", other="overlay view", src="/mask_video")


@app.route('/mask_video')
def mask_video():
    return Response(generate_frames("mask"), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
        exit(1)
    if APPLY_CAMERA_SETTINGS:
        for ctrl in ("auto_exposure=1", "exposure_dynamic_framerate=0",
                     f"exposure_time_absolute={EXPOSURE_TIME}", "white_balance_automatic=0",
                     f"white_balance_temperature={WHITE_BALANCE_TEMP}", "backlight_compensation=0",
                     "focus_automatic_continuous=0"):
            try:
                subprocess.run(["v4l2-ctl", "-d", f"/dev/video{CAMERA_INDEX}", f"--set-ctrl={ctrl}"],
                               capture_output=True)
            except FileNotFoundError:
                print("WARNING: v4l2-ctl not found, camera settings not applied.")
                break
    app.run(host='0.0.0.0', port=PORT, threaded=True)
