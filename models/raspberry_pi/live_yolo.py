import subprocess
import time
import cv2
import numpy as np
from ultralytics import YOLO


# ==========================================
# 1. CONFIGURATION
# ==========================================

MODEL_PATH = "/home/major_project/yolo/Crop.pt"

CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
CAMERA_FPS = 5

IMAGE_SIZE = 320
CONFIDENCE_THRESHOLD = 0.40

WINDOW_NAME = "Crop Health Monitoring - YOLO"


# ==========================================
# 2. CROP CLASS INFORMATION
# ==========================================

CLASS_STATUS = {
    "Bacterial Spot": "Potentially affected",
    "Cercospora Leaf Spot": "Potentially affected",
    "Curl Virus": "Potentially affected",
    "Healthy Leaf": "Healthy",
    "Nutrition Deficiency": "Potentially affected",
    "White spot": "Potentially affected",
}


# ==========================================
# 3. LOAD CUSTOM YOLO MODEL
# ==========================================

print("Loading Crop.pt model...")

model = YOLO(MODEL_PATH)

print("Model loaded successfully!")
print("Classes:", model.names)


# ==========================================
# 4. START RASPBERRY PI CAMERA
# ==========================================

camera = subprocess.Popen(
    [
        "rpicam-vid",
        "-t", "0",
        "--width", str(CAMERA_WIDTH),
        "--height", str(CAMERA_HEIGHT),
        "--framerate", str(CAMERA_FPS),
        "--codec", "mjpeg",
        "-o", "-"
    ],
    stdout=subprocess.PIPE,
    stderr=None,
    bufsize=0
)

if camera.stdout is None:
    camera.terminate()
    raise RuntimeError("Could not read camera output")


# ==========================================
# 5. DRAW HEALTH STATUS PANEL
# ==========================================

def draw_status_panel(
    image,
    class_name,
    confidence,
    status,
    fps
):
    panel = image.copy()

    # Semi-transparent panel background
    cv2.rectangle(
        panel,
        (10, 10),
        (350, 165),
        (0, 0, 0),
        -1
    )

    image = cv2.addWeighted(
        panel, 0.65,
        image, 0.35,
        0
    )

    # Panel title
    cv2.putText(
        image,
        "CROP HEALTH MONITOR",
        (20, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2
    )

    cv2.putText(
        image,
        f"Prediction: {class_name}",
        (20, 65),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (255, 255, 255),
        1
    )

    cv2.putText(
        image,
        f"Confidence: {confidence:.1f}%",
        (20, 92),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        2
    )

    # Green for healthy, red for potentially affected
    if status == "Healthy":
        status_color = (0, 220, 0)
    elif status == "Potentially affected":
        status_color = (0, 0, 255)
    else:
        status_color = (0, 200, 255)

    cv2.putText(
        image,
        f"Status: {status}",
        (20, 120),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        status_color,
        2
    )

    cv2.putText(
        image,
        f"FPS: {fps:.1f}",
        (20, 150),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 0),
        2
    )

    return image


# ==========================================
# 6. LIVE DETECTION
# ==========================================

print("\nStarting live crop detection...")
print("Press Q in the video window to exit.")

buffer = bytearray()

fps = 0.0
previous_time = time.perf_counter()

last_class = "No detection"
last_confidence = 0.0
last_status = "Waiting for leaf"

try:
    while True:

        # Read camera stream
        chunk = camera.stdout.read(4096)

        if not chunk:
            print("Camera stream ended.")
            break

        buffer.extend(chunk)

        # Extract complete JPEG frames
        latest_frame = None

        while True:
            start = buffer.find(b"\xff\xd8")

            if start < 0:
                # Preserve a possible split JPEG marker
                if len(buffer) > 1:
                    if buffer[-1] == 0xFF:
                        buffer[:] = buffer[-1:]
                    else:
                        buffer.clear()
                break

            if start > 0:
                del buffer[:start]

            end = buffer.find(b"\xff\xd9", 2)

            if end < 0:
                break

            latest_frame = bytes(buffer[:end + 2])
            del buffer[:end + 2]

        # Wait until a complete frame is available
        if latest_frame is None:
            continue

        # Convert JPEG bytes into an OpenCV image
        frame = cv2.imdecode(
            np.frombuffer(latest_frame, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        if frame is None:
            continue

        # Run the custom model on CPU
        results = model.predict(
            source=frame,
            device="cpu",
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE_THRESHOLD,
            verbose=False
        )

        result = results[0]

        # Draw detection boxes and class labels
        annotated = result.plot()

        # Find the highest-confidence detection
        if result.boxes is not None and len(result.boxes) > 0:

            best_index = int(
                result.boxes.conf.argmax().item()
            )

            class_id = int(
                result.boxes.cls[best_index].item()
            )

            confidence = float(
                result.boxes.conf[best_index].item()
            ) * 100

            class_name = model.names[class_id]

            status = CLASS_STATUS.get(
                class_name,
                "Unclassified"
            )

            last_class = class_name
            last_confidence = confidence
            last_status = status

        else:
            last_class = "No detection"
            last_confidence = 0.0
            last_status = "No confident detection"

        # Calculate smoothed FPS
        current_time = time.perf_counter()
        elapsed = current_time - previous_time
        previous_time = current_time

        if elapsed > 0:
            instant_fps = 1.0 / elapsed

            if fps == 0:
                fps = instant_fps
            else:
                fps = 0.8 * fps + 0.2 * instant_fps

        # Draw the health panel
        display = draw_status_panel(
            annotated,
            last_class,
            last_confidence,
            last_status,
            fps
        )

        cv2.imshow(WINDOW_NAME, display)

        # Exit when Q is pressed
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

except KeyboardInterrupt:
    print("\nStopping detection...")

finally:
    if camera.poll() is None:
        camera.terminate()

    try:
        camera.wait(timeout=3)
    except subprocess.TimeoutExpired:
        camera.kill()
        camera.wait()

    camera.stdout.close()
    cv2.destroyAllWindows()

    print("Crop detection stopped.")

