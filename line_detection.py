import cv2
import numpy as np
from flask import Flask, Response

CAMERA_INDEX = 0
PORT = 5000

# neon orange: high saturation, high brightness
HSV_LOWER = np.array([5, 150, 150])
HSV_UPPER = np.array([20, 255, 255])

MIN_CONTOUR_AREA = 300
MIN_ASPECT_RATIO = 5
END_EDGE_MARGIN_PX = 15  # how close to frame edge counts as "still going off-frame"

app = Flask(__name__)
cap = cv2.VideoCapture(CAMERA_INDEX)
if not cap.isOpened():
    print(f"ERROR: could not open camera at index {CAMERA_INDEX}.")
    exit(1)


# true if long_side/short_side of the fitted rect passes MIN_ASPECT_RATIO
def is_line_shaped(contour):
    (w, h) = cv2.minAreaRect(contour)[1]
    if w == 0 or h == 0:
        return False
    return max(w, h) / min(w, h) >= MIN_ASPECT_RATIO


# far point (min y) = "end" of tape (away from robot), near point (max y) = "start"
def get_endpoints(contour):
    pts = contour.reshape(-1, 2)
    far = tuple(pts[pts[:, 1].argmin()])
    near = tuple(pts[pts[:, 1].argmax()])
    return far, near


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

    centroids = []
    path_ended = len(contours) > 0

    for c in contours:
        M = cv2.moments(c)
        if M["m00"] == 0:
            continue
        cx, cy = int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"])
        centroids.append((cx, cy))
        cv2.circle(overlay, (cx, cy), 6, (255, 0, 0), -1)

        far, near = get_endpoints(c)
        cv2.circle(overlay, near, 8, (0, 255, 255), -1)   # yellow = start
        cv2.circle(overlay, far, 8, (255, 0, 255), -1)    # magenta = far end

        # if the far end still touches the top edge, tape keeps going off-frame
        if far[1] <= END_EDGE_MARGIN_PX:
            path_ended = False

    if len(centroids) == 2:
        mid = ((centroids[0][0] + centroids[1][0]) // 2,
               (centroids[0][1] + centroids[1][1]) // 2)
        cv2.circle(overlay, mid, 10, (0, 255, 0), -1)

    if path_ended:
        cv2.putText(overlay, "END OF TAPE", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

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
