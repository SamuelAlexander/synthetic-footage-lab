# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless", "onnxruntime"]
# ///
"""YOLOX-S (COCO, Apache-2.0) finds people in a clip and writes the boxes check_clip.py --boxes reads.
    uv run people_boxes.py yolox_s.onnx CLIP.mp4 OUT.jsonl        score 0.35 or more, NMS 0.5, input 640x640
The model file: https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx (36 MB)"""
import json, sys
import cv2, numpy as np, onnxruntime as ort
model, clip, out = sys.argv[1:]; S = 640; s = ort.InferenceSession(model, providers=["CPUExecutionProvider"]); name = s.get_inputs()[0].name
g, st = [], []
for k in (8, 16, 32): y, x = np.mgrid[:S // k, :S // k]; g.append(np.stack([x, y], -1).reshape(-1, 2)); st.append(np.full((g[-1].shape[0], 1), k))
g, st = np.concatenate(g), np.concatenate(st); cap = cv2.VideoCapture(clip); fps = cap.get(5); n = 0; f = open(out, "w")
while True:
    ok, im = cap.read()
    if not ok: break
    h, w = im.shape[:2]; r = S / max(h, w); pad = np.full((S, S, 3), 114, np.uint8); pad[:int(h * r), :int(w * r)] = cv2.resize(im, (int(w * r), int(h * r)))
    p = s.run(None, {name: pad.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]; c = (p[:, :2] + g) * st / r; z = np.exp(p[:, 2:4]) * st / r; sc = p[:, 4] * p[:, 5]
    k = sc > .35; b = np.concatenate([c - z / 2, z], 1)[k]; sc = sc[k]; keep = cv2.dnn.NMSBoxes(b.tolist(), sc.tolist(), .35, .5)
    f.write(json.dumps({"t": round(n / fps, 4), "boxes": [[max(0, round(float(v), 4)) for v in (b[i][0] / w, b[i][1] / h, (b[i][0] + b[i][2]) / w, (b[i][1] + b[i][3]) / h)] for i in np.array(keep).flatten()], "scores": [round(float(sc[i]), 3) for i in np.array(keep).flatten()]}) + "\n"); n += 1
print(f"{n} frames of {clip}")
