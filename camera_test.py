"""
LLive camera stream viewer.
Run this on the Pi, then on any device on the SAME WIFI NETWORK, open a browser to:

    http://<pi's IP address>:5000

To find the Pi's IP address, run on the Pi:  hostname -I
(use the first number shown)

Requires Flask: pip3 install flask --break-system-packages
"""

import cv2
from flask import Flask, Response

# ---- Variables you can adjust ----
CAMERA_INDEX = 0
PORT = 5000

app = Flask(__name__)
cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
    exit(1)


def generate_frames():
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')


@app.route('/')
def index():
    return '<html><body style="margin:0"><img src="/video" style="width:100%"></body></html>'


@app.route('/video')
def video():
    return Response(generate_frames(),
                     mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    print(f"Starting stream. Open http://<pi's IP address>:{PORT} in a browser on the same network.")
    app.run(host='0.0.0.0', port=PORT, threaded=True)
