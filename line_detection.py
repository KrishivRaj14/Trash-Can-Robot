"""
Live line-detection stream.
Runs the same tape-detection logic as line_detect_test.py, but on a live
video feed instead of a single photo, viewable in a browser.

Run this on the Pi, then on any device on the SAME WIFI NETWORK, open a browser to:

    http://<pi's IP address>:5000        -> overlay view (detected lines + centerline)
    http://<pi's IP address>:5000/mask   -> raw black/white mask view (for tuning HSV values)

To find the Pi's IP address, run on the Pi:  hostname -I

Requires Flask: pip3 install flask --break-system-packages
"""

import cv2
import numpy as np
from flask import Flask, Response

# ---- Variables you can adjust ----
CAMERA_INDEX = 0
PORT = 5000

# HSV color range for the yellow masking tape -- tune using the /mask view.
HSV_LOWER = np.array([20, 40, 120])
HSV_UPPER = np.array([35, 180, 255])

MIN_CONTOUR_AREA = 200

app = Flask(__name__)
cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
    exit(1)


def process_frame(frame):
    """Returns (overlay_frame, mask_frame) with detected lines drawn on overlay."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, HSV_LOWER, HSV_UPPER)

    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours if cv2.contourArea(c) > MIN_CONTOUR_AREA]
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:2]

    overlay = frame.copy()
    cv2.drawContours(overlay, contours, -1, (0, 0, 255), 3)

    centroids = []
    for c in contours:
        M = cv2.moments(c)
        if M["m00"] == 0:
            continue
        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])
        centroids.append((cx, cy))
        cv2.circle(overlay, (cx, cy), 8, (255, 0, 0), -1)

    if len(centroids) == 2:
        mid_x = (centroids[0][0] + centroids[1][0]) // 2
        mid_y = (centroids[0][1] + centroids[1][1]) // 2
        cv2.circle(overlay, (mid_x, mid_y), 10, (0, 255, 0), -1)
        frame_center_x = frame.shape[1] // 2
        cv2.line(overlay, (frame_center_x, 0), (frame_center_x, frame.shape[0]), (255, 255, 0), 1)

    # mask is single-channel; convert to 3-channel so it encodes/displays normally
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
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')


@app.route('/')
def index():
    return ('<html><body style="margin:0;background:#000">'
            '<p style="color:white;font-family:sans-serif">Overlay view '
            '(<a href="/mask" style="color:#0af">switch to mask view</a>)</p>'
            '<img src="/video" style="width:100%"></body></html>')


@app.route('/video')
def video():
    return Response(generate_frames("overlay"),
                     mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/mask')
def mask_page():
    return ('<html><body style="margin:0;background:#000">'
            '<p style="color:white;font-family:sans-serif">Mask view '
            '(<a href="/" style="color:#0af">switch to overlay view</a>)</p>'
            '<img src="/mask_video" style="width:100%"></body></html>')


@app.route('/mask_video')
def mask_video():
    return Response(generate_frames("mask"),
                     mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    print(f"Starting stream. Open http://<pi's IP address>:{PORT} in a browser on the same network.")
    app.run(host='0.0.0.0', port=PORT, threaded=True)
