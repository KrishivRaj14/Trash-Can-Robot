import cv2
import numpy as np
from flask import Flask, Response

CAMERA_INDEX = 0
PORT = 5000

HSV_LOWER = np.array([0, 60, 100])
HSV_UPPER = np.array([35, 255, 255])

MIN_CONTOUR_AREA = 800   # bigger than a leaf, smaller than the tape strips
MIN_ASPECT_RATIO = 4     # long/short side ratio -- rejects round blobs like leaves

app = Flask(__name__)
cap = cv2.VideoCapture(CAMERA_INDEX)
if not cap.isOpened():
    print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
    exit(1)


def is_line_shaped(contour):
    (w, h) = cv2.minAreaRect(contour)[1]
    if w == 0 or h == 0:
        return False
    return max(w, h) / min(w, h) >= MIN_ASPECT_RATIO


def process_frame(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, HSV_LOWER, HSV_UPPER)

    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours
                if cv2.contourArea(c) > MIN_CONTOUR_AREA and is_line_shaped(c)]
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:2]

    overlay = frame.copy()
    cv2.drawContours(overlay, contours, -1, (0, 0, 255), 3)

    # farthest point (smallest y) across all kept lines = end of tape
    if contours:
        all_pts = np.vstack([c.reshape(-1, 2) for c in contours])
        end_y = int(all_pts[:, 1].min())
        cv2.line(overlay, (0, end_y), (frame.shape[1], end_y), (0, 255, 255), 2)

    mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
    return overlay, mask_bgr


def generate_frames(view):
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        overlay, mask_bgr = process_frame(frame)
        output = overlay if view == "overlay" else mask_bgr
        ret, buffer = cv2.imencode('.jpg', output)
        if not ret:
            continue
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


@app.route('/')
def index():
    return ('<html><body style="margin:0;background:#000">'
            '<p style="color:white;font-family:sans-serif">Overlay '
            '(<a href="/mask" style="color:#0af">mask view</a>)</p>'
            '<img src="/video" style="width:100%"></body></html>')


@app.route('/video')
def video():
    return Response(generate_frames("overlay"), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/mask')
def mask_page():
    return ('<html><body style="margin:0;background:#000">'
            '<p style="color:white;font-family:sans-serif">Mask '
            '(<a href="/" style="color:#0af">overlay view</a>)</p>'
            '<img src="/mask_video" style="width:100%"></body></html>')


@app.route('/mask_video')
def mask_video():
    return Response(generate_frames("mask"), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT, threaded=True)
