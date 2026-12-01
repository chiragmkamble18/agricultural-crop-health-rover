import time
import statistics
import cv2
from ultralytics import YOLO

MODEL_PATH = "/home/major_project/yolo/Crop.pt"
IMAGE_PATH = "/home/major_project/yolo/t1_sample.jpg"

IMAGE_SIZE = 320
CONFIDENCE = 0.40
WARMUP_FRAMES = 10
TEST_FRAMES = 100

print("=" * 50)
print("T1 - ON-BOARD YOLO INFERENCE TEST")
print("=" * 50)

print("\nLoading Crop.pt model...")
model = YOLO(MODEL_PATH)
print("Model loaded successfully.")

image = cv2.imread(IMAGE_PATH)

if image is None:
    raise SystemExit(
        "ERROR: Image not found. Capture t1_sample.jpg first."
    )

print(f"Image resolution: {image.shape[1]} x {image.shape[0]}")

print("\nPerforming warm-up...")

for i in range(WARMUP_FRAMES):
    model.predict(
        source=image,
        imgsz=IMAGE_SIZE,
        conf=CONFIDENCE,
        device="cpu",
        verbose=False
    )

print("Warm-up complete.")

latencies_ms = []

print("\nStarting measurement...")

for i in range(TEST_FRAMES):
    start = time.perf_counter()

    model.predict(
        source=image,
        imgsz=IMAGE_SIZE,
        conf=CONFIDENCE,
        device="cpu",
        verbose=False
    )

    end = time.perf_counter()

    latency_ms = (end - start) * 1000
    latencies_ms.append(latency_ms)

    if (i + 1) % 10 == 0:
        print(f"Completed: {i + 1}/{TEST_FRAMES}")

mean_latency = statistics.mean(latencies_ms)
sd_latency = statistics.stdev(latencies_ms)
min_latency = min(latencies_ms)
max_latency = max(latencies_ms)

total_time_seconds = sum(latencies_ms) / 1000
average_fps = TEST_FRAMES / total_time_seconds

print("\n" + "=" * 50)
print("T1 RESULTS")
print("=" * 50)

print(f"Mean latency       : {mean_latency:.2f} ms")
print(f"Standard deviation : {sd_latency:.2f} ms")
print(f"Minimum latency   : {min_latency:.2f} ms")
print(f"Maximum latency   : {max_latency:.2f} ms")
print(f"Average FPS       : {average_fps:.2f}")
print(f"Measured frames   : {TEST_FRAMES}")

print("\nResearch paper result:")
print(f"{mean_latency:.2f} +/- {sd_latency:.2f} ms, "
      f"{average_fps:.2f} FPS")

print("=" * 50)
