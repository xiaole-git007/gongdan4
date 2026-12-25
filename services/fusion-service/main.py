def predict(x):
    v, a, m = x["visual"], x["audio"], x["measure"]
    if any(k["inspection_id"] != x["inspection_id"] for k in (v, a)):
        raise ValueError("跨任务结果")
    reasons = []
    if m.get("manual_review"):
        reasons.append("标定误差可能影响公差判定，需复测")
    bad = v["status"] == "NG"
    abnormal = a["status"] == "异常"
    if bad != abnormal:
        reasons.append("视觉与音频结论冲突")
    if (v["confidence"] or 0) < 0.6:
        reasons.append("视觉置信不足")
    if (a["confidence"] or 0) < 0.6:
        reasons.append("音频置信不足")
    reasons += a["reasons"]
    if not m["lo"] <= m["value"] <= m["hi"]:
        rule, status = "R1 尺寸超差", "NG"
    elif bad and (v["confidence"] or 0) >= 0.6:
        rule, status = ("R2 双模态异常" if abnormal else "R3 视觉拦截"), "NG"
    elif reasons or abnormal:
        rule, status = "R4 证据待核", "REVIEW"
    else:
        rule, status = "R5 三项符合", "OK"
    return dict(
        status=status,
        rule=rule,
        reasons=reasons,
        review_required=True,
        version="03-3 rule-1.1 / 教学配对",
    )
