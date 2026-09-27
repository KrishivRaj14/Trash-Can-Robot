import cv2
import numpy as np
from flask import Flask, Response

CAMERA_INDEX = 0
PORT = 5000

HSV_LOWER = np.array([0, 60, 100])
HSV_UPPER = np.array([35, 255, 255])

app = Flask(__name__)
cap = cv2.VideoCapture(CAMERA_INDEX)
if not cap.isOpened():
    print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
    exit(1)


def process_frame(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, HSV_LOWER, HSV_UPPER)
    overlay = cv2.bitwise_and(frame, frame, mask=mask)  # shows only the orange area, inn color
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
            '<p style="color:white;font-family:sans-serif">Orange area '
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
