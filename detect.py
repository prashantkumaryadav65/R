
"""
detect.py — Template-matching card detector with ROI support and auto-crop.
Place templates in ./templates as AH.png, 10S.png, QD.png, etc.
config.json can provide ROI definitions for known layouts; otherwise bottom-strip auto-crop is used.
"""

import cv2, glob, os, json, numpy as np
from typing import List, Tuple

SUIT_MAP = {'H':'♥','D':'♦','C':'♣','S':'♠'}

def fname_to_card(fname:str) -> str:
    base = os.path.basename(fname).split('.')[0].upper()
    if base == 'JOKER': return 'JOKER'
    rank = base[:-1]; suit_letter = base[-1]
    suit = SUIT_MAP.get(suit_letter, suit_letter)
    return f"{rank}{suit}"

def non_max_suppression(boxes, scores, iou_thresh=0.3):
    if len(boxes)==0: return []
    boxes = np.array(boxes, dtype=float)
    scores = np.array(scores, dtype=float)
    x1 = boxes[:,0]; y1 = boxes[:,1]; x2 = boxes[:,2]; y2 = boxes[:,3]
    areas = (x2-x1+1)*(y2-y1+1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]; keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]]); yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]]); yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2-xx1+1); h = np.maximum(0.0, yy2-yy1+1)
        inter = w*h
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
        inds = np.where(iou <= iou_thresh)[0]
        order = order[inds+1]
    return keep

def auto_crop_bottom_strip(img_gray, strip_height_ratio=0.28):
    h = img_gray.shape[0]; w = img_gray.shape[1]
    y1 = int(h*(1.0-strip_height_ratio))
    return img_gray[y1:h, 0:w], (0, y1, w, h-y1)

def detect_cards_from_screenshot(screenshot_path:str, templates_dir:str="templates",
                                 threshold:float=0.86, scales=(0.9,1.0,1.1), roi=None):
    img = cv2.imread(screenshot_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise FileNotFoundError("Cannot read screenshot")
    crop = img; origin = (0,0)
    if roi:
        x,y,w,h = roi
        crop = img[y:y+h, x:x+w]
        origin = (x,y)
    else:
        crop, (ox, oy, ow, oh) = auto_crop_bottom_strip(img)
        origin = (ox, oy)
    detections = []
    template_files = sorted(glob.glob(os.path.join(templates_dir, "*.png")))
    for tfile in template_files:
        templ = cv2.imread(tfile, cv2.IMREAD_GRAYSCALE)
        if templ is None: continue
        th, tw = templ.shape[:2]
        for scale in scales:
            ths, tws = int(th*scale), int(tw*scale)
            if ths < 6 or tws < 6: continue
            templ_resized = cv2.resize(templ, (tws, ths), interpolation=cv2.INTER_AREA)
            res = cv2.matchTemplate(crop, templ_resized, cv2.TM_CCOEFF_NORMED)
            loc = np.where(res >= threshold)
            for pt in zip(*loc[::-1]):
                x1 = int(pt[0]) + origin[0]; y1 = int(pt[1]) + origin[1]
                x2 = x1 + tws; y2 = y1 + ths
                score = float(res[pt[1], pt[0]])
                detections.append((x1,y1,x2,y2,score,tfile))
    if not detections: return []
    # group by template then NMS and choose final boxes
    by_temp = {}
    for x1,y1,x2,y2,s,t in detections:
        by_temp.setdefault(t, {'boxes':[], 'scores':[]})
        by_temp[t]['boxes'].append([x1,y1,x2,y2])
        by_temp[t]['scores'].append(s)
    chosen = []
    for t, data in by_temp.items():
        keep = non_max_suppression(data['boxes'], data['scores'], iou_thresh=0.25)
        for i in keep:
            chosen.append((data['boxes'][i], data['scores'][i], t))
    # sort by x coordinate (left to right)
    chosen.sort(key=lambda x: x[0][0])
    final = [fname_to_card(t) for (box,score,t) in chosen]
    return final

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot", required=True)
    parser.add_argument("--templates", default="templates")
    parser.add_argument("--threshold", type=float, default=0.86)
    parser.add_argument("--roi", default="")
    args = parser.parse_args()
    roi = None
    if args.roi:
        parts = [int(p) for p in args.roi.split(",")]
        if len(parts)==4: roi = tuple(parts)
    cards = detect_cards_from_screenshot(args.screenshot, args.templates, args.threshold, roi=roi)
    print("Detected:", cards)
